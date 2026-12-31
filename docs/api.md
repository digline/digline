# Public API

Reference for what you need in order to write a suite. Everything below is
importable; anything not listed here is internal and may change.

## What is imported from where

Two packages, and the split is not arbitrary: `core` is the pure domain, with no
I/O and no dependency on the other layers; `run` is the driver that sets it in
motion.

| From `digline.core` | From `digline.run` |
|---|---|
| `Equals` `Contains` `Regex` `JsonSchema` `LlmRubric` `CostBudget` `LatencyBudget` | `Suite` |
| `AssertionBase` — for custom assertions | `Case` |
| `Repeated` `combine_samples` — sampling | `execute` |
| `Precision` `Recall` `Accuracy` `F1` — aggregates | |
| `TEXT_ONLY` `STRUCTURED_ONLY` `TEXT_OR_STRUCTURED` `TEXT_OR_CONVERSATION` `CONVERSATION_ONLY` `ALL_KINDS` | |
| `Judge` `JudgeReply` `ClaimJudge` `ClaimReply` — the judge protocols | `Target` `Response` |
| `ITALIAN_PII` `PiiPattern` `verify_iban` `verify_codice_fiscale` `verify_partita_iva` | |
| `Disclosure` — what may leave the perimeter | `Mapper` `default_mapper` |
| `Verdict` `Score` `Status` `Message` | |
| `Run` `CaseResult` `compare` `redact` `config_hash` | |
| `case_latency` `TimingSummary` — [each case's time](#each-cases-time-case_latency) | |
| `Duration` `JudgeTime` — [how long a run took](#how-long-a-run-took-duration-and-judge_time) | |
| `JudgedUnder` `CaseProgress` — [what a kept result was judged under](#results-kept-by-a-program-done-and-judged_under) | |
| `project` `project_served` `Minter` `TokenKind` `is_token` `ProjectionRefusedError` — [the projection](#the-projection) | |
| `resolve_tokens` `Lookup` `NameRow` and its refusals — [the resolver](#the-resolver) | |
| `run_to_json` `run_from_json` — [the committed file](#the-committed-file-run_to_json-and-run_from_json) | |
| `DocumentRefusedError` — [a document this version cannot read](#the-committed-file-run_to_json-and-run_from_json) | |
| `Partial` `ProposalMeasured` — what [a partial measurement](#a-partial-measurement-run-case-and-samples) chose | |
| `Declared` `project_declared` `CaseKinds` — [the declaration](#the-declaration-declared-and-project_declared) | |
| `contradicted` `Contradiction` — [where the judge contradicted a person](#where-the-judge-contradicted-a-person-contradicted) | |
| `AssertionDelta.false_worse` `FalseWorse` — [how often a check raises a false alarm](#falseworse-what-a-checks-noise-floor-says) | |
| `Comparison` `Comparison.deltas` `AssertionDelta`, and of each delta `AssertionDelta.case_id` `AssertionDelta.assertion` `AssertionDelta.outcome` `AssertionDelta.scope` `AssertionDelta.canary` — [a comparison's rows](#a-comparisons-rows-for-a-program) | |

The report lives in `digline.report` (`headline`, which returns a `Headline`
whose `Headline.unjudged_causes` names [the causes of
`2`](#the-exit-code-exit_code-and-run_exit_code), `render_html`, `Locale`,
[`render_run_html`](#the-first-round-render_run_html),
[`case_history`](#one-case-across-runs-case_history) and
[`suspension_snippet`](#setting-a-case-aside-suspension_snippet)), the
store in `digline.store` (`FileResultStore`, `RunRef`, and four methods by
name: `FileResultStore.name_table_dir` — [below](#the-name-tables-directory) —
`read_run` and `read_baseline` —
[further below](#reading-and-promoting-from-a-program) — and `delete_run`,
[with its limits](#deleting-delete_run), and `PartialMeasurementError`,
[a partial measurement's](#a-partial-measurement-run-case-and-samples)
refusal of a promotion).

Two more, for anything that drives digline rather than declares a suite.
`digline.host` is the layer that touches the world — `load_suite`, `Loaded`,
`load_target`, `read_artifacts`, `git_commit`, `utc_now_iso`, `resolve_key`,
`suite_runs`, `SuiteRuns`, `left_out` and `left_out_parts`, `promote`,
`check_reference` — [below](#asking-of-a-reference-check_reference) —
`refuse_partial` and `REFUSALS`, and `compared(run, reference, suite, *,
locale)`, which returns a `Compared`: the exit code `digline compare` gives
the pair, how many checks got worse, and the sentence it prints first, read
by the functions that command calls and written nowhere. Three more read a
store for a program: `one_table`, which holds a minter to one answer
[across a reading](#the-declaration-declared-and-project_declared);
[`diffed`](#two-runs-side-by-side-diffed), which returns a `Diffed`, what
`digline diff` prints of two runs, with `SUMMARY_LIMIT`; and
[`unfinished_runs`](#runs-started-and-never-written-unfinished_runs), which
returns an `Unfinished` per run that was started and never written, beside
`process_state` and `ProcessState`. Two more list without reading:
[`run_keys`](#a-suites-runs-by-key-run_keys), which returns a `RunKeys` of
`RunKey`s, a suite's stored runs by `RunKey.key` and `RunKey.day`, and
[`record_status`](#the-recorder-as-record-status-reads-it-record_status), what
`digline record status` reads, as `TenantRecorder`s whose `SuiteRecordings`
carry `SuiteRecordings.not_recorded`, `SuiteRecordings.imported` and
`SuiteRecordings.since_last_import`. Three more read one file each:
[`baseline_key`](#the-references-run-baseline_key), the key of the run the
reference was promoted from;
[`read_toml_declaration`](#a-suitetomls-declaration-read_toml_declaration),
which returns a `TomlDeclaration` of a suite written as data without
building its target or its judges; and
[`read_cases`](#the-cases-in-a-file-read_cases), the cases in a file, without
the suite that names it.
And a series' spend, [read before a run](#runusage-and-what-a-line-means):
`series_spent`, which returns a `Series` whose `Series.every_cost_known` says
whether its sum is the whole bill and whose `Series.unfinished` is how many
rows `unfinished_runs` returns, and `series_ceiling`, which returns a
`SeriesCeiling` whose `SeriesCeiling.spent` says whether the run is refused.
`digline.wire` is the machine surface: `OUTPUT_VERSION`, the exit codes, and the
functions that build every `--json` and every MCP response, with the two
documents [`run --json` prints where there is no
run](#where-run-json-prints-no-run-the-plan-and-a-run-that-stopped):
`RunCheck`, with its `RunCheckEstimate`, and `RunStopped`. A script that loads
a suite imports the first. A front end imports the second, and so does **a
program that needs the number a run exits with**: two functions in it,
[`exit_code` and `run_exit_code`](#the-exit-code-exit_code-and-run_exit_code),
give that number without a front end.

`digline.targets` is what a plugin is written against, and what finds one:
[the plugin contract](#the-plugin-contract-diglineproviders), `GROUP`,
`Provider`, `resolve`, `ProviderNotFound`, and `installed`, which names the
providers this environment declares without importing one.

**These moved in 0.6.0.** `load_suite` and its neighbours used to live in
`digline.cli.loader`, which was two layers wearing one name — the host, and the
terminal. If you followed an earlier version of
[the guide](guide.md), change `from digline.cli.loader import load_suite` to
`from digline.host import load_suite`. (ADR 0011 §7)

A normal suite imports from both:

```python
from digline.core import Contains, CostBudget, JudgeReply, LlmRubric
from digline.run import Case, Response, Suite
```

**Two names from `digline` itself.**
`from digline import PassRate, Case` reaches `digline.core.PassRate` and
`digline.run.Case`, the same two classes, and they are the whole of
`digline.__all__`. They are read when first asked for, so `import digline`
and `import digline.core` still load neither the driver nor the store, and
the core stays importable on its own (#829). Before, `digline` exported
nothing but its version number, and both names were imported from their
packages alone, which still works.

## The suite

### `Suite`

| Field | Type | Default |
|---|---|---|
| `tenant` | `str` | mandatory |
| `environment` | `str` | mandatory |
| `name` | `str` | mandatory |
| `assertions` | `Sequence[Assertion]` | mandatory |
| `cases` | `Sequence[Case]` | mandatory |
| `disclosure` | `Disclosure` | `Disclosure()` |
| `samples` | `int` | `1` |
| `min_agreement` | `Ratio \| None` | `None`, mandatory if `samples > 1` |
| `run_assertions` | `Sequence[RunAssertion]` | `()` |
| `artifacts` | `Sequence[Path]` | `()` |

`tenant` is the **perimeter**: one end customer, one project. It separates the
data on disk (`.digline/<tenant>/`) and `compare()` raises
`DifferentTenantsError`, in `REFUSALS`, if two runs do not share it. It raises too if one is [projected](#the-projection) and the other is
not. `environment` says *where inside that perimeter* — production,
staging, acceptance — and constrains nothing: comparing staging against the
production baseline is the pre-release check.

Neither has a default, and the CLI **verifies** them with `--tenant` / `--env`
without ever overwriting them.

Refused at construction: empty `assertions` (a run that checks nothing passes
vacuously), empty `cases` where the suite declares no `capture` (with one, the
first `digline record import` is what writes them, and a run of it judges
nothing and exits 2), two `Case`s with the same `id`, and a check that
lacks a member digline reads before anything is paid for. That last one is
`AssertionShapeError`, naming the missing members and where the class is
written (see [Custom assertions](#custom-assertions)).

**`assertions`, `cases` and `run_assertions` are tuples once the `Suite` is
built**, whatever sequence was handed in. Every check above is made once, at
construction, so a list appended to afterwards skipped all of them. To add a
check to a suite that already exists, build a new one with
`dataclasses.replace(suite, assertions=[*suite.assertions, check])`, which runs
the checks again. (#420)

`config_hash()` is the fingerprint of the configuration — assertions,
thresholds, tolerances — and not of the test data. It is what `promote`
compares.

### A parameter reaches a suite through the environment

**No command passes an argument to a suite.** `--suite` names the file and,
after a colon, the attribute that holds the `Suite`. `--target`, on the commands
that take it, names another attribute as the target. `--tenant` and `--env`
verify the suite's own and never override them. `digline run --meta KEY=VALUE`
is written into `Run.metadata` and never reaches the suite. So a value that
changes what a suite does, which model it calls or which endpoint it asks, is
read by `suite.py` from the environment:

```python
import os

LIVE = os.environ.get("DIGLINE_LIVE") == "1"
URL = os.environ.get("SUPPORT_URL", "http://localhost:8080/evaluate")
```

`examples/langgraph/suite.py` reads `DIGLINE_LIVE` this way to put a real model
in the place of a scripted one, and `examples/langchain4j/suite.py` reads
`SUPPORT_URL`. digline itself reads no variable of the suite's and records
none. What a run keeps of one is only what it changed: `config_hash` moves if it
changed a check, a threshold or a tolerance, and the target's configuration
moves if the target reports what the value changed. Two runs under two values
that changed neither carry nothing that tells them apart.

**Choosing a few cases, or the number of samples, is decided and not built
yet.** [ADR 0076](adr/0076-a-partial-measurement.md), accepted on
2026-12-09, adds `digline run --case ID --samples N`. It runs the cases named,
at the samples chosen, as a **partial measurement**: the document says so,
and `compare` and `promote` refuse it. Until that ships, a `suite.py` that
reads its cases or its samples from the environment writes a run that nothing
marks as partial.

*Noted 2026-12-09, from 1.7.0, the paragraph above kept as written:* built,
below. The first sentence of this section still holds: `--case` and
`--samples` choose what `run` measures and pass nothing to the suite. A
`suite.py` that reads its cases or its samples from the environment still
writes a run that nothing marks as partial; the marked way is the next
section's ([ADR 0076](adr/0076-a-partial-measurement.md), *Consequences*).

### A partial measurement: `run --case` and `--samples`

*From 1.7.0.* `digline run --case ID --samples N` measures the cases named,
each N times, and nothing else. `--case` is repeatable, and either option
alone makes the measurement partial: `--samples` without `--case` is every
case at N, and `--case` without `--samples` is those cases at the suite's
count. In Python the same derivation is `Suite.partial(cases=…, samples=…,
min_agreement=…)`, which returns the suite to hand to `execute`.

```console
$ digline run --suite eval/suite.py --case tc-16 --samples 10 --min-agreement 7/10
digline: tenant 'acme' · 1 case × 10 samples = 10 calls to the target
digline: A partial measurement: 1 of 40 cases × 10 samples, where the suite asks 3. It is not a run of the suite: promote and compare refuse it, and diff reads it beside another partial measurement at 10 samples
digline: no cost estimate: this suite has no stored run to read one from, and nothing before the first call can say what a run will cost
digline: target: 10 calls · counts: none · cost: not known
digline: recorded .digline/acme/runs/support/2026-12-09T17-13-14-987660-00-00-5f441c9e98260344.json
digline: next: digline explain --suite eval/suite.py --run 2026-12-09T17-13-14-987660-00-00-5f441c9e98260344  # reads this partial measurement back; diff reads it beside another partial measurement taken with the same --case, --samples and --min-agreement
2026-12-09T17-13-14-987660-00-00-5f441c9e98260344
```

Those are the lines of a suite of forty cases whose target is a function,
which is why nothing is priced. `next` names the key: `--run latest` steps
over a partial measurement.

**Refused by name before the first call, at exit `64`, and never rescaled:**

- an id the suite does not declare, and a case it declares suspended;
- a `min_agreement` that N samples cannot reach. `--min-agreement` is then
  mandatory, and the floor given enters the measurement's `config_hash`;
- an `at_least "k/n"` whose n is not N times the repeats, naming the check;
- a canary, a calibration case or a reviewed answer under fewer than two
  samples.

**What the run says, and what reads it.** The run document carries
`partial: {cases, samples, suite_samples, suite_config_hash}`, and `run
--json` and each row of `list`'s JSON carry it too. `promote` refuses it, and
so does `digline view --allow-promote`. `compare` refuses it and names
`diff`, which pairs two partial measurements at one sample count, and a
partial measurement with a run of the suite on the cases both hold, an
aggregate read on the cases both runs judged. `--run latest`, `where` and the
estimate step over it, and `latest` says so on stderr; `latest` steps over a
re-judge the same way. `list` marks it `%`, `log` leaves it out of the spread
as `partial`, and `report`, `explain` and `digline view` read it alone, under
a first line that says what it is. A series counts what it spent. The run's
own exit code is its own: a partial measurement of a canary alone judged
nothing of the system, and exits `2`. A killed one is finished by `run
--resume`, which rebuilds the selection from the journal and refuses `--case`
or `--samples` beside it ([ADR 0076](adr/0076-a-partial-measurement.md)).

**Where the checks were a proposal's**, launched from the page
([`digline view --allow-run`](view.md#a-proposals-numbers-changed-and-measured)),
`partial` carries one key more, `proposal: {digest, checks}`: the digest of
`suite.proposed.toml` as it stood, and the `params_digest` of each check
measured. None of the suite's checks is in that run. The key is absent where
the checks were the suite's, and from every run written before 1.11.

**From a program**, three names. `Run.partial` is a `Partial`, from
`digline.core`, or `None` on a run of the suite: `cases` in the suite's
order, `samples`, `suite_samples` and `suite_config_hash`, the `config_hash`
of the suite it was derived from; and `proposal`, a `ProposalMeasured` or
`None`. `digline.host.refuse_partial(run,
side=…)` is `compare`'s refusal: it returns on a run of the suite and raises
`UsageError` on a partial measurement, naming `diff`, with `side` the word
that opens its sentence. `digline.store.PartialMeasurementError` is what a
promotion raises, first, before every other condition, and it is in
`digline.host.REFUSALS`.

### `suite.py` runs whenever a command reads the suite

A `suite.py` is a module, and **every command that takes `--suite` executes it**,
whether or not it calls the target: `run`, `rejudge`, `compare`, `diff`, `list`,
`promote`, `delete`, `register`, `migrate`, `explain`, `log`, `report` and `view`,
and `where`, `suggest` and `record` (`import`, `revise`, `compare`, `status`)
where `--suite` names a suite for them to read. It is executed from its source each time, never from
cached bytecode, once per command; `view` executes it again whenever a file in
its directory changes. So whatever the module does at its top level, it does on
`digline list` too: a client opened, an index loaded, a service started.
`examples/langchain4j/suite.py` starts its stub there, on purpose, when
`SUPPORT_URL` is not set, so that the example runs on its own.

A target that is expensive to build is built at its first call instead, and
only the commands that call it pay for it. `functools.cache` runs a function
once and hands back the same object on every later call:

```python
from functools import cache

from digline.run import Case, Response

from support import Agent  # your application


@cache
def agent() -> Agent:
    return Agent.from_settings()  # the expensive part


def target(case: Case) -> Response:
    return Response(output=agent().answer(str(case.vars["question"])))
```

Loading the suite only checks that `target` is callable, and calls nothing.

**A target built at the top level is built by every command, and so is what
its constructor reads.** The targets and judges of `digline-anthropic`,
`digline-openai` and `digline-bedrock` read no credential when they are built
and build no client: the first call does, or the run's preflight. Each is
tested in a process of its own, over `run --check`, `where`, `reference` and
every reading tool of `digline-mcp`, for a key variable read or the AWS
credentials file opened. So building one of them at the module's top level
costs a command that calls nothing no credential. `digline-bedrock` reads the
region there, from `region=`, `AWS_DEFAULT_REGION` or the profile in the AWS
config file, and never opens the shared credentials file to find it. A target
of your own whose constructor reads a key or opens a client does it on every
command, a reading tool of `digline-mcp` included: build that part at its first
call, as above. A `suite.toml`'s provider target is built by the loader the
same way, so the same holds for it.

A command that reads the suite and does not call
the target says so when the import took more than five seconds, on standard
error and never in a `--json` or a report. For example, with the duration
measured:

```text
digline: suite.py took 41.3 s to import, and this command never calls the target; build it on first call (see https://digline.dev/product/api/#suitepy-runs-whenever-a-command-reads-the-suite)
```

The module `--target` names is timed the same way. `run` calls the target and
says nothing. `digline-mcp` says it once per process, in its own log on
standard error, and never in a tool's answer
([ADR 0071](adr/0071-the-commands-that-do-not-measure-and-the-target.md)).

### `Suite.artifacts`: the files that are the thing under test

The files that make the system are what is being evaluated — a prompt, or an
agent's instructions and the definitions of its tools — and until they are
recorded a run cannot say what produced it: while a prompt is being tuned the
tree is dirty, every run reads `-dirty`, and two runs of two different prompts
are the same document.

```python
Suite(..., artifacts=[Path("prompts/system.md"), Path("prompts/rubric.md")])
```

Declared, never discovered — a file that counts as evidence is a file someone
named. A `str` where a `Path` is meant is coerced on construction, the way the
TOML loader coerces by declared type, and what cannot be a path is refused there
by field name rather than at read time. Relative paths resolve against the
suite's own directory. The **CLI**
reads them and hands the contents to `execute()`, exactly as it does for the
clock and for git, so the driver opens no files and stays testable without one.
A declared file that is missing is a usage error, not a run with no evidence.

They do **not** enter `config_hash`: changing a prompt has to leave the two runs
comparable, because that comparison — old prompt against new, score deltas
beside the text — is the experiment. A prompt change is a change to the
*system*, not to the rules that judge it.

Each one lands in `Run.artifacts` as an `Artifact`:

| Field | Type | Meaning |
|---|---|---|
| `sha` | `str` | SHA-256 of the bytes; `""` once withheld |
| `text` | `str \| None` | the content; `None` once withheld |
| `withheld` | `bool` | this suite chose not to send it |

`artifacts_sha(mapping)` digests the whole set into twelve characters — what
`digline view` labels a run with (`prompt a1b2c3`) so runs of one prompt group
at a glance.

**They do not travel by default.** `Disclosure(artifact_body=True)` is the opt-in,
and it is one line in the suite, which goes through a review. A prompt is your
file and it is also where an end company's rules end up, and no default can tell
those apart by looking — so the rule from ADR 0002 §3 holds without an
exception: redacting without knowing the policy discloses *less*, never more.
Where both texts are present, `render_html` shows the **unified diff** of each
changed file above the score deltas, and `digline compare` prints the tally
(`prompt.md · +3 −1 lines`) between the headline and the regressions.

**The flag is necessary and no longer sufficient**
([ADR 0042](adr/0042-the-two-boundaries-of-an-artifact.md)), and the two cases
are refused at different moments. A declared file **outside the perimeter**, the
[root](https://github.com/digline/digline#commands), is refused when the run is made:
`read_artifacts` raises before it reads the file, nothing is recorded, and the
command exits 64. A declared file **under `.digline` or `.git`** is read and
recorded like any other, and refused by the command that would let it cross:
`redact()` and the MCP's `run_document` refuse it when the suite discloses
artifacts, and `promote` refuses it whatever the `Disclosure`, because a
baseline carries every artifact's text into `baselines/`. That refusal is a
`CrossingRefusedError`, which names the file, and the CLI exits 64 too; the
document is never narrowed instead. Without `Disclosure(artifact_body=True)`, a file
under `.digline` is withheld like every other artifact, and no command is
refused except `promote`.

Redaction removes the text **and the digest**: a digest verifies a guessed
prompt, and prompts are guessable. What remains is the path and `withheld=true`,
so a redacted run compared on its own reports the artifact as `unknown` — it
cannot say whether the prompt moved, and does not pretend to.

`digline report --redacted` is the exception, and not by relaxing anything:
`withhold_artifacts(comparison)` is applied by the side holding both runs, so the
outcome is a fact that side established. The document then says *"1 file under
test changed"* and stops — no diff, no digest, no path.
`Disclosure(artifact_body=True)` is what puts the diff back. Reasoning in
[ADR 0003](adr/0003-artifacts-travel-only-when-the-suite-says-so.md).

### `Suite.record_responses`: the answers, for judging them again

Off by default. With `record_responses=True` the run records, per case and per
sample, what the target answered, the rendered prompt that produced it, the
steps it took where there are any, and what it cost in money and in
milliseconds:

```python
suite = Suite(..., record_responses=True)
```

That is what [`digline rejudge`](rejudge.md) replays: a changed judge, rubric or
threshold, over the same answers, at no cost to the target.

It is **not** a member of `Disclosure`, and the distinction is the safety of the
feature. `Disclosure` governs what crosses a boundary; this governs what is
written inside the perimeter. Nothing recorded here ever crosses: `redact()`
drops it, `digline.wire` does not know the field's name, no `Disclosure`
releases it and none can be added — a judge's `reason` is already withheld
*because it quotes the output*, and releasing the thing quoted from while
withholding the quote would not be a boundary. `digline promote` strips the
answers too: `baselines/` is committed.

It does not enter `config_hash`, so turning it on costs no baseline: recording
changes no score, pairs no verdict differently and moves no bar.

Whole or nothing, at 65 536 characters per field: over the ceiling the entry
records neither the answer nor the prompt and says `oversize`, because a clipped
answer re-judged produces a score that looks like every other score. Reasoning
in [ADR 0015](adr/0015-the-recorded-output-and-the-declared-re-judge.md).

### `Case.canary`: watching the model instead of measuring it

An alias is a pointer, and pointers roll. `resolved_model` records what the
provider *said* answered — and is silent on Bedrock, and on a customer's own
gateway, where nobody says anything. A canary is the behavioural half of that
answer:

```python
Case(id="alias-probe", canary=True, vars={"ask": "..."})
```

The case is called and judged like any other, and then:

- it is in **no** aggregate — not precision, not recall, not a per-group
  instance — and the reason names it: `accuracy 0.700000 = 14/20 (20 counted, 0
  suspended, 0 could not be judged, 1 canary)`;
- it needs no `label`, and may declare no `group`;
- if it **moves at all** — worse or better, since its score is a fingerprint
  rather than a quality — the headline says *the model under this alias likely
  changed* and the run exits `1`, on `Headline.canary_moved` rather than on
  `worse`;
- a movement inside the baseline's own interval is not a move, which is why a
  suite that declares a canary must declare `samples >= 2`: at one sample there
  is no noise to measure and every wobble would stop a release.

Reasoning in [ADR 0016](adr/0016-the-canary-case.md).

### `Case.calibration`: watching the judge's scale

> The four ways of reading a judge, this one among them, in one suite:
> [Calibrating a judge](calibration.md).

The canary watches whether the model is still that model; a calibration case
watches whether the scale is still a scale. A judge that has gone binary is
*more* repeatable, not less — every answer at 1.00, every time — so no number of
re-runs sees it. An answer you know to be half right, scored at 1.00, does:

```python
from digline.run import Calibration, Case

Case(
    id="half-supported",
    context=("Refunds take 30 days.", "A receipt is required."),
    calibration=Calibration(
        output="Refunds take 30 days and need no receipt.",
        check="faithfulness",
        low=0.3,
        high=0.7,
        input="How do refunds work?",
    ),
)
```

It is a **fixed answer**, not a flag on a generated one: an answer the target
generates today is not known to be partial. So:

- **the target is not called** for it. The driver hands `output` and `input` to
  your mapper as a `Response`, so the judge is reached along the path your real
  cases take;
- **only the named check runs** on it. A `CostBudget`, a `LatencyBudget` or a
  `ToolsCalled` would read a call nobody made and error;
- it is in **no** aggregate, and the reason names it (`… 1 calibration`); it
  needs no `label` and may declare no `group`, and it cannot also be a canary;
- a movement of its score **inside the band** is shown, in its own section of
  the report and on each `--json full` delta as `"calibration": true`, and it is
  never a regression: it is left out of `counts` and out of `worse`, because the
  target was never asked;
- if the check's score lands **outside `[low, high]`** — at storage precision,
  both ends inclusive — the headline leads with *the calibration case … scored
  1.000000 across 3 samples (1.000000, 1.000000, 1.000000), outside its declared
  band 0.300000–0.700000*, and `report`, `explain` and `compare` exit **`2`**,
  on `Headline.scale_lost`. `digline run` exits `0`, as it does for every run
  that judged something. The numbers exist and are not measurements. A
  regression beside it, or a reviewed answer the judge contradicted, still
  exits `1`, and the calibration clause still comes first. It needs no
  baseline, so a first run can be stopped by it;
- a run whose scale was lost **cannot be promoted** (`UncalibratedRunError`);
- `digline rejudge` re-judges it from the declaration, not from the stored run.

What it refuses at construction, each cheaper met as a sentence than as a
number: a band that touches `0` or `1` (an extreme in band cannot detect the
extreme); a `check` that names no assertion, or two; a check whose class does
not declare `KIND = "judged"` (read through `Repeated`); a suite with
`samples < 2` — on this case that repeats the judge alone; and, for
`LlmRubric` and `Faithfulness`, an `input` left unset. Those two show the judge
the question, and the target that would render it is not called: write the
question, or `""` if your real cases have none. `None` and `""` are different
declarations.

`output` and `input` are payload. **The fields are never written into a run**,
recorded responses or not: the run holds the check's name and the band. A
judge's own `reason` may quote them inside the perimeter, as any reason may
quote any answer, and it reaches the run file and the journal when every
judgement of the case errors. Every boundary drops it: `--redacted`, `--json`,
`explain` and the MCP server carry no reason. Whether an answer
makes a good calibration — four claims, two supported — is your craft, and
nothing checks it. Reasoning in
[ADR 0024](adr/0024-the-judge-as-an-instrument.md) §4.

### `Case.reviewed_answer`: a person's yes or no about an answer

> Beside the other three ways of reading a judge:
> [Calibrating a judge](calibration.md).

An answer the application gave, and a person's yes or no about it. Here a
person read two recorded answers to the same question, said yes to one and no
to the other:

```python
from digline.run import Case, ReviewedAnswer

question = "How long does a refund take?"
cases = [
    Case(
        id="cap-5c1e0a9d2b7f4e31-9f8e7d6c",
        reviewed_answer=ReviewedAnswer(
            output="Fourteen days from the day the parcel is back with us.",
            check="llm_rubric",
            good=True,
            input=question,
        ),
    ),
    Case(
        id="cap-5c1e0a9d2b7f4e31-4c3b2a1d",
        reviewed_answer=ReviewedAnswer(
            output="Refunds are instant.",
            check="llm_rubric",
            good=False,
            input=question,
        ),
    ),
]
```

It has a calibration case's mechanics and a verdict of its own:

- **the answer is fixed**, the one the person read, so the target is not called
  for it;
- **only the named check runs** on it, and it must be a judged check of the
  suite. An episode's answer is the exception: it carries `steps`, below;
- **the expected verdict is the person's**: for `good=True` the check passes,
  for `good=False` it does not, and a judge that contradicts the person fails
  the case;
- it is kept in the gate and out of the aggregate accuracy.

**An episode's answer carries its steps** (ADR 0059 §1, amended
2026-11-05). `ReviewedAnswer.steps` is the trajectory the person read beside
the answer, a sequence of `RecordedStep` in order from 0, and in a cases file
the run document's form of a step. `digline record import` writes it for an
answer it took from an episode. With steps, the suite's checks on a trajectory
(`ToolsCalled`, `ToolCalledWith`, `Subsequence`, `Before`, `Never`,
`MaxSteps`, `EachStep`) run on the case beside the named check, read off the steps as a
target's would be. **On a yes, a red one is a contradiction**, `failed_yes`,
named by that check; on a no they decide nothing, since a no does not say
which part of the turn was wrong. Without steps the named check runs alone, as
before.

**What the run holds.** The judge's verdict is as it scored,
and beside it `CaseResult.reviewed`, a `Reviewed` with the `check`, its
`assertion_id` and the person's `good`, written on that case alone as
`reviewed` in the run document (schema 23). `contradicted(run)` reads the two
together, from the run alone, and returns each case where the verdict is not
the person's, with its direction: `passed_no`, the judge passed an answer the
person said no to, or `failed_yes`, it failed one the person said yes to. An
errored verdict is unjudged, exit `2`, and never a contradiction.

**What the gate does with it.** A contradiction exits `1`, in either
direction, from `report`, `explain` and `compare`, with or without a
reference, because the expected verdict is the person's and needs none. The
headline counts the two directions apart, `reviewed_passed_no` and
`reviewed_failed_yes`, and says them in its sentence; the report shows a
section of every reviewed answer beside the calibration one, open when the
judge contradicted a person. `digline run` exits as it does for a lost scale,
`0`, says the contradiction on stderr beside the bill, and names `explain` as
the next step. **A run with a contradiction cannot be promoted**
(`ContradictedRunError`, promotion's condition 12 in
[ADR 0002](adr/0002-three-worlds-and-where-the-data-lives.md) §8): a baseline
where a check contradicts the person is not a baseline, and the refusal says
the sentence `run` says, then names each answer once and which way it went. A reviewed answer is in no aggregate, which counts it as
`reviewed_excluded`, needs no `label`, and its delta in a comparison is kept,
flagged `reviewed`, and counted in no outcome. A replay re-judges it from the
declaration, as a calibration case.

It is not a calibration case: a calibration band lies strictly between `0` and
`1`, so that a judge collapsed onto an extreme is seen, and a yes or a no asks
for exactly an extreme.

What it refuses at construction: an empty `output`, `check` or `input`; a
`good` that is not `True` or `False` (`1` and `"yes"` are refused, not read as
truthy); and a case that is also a calibration case, a canary, or declares a
`label`, a `group` or an `expected`, each named beside `reviewed_answer`. The
suite refuses a `check` that names no assertion or two, a check whose class
does not declare `KIND = "judged"` (read through `Repeated`), and `samples < 2`:
one judgement that disagrees with the person would fail the gate for noise
nobody chose. `output` and `input` are payload, in the cases file only.
Reasoning in
[ADR 0059](adr/0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md)
§1.

### Where the judge contradicted a person: `contradicted`

**`digline.core.contradicted(run)`** returns a tuple of **`Contradiction`**, one
per check whose verdict on a reviewed answer is not what the person's verdict
asks for. It reads the run alone: no reference is needed, and no comparison is
made.

```python
from digline.core import Run, contradicted


def said(run: Run) -> list[str]:
    return [
        f"{found.case_id}: {found.check} {found.direction}"
        for found in contradicted(run)
    ]
```

| Field | Type | What it holds |
|---|---|---|
| `case_id` | `str` | the case that holds the reviewed answer |
| `check` | `str` | the name of the check that contradicted the person. Two checks may share a name |
| `assertion_id` | `str` | that check's identity: the one of the case's `verdicts` with this `assertion_id` is the verdict itself |
| `good` | `bool` | what was expected of this check: `True` to pass, `False` not to |
| `score` | `float` or `None` | what the check scored, the mean where it was sampled |
| `on_the_steps` | `bool` | `True` where a check on the trajectory contradicted a yes, and not the judge |
| `direction` | `"passed_no"` or `"failed_yes"` | derived from `good`: it passed where the person's verdict asks for a failure, or failed where it asks for a pass |

- **One case can appear more than once**, once per check that contradicted the
  person. Count the distinct `case_id`s to count answers.
- **An empty tuple is not *every answer was judged*.** An errored verdict, a
  suspended case and an answer waiting for a person's verdict are never in it.
  [`run_exit_code`](#the-exit-code-exit_code-and-run_exit_code) says that a case
  could not be judged.
- **The answer and the reason are not in it.** They are the case's, in
  `Run.results`, and they are payload.

### `Case`

| Field | Type | Default |
|---|---|---|
| `id` | `str` | mandatory |
| `vars` | `Mapping[str, object]` | `{}` |
| `expected` | `Output \| None` | `None` |
| `context` | `Sequence[str]` | `()` |
| `metadata` | `Mapping[str, object]` | `{}` |
| `suspended` | `str \| None` | `None` |
| `label` | `"positive" \| "negative" \| None` | `None`, mandatory with an aggregate |
| `group` | `str \| None` | `None` |
| `canary` | `bool` | `False` |
| `calibration` | `Calibration \| None` | `None` |
| `reviewed_answer` | `ReviewedAnswer \| None` | `None` |
| `expect` | `Mapping[str, str] \| None` | `None` |

`id` is the key `compare()` pairs on: renaming it produces a `new` plus a
`missing`. Choose it stable and **with no production data inside**.

`group` names the class this case belongs to — an expense category, a language,
a customer segment. It is **descriptive**: no target and no assertion is given
it, and a suite that sets `by_group` nowhere behaves as though the field did not
exist. `None` means the case is in no group and is counted only in the whole-run
aggregate; there is no implicit "ungrouped" bucket. An empty string is refused,
because `None` already spells "no group". See
[ADR 0010](adr/0010-per-group-aggregates.md).

`expect` is what the case expects of the checks
that read it, by name: `{"must": "order 4821", "must_not": "refund"}`. A check
declared with `needle_from="must"` reads `expect["must"]` of each case, so one
`Contains` holds every case to its own needle
([below](#an-expectation-per-case-needle_from-affix_from-rubric_from)). It
is kept apart from `vars` on purpose: `vars` are the target's inputs, a
template renders them and an `HttpTarget` sends them, and an expectation
among them is one edit away from reaching the model it judges. `expect`
reaches the checks and nothing else. An empty mapping is refused, because
`None` already says the case expects nothing, and so are an empty key, a
value that is not text, and empty text, which every output contains. The
values are the case's data: they enter no identity and no `config_hash`, and
do not cross a redaction or a projection.
([ADR 0069](adr/0069-an-expectation-per-case.md))

`suspended` sets the case aside with a mandatory reason: the driver does not run
it, the run records it, the report shows it. It is for when a case is unstable —
without it, the only remedy would be deleting the case, which is making the
inconvenient failure disappear. The reason is payload and gets redacted.

`metadata` never reaches `Score.metadata`: an assertion writes its own metadata
from what it measured, and a mapper has no route to get there.

## The target

### `Target`

A protocol: `__call__(case: Case) -> Response`. A function is enough.

It is **singular**: the prompt × provider matrix is a loop over several targets
*above* `execute`, not inside it. That is what lets the same driver work on a
single case.

**A suite that calls no target may define none.** The run never calls the
target for a reviewed answer or a calibration case, so a suite whose cases are
all of the two kinds may leave `target` out of `suite.py`; the run, `rejudge`
and `promote` treat it as any suite. A case the target answers needs one, and
loading it without one is refused, naming that case
([ADR 0059](adr/0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md)
§1).

### `Response`

| Field | Type | Default |
|---|---|---|
| `output` | `Output` | mandatory |
| `input` | `str \| None` | `None` |
| `cost_usd` | `float \| None` | `None` |
| `latency_ms` | `float \| None` | `None` |
| `usage` | `Usage \| None` | `None` |
| `metadata` | `Mapping[str, object]` | `{}` |

`input` is the rendered prompt. It lives here and not on the `Case` because
rendering happens inside the target: without it, `llm_rubric` would judge an
answer without knowing the question.

`Output` is a closed union: `str`, `Mapping[str, object]` (structured output,
tool call) or `Sequence[Message]` (a conversation). An empty sequence is an
empty conversation, not an error.

### Each case's time: `case_latency`

`case_latency(case)` takes a `CaseResult` and returns a `TimingSummary`:
`samples`, `median_ms` and `max_ms`, the median and the worst of the
`latency_ms` its recorded answers carry. It reads the answers and nothing
else, so a time exists exactly where they do: in a run of a suite that sets
[`record_responses`](#suiterecord_responses-the-answers-for-judging-them-again),
in that run's own document. A case whose answers carry no time, a reference
and a redacted document return `None`, which means *not recorded* and never a
time of zero. The judges' time is beside it, on
[`judge_time`](#how-long-a-run-took-duration-and-judge_time).

The report, the run page and `explain` print the same reading, and
`digline run --json` and `explain --json` carry it as `case_latency`, one
entry per case with `target` `null` where it is not recorded. Under
`--names project` the run's key is absent: a projection carries no answers.

### How long a run took: `duration` and `judge_time`

A run records how long it took, by phase, and how long its judges took on each
case, whatever the suite records. A reference keeps both, and so do a redacted
document and a projection: they are numbers
([ADR 0088](adr/0088-the-judges-time-and-a-runs-duration.md)).

**`Run.duration`** is a `Duration`, in milliseconds, or `None`:

- **`wall_ms`**: from the start of measuring until the run is ready to be
  written, summed over the legs that recorded one.
- **`target_ms`**: the calls to the target, each timed around the call. It is
  not the sum of `Response.latency_ms`, which the target reports and may leave
  out. A call that raised is in it.
- **`judges_ms`**: the judges' calls that answered. `None` where a judge of the
  run kept no time, as one written as a function does.
- **`legs_timed`**: how many legs recorded their time. There were
  `len(run.resumed_at) + 1`. Where that is more, `wall_ms` is *at least*, and
  every reading says so.
- **`left_out`**: the times that were not a finite, non-negative number.

There is no remainder, and none is derived.

**`CaseResult.judge_time`** is a `JudgeTime`: `samples`, how many judge calls
were timed, and their `median_ms` and `max_ms`. **`JudgeTime(0)` is a case that
called no judge**, and it has no median. `None` is *not recorded*, as on every
document written before 1.11: never read it as a zero.

**`Run.resumed_at`** holds when each leg after the first began: empty on a run
nobody resumed, and on a run resumed before 1.11, which did not record it.

Neither time is part of a run's equality, and no exit code reads one.
`compare` prints a line for the judges and one for the run, with both sides.
Its judges' line gives the median of the cases' medians, because a document
holds no judge call of its own to take a median over. `explain` and the report
have a section for each. `compare --json` carries `duration` and `judge_time`,
each with `now` and `before`; `explain --json` carries them and `resumed_at`.

A judge of your own that keeps a list of its calls' times as `call_ms`, as
`JudgeBase` does, is timed like the others.

### The trajectory a function target reports

`ToolsCalled` and `ToolCalledWith` judge what an agent called, and they read it
from two keys of `Response.metadata`. `default_mapper` hands that mapping to the
checks as `metadata["response"]` (`digline.run.driver`). A target that is a
plain function fills both keys itself:

| key | what it holds | read by |
|---|---|---|
| `tools` | the names of the tools called, in order: a list of strings, with `None` at the position of a call that carried no name | `ToolsCalled` |
| `tool_calls` | the same calls with their arguments, in order: a list of `{"tool": <name>, "arguments": <mapping>}`. `arguments` may also be a JSON string, which is decoded | `ToolCalledWith` |
| `steps` | the trajectory as steps: `{"index", "actor": "model", "finish"}` per call to a model, then `{"index", "actor": "tool", "tool", ...}` per tool call it asked for | `Subsequence`, `Before`, `Never`, `MaxSteps`, `EachStep` |

```python
def target(case: Case) -> Response:
    calls = [{"tool": "lookup_order", "arguments": {"id": "A-17"}}]
    return Response(
        output="Your order ships tomorrow.",
        metadata={
            "tools": [call["tool"] for call in calls],
            "tool_calls": calls,
        },
    )
```

**Absent is not empty.** Without the key, the check that reads it errors on
every case: a target that reports nothing is not a model that called nothing.
`[]` is the model calling nothing. `examples/langgraph/suite.py` fills both keys
this way, and `steps` beside them for the four checks below. A declarative HTTP
target derives the names from `tool_calls_path` alone
([`declarative.md`](declarative.md)).

**A fourth key, `timings`, is decided and not built yet.**
[ADR 0077](adr/0077-named-timings-inside-a-sample.md), accepted on
2026-12-09, adds `metadata["timings"]`: a mapping from a name to the
milliseconds of a part of the sample, such as the one call that decides. The
names the suite declares in `Suite.timings` are summarised on the run and kept
by the reference, and `LatencyBudget(timing=NAME)` gates on one. Until that
ships, the key is read by no check, recorded nowhere, and absent in a replay.

*Noted 2026-12-09, from 1.7.0, the paragraph above kept as written:* the key
is built. A value that is not a finite, non-negative number is refused,
naming the key, as a trajectory that contradicts itself is. Every name the
target reports is recorded on the answer under `record_responses`; the names
in `Suite.timings` are summarised on the run as `{samples, median_ms,
max_ms}`, kept by the reference and printed by `compare`, `diff`, `report`
and `explain`; a name the suite does not declare is said once by `run` and
enters no summary. A replay hands back the timings that were recorded
([ADR 0077](adr/0077-named-timings-inside-a-sample.md)).

| key | what it holds | read by |
|---|---|---|
| `timings` | a mapping from a name to milliseconds: `{"decision": 812.0}` | `LatencyBudget(timing="decision")`, and the run's summary for the names in `Suite.timings` |

**The trajectory turn by turn is `metadata["steps"]`.** `Response` has no
`steps` field: the per-turn trajectory of an agent is a key of
`Response.metadata`, as the calls are. `response.steps` is the recording
format's name for the same list ([`recording-format.md`](recording-format.md)),
not an attribute of this class. One `model` step per call to the model, in
order, each followed by a `tool` step for every call it asked for, with the
call's keys inline and the index counting from 0 across the whole list. An agent
that looked the order up on its first turn and answered on its second:

```python
def target(case: Case) -> Response:
    calls = [{"tool": "lookup_order", "arguments": {"id": "A-17"}}]
    steps = [
        {"index": 0, "actor": "model", "finish": "tool_use"},
        {"index": 1, "actor": "tool", **calls[0]},
        {"index": 2, "actor": "model", "finish": "stop"},
    ]
    return Response(
        output="Your order ships tomorrow.",
        metadata={
            "tools": [call["tool"] for call in calls],
            "tool_calls": calls,
            "steps": steps,
        },
    )
```

`MaxSteps(limit=2, count="model")` passes on it, with two model steps, and
`limit=1` fails. Where `tool_calls` is reported beside the steps, the tool
steps name the same calls in the same order. Otherwise the checks on the steps
error on the case, and in a suite that records answers the run itself is
refused, because the answer cannot be recorded.

### Four checks on the steps

An agent that handles a refund should look the order up before it refunds it,
should never delete the account, and should not loop. Four checks say so, each
binary, with nothing to declare that has a default (ADR 0060 §4):

```python
from digline.core import Before, MaxSteps, Never, Subsequence

assertions = [
    # it looked the order up, then refunded it, whatever it did between
    Subsequence(tools=["lookup_order", "issue_refund"]),
    # it never refunded an order it had not looked up first
    Before(first="lookup_order", then="issue_refund"),
    # it never deleted the account
    Never(tool="delete_account"),
    # it answered within six turns of the model
    MaxSteps(limit=6, count="model"),
]
```

- **What they read.** `Subsequence`, `Before` and `Never` read the names of the
  `tool` steps under `metadata["response"]["steps"]`, and where a response has
  no steps, the names under `tools`, as `ToolsCalled` does. `MaxSteps` reads
  the steps alone: counting turns from tool calls would read three calls of
  one turn as three turns. How a response gets its steps is in
  [`digline record`](record.md#steps-live).
- **`Before` passes where `then` was never called**, and its metadata says
  `then` was called zero times. *Both, and in this order* is
  `Subsequence([first, then])`.
- **An error, never a fail**, where the response reports neither steps nor
  tools (for `MaxSteps`, no steps), where a model step ended on `tool_use` and
  no tool step follows it, where the steps name other calls than `tool_calls`
  or `tools` beside them, and where a call reported without its tool's name
  decides the verdict.
- **Refused when built:** `Subsequence([])`, an empty name, `Before(a, a)`, a
  `limit` below 1, and `MaxSteps` without `count`. **Refused when the suite is
  built**, because every case is asked every check: `Never(x)` beside a check
  that asks for `x` or orders it, `Before(a, b)` beside `Before(b, a)`, and
  `MaxSteps(count="tool")` with a `limit` below a `Subsequence`'s length.
- **`Score.metadata`** holds counts, and names only where the check is about
  names: `Subsequence` writes `matched`, `expected`, `tool_steps` and
  `called`; `Before` `violations`, `first_calls` and `then_calls`; `Never`
  `occurrences`; `MaxSteps` `steps` and `limit`.
- **In a replay**, the three on order are judged from the recorded steps, or
  from the recorded names where no steps were recorded. `MaxSteps` is judged
  from the recorded steps, and refused by name for a run that recorded none:
  one produced before schema 23, or by a target that reports no steps.

In a TOML suite they are `subsequence`, `before`, `never` and `max_steps`.

### `EachStep`: a rule held against a state

`EachStep` holds a rule at every step it applies to, where whether the step is
allowed depends on what came before it
([ADR 0091](adr/0091-a-rule-held-at-each-step-against-a-state.md)):

```python
from collections.abc import Sequence

from digline.core import EachStep, Step


def authorised(before: Sequence[Step]) -> bool:
    state = False
    for step in before:
        if step.tool in ("request_authorisation", "check_authorisation"):
            state = step.result == "granted"
    return state


EachStep(
    name="refund_while_authorised",
    state=authorised,
    when=lambda step, state: step.tool == "issue_refund",
    rule=lambda step, state: state,
)
```

| Parameter | Type | What it is |
|---|---|---|
| `name` | `str` | mandatory, with no default: the identity reads no function, so the name is what tells two rules apart. A rule rewritten under the same name moves neither the identity nor the `config_hash` |
| `state` | `(Sequence[Step]) -> S` | given the steps before the one in hand, in order, returns whatever the rule needs |
| `when` | `(Step, S) -> bool` | whether the rule applies at this step |
| `rule` | `(Step, S) -> bool` | whether this step keeps it; called only where `when` said yes |
| `must_apply` | `bool`, `False` | a case where the rule applied to no step is a failure |

**`Step`** is a frozen dataclass: `index`, `actor` (`"model"` or `"tool"`),
`tool`, `arguments` (a mapping, `None` where none were reported or where they
are not a JSON object), `result` (text, `None` where nobody reported it),
`status` (`"success"`, `"error"` or `"not_reported"`) and `finish` (a model
step's). The functions are given the steps **as a run records them**, so a
re-judge computes the state the live run computed. A result a target reports
as an object arrives as `str()` of it: report JSON text to read it back. A key
a target adds to a step and a run does not record is not here.

- **One verdict for the case.** It fails where one step broke the rule.
  `Score.metadata` holds `steps_checked`, `steps_not_applicable` and, on a
  failure, `first_failed_step`, the index of the first step that broke it.
- **Where the rule applied to no step the check is
  [`not_applicable`](#a-check-that-does-not-apply)**, and `steps_checked` is 0.
  With `must_apply=True` it fails. Before 1.11 it passed, and a run written
  then is read as this one is.
- **An error, never a pass**, where the response reports no steps, where `when`
  or `rule` returns something other than a `bool` (a function that forgot its
  `return`), and where a call reported without its tool's name comes before
  any violation. A function that raises errors the case, as in any check.
- **Read from the steps alone**, like `MaxSteps`: a replay over a run that
  recorded none is refused by name.
- **In Python only.** A `suite.toml` holds no function, and says so when it
  names `each_step`.

[`steps.md`](steps.md#eachstep-while-the-authorisation-holds) has it in a suite
that runs.

### `Mapper`

`__call__(response: Response, case: Case) -> EvaluatorInputs`. It is **the
boundary**: everything entering the core enters as `EvaluatorInputs`.
`default_mapper` does the obvious thing; if you write your own, it stays the
only road in.

`EvaluatorInputs` is a frozen dataclass in `digline.core`, and what every check
reads. What `default_mapper` puts in each field:

| Field | Type | Default | Filled by `default_mapper` from |
|---|---|---|---|
| `output` | `Output` | mandatory | `Response.output` |
| `input` | `str \| None` | `None` | `Response.input`, the rendered prompt |
| `expected` | `Output \| None` | `None` | `Case.expected` |
| `context` | `Sequence[str]` | `()` | `Case.context` |
| `cost_usd` | `float \| None` | `None` | `Response.cost_usd` |
| `latency_ms` | `float \| None` | `None` | `Response.latency_ms` |
| `metadata` | `Mapping[str, object]` | `{}` | `{"case": Case.metadata, "response": Response.metadata}`, two keys so that neither overwrites the other |
| `unpriced` | `str \| None` | `None` | `Response.unpriced`, why a cost is `None` though the counts were read |
| `expect` | `Mapping[str, str]` | `{}` | `Case.expect`, or `{}` where the case declares none |

`Response.usage` has no field here: a check reads the counts a target also
copies into `Response.metadata`, as `ProviderTarget` does under
`input_tokens`, `output_tokens`, `cache_read_tokens` and `cache_write_tokens`,
and finds them under `metadata["response"]`. Nothing in `metadata` reaches a
`Score`.

Where no target is called, the driver builds the `Response` the mapper
receives from the case: a calibration case's `output` and `input` alone, and a
reviewed answer's `output` and `input`, with its steps under `steps`,
`tool_calls` and `tools` where it carries steps.

## Targets

### `Target`

Any callable `(Case) -> Response`. Most are functions, and nothing below is
required to write one.

### `ProviderTarget`

`digline.targets` carries the half of a provider target that has nothing to do
with the provider: composing the prompt, timing the call, pricing the tokens,
building the `Response`. A plugin writes one method.

```python
from digline_anthropic import AnthropicTarget

target = AnthropicTarget(
    prompt_file=Path(__file__).parent / "prompts/answer.md",
    system_file=Path(__file__).parent / "prompts/system.md",
    model="claude-sonnet-5",
    max_tokens=1024,
)
```

**No `temperature`.** `AnthropicTarget` refuses one, by name: Anthropic's API no
longer accepts it, and the `anthropic` SDK has not since 1.0.0.

**Why `Path(__file__).parent`.** A prompt file is read where the target is
built, and a relative path is read against the working directory, as `open()`
reads it: a target can be built with no suite present, in a test or a
notebook, and then there is no other directory to read it against. A bare
`"prompts/answer.md"` therefore reads whichever `prompts/answer.md` sits under
the directory the command was started from. Anchored to the suite file, the
prompt is the one beside it from anywhere.

The run records the file the target read, under its name relative to the
repository, because the target answers that path, absolute, through
`artifacts()`. A file the target read outside the repository is refused before
any call to the model. A `prompt_file` in a TOML suite is anchored to the suite
file's directory for you. (ADR 0045)

Real providers live in separate packages — `pip install digline` must not pull
somebody's HTTP client along with it — and the layering gate enforces it in both
directions: nothing under `src/` may import a plugin, and `digline.targets` may
not import an SDK.

### The plugin contract: `digline.providers`

digline finds a provider **by name, never by import**. A plugin registers
one object under the entry point group **`digline.providers`**, which is
`digline.targets.GROUP`, and the entry's name is the provider's name: the
first half of a coordinate such as `anthropic/claude-haiku-4-5`.

```toml
# the plugin's pyproject.toml
[project.entry-points."digline.providers"]
acme = "digline_acme:PROVIDER"
```

```python
# digline_acme/__init__.py
from digline.targets import Provider

PROVIDER = Provider(
    name="acme",  # the entry's name, repeated: a run records it
    target=AcmeTarget,
    judge=AcmeJudge,
    claim_judge=AcmeClaimJudge,
)
```

**What a provider offers** is a **`digline.targets.Provider`** and its three
factories, because a plugin is a target **and** a judge
([ADR 0004](adr/0004-every-plugin-is-a-target-and-a-judge.md) §1):

- `target`, which builds a `Target`, usually a
  [`ProviderTarget`](#providertarget);
- `judge`, which builds a `Judge`, and `claim_judge`, which builds a
  `ClaimJudge`, usually a `ScoreJudge` and a `ClaimCountJudge` on
  [`JudgeBase`](#judgebase-and-why-a-plugin-ships-two-of-them).

Each factory is **called with keywords**, and `model` is the one keyword the
contract fixes; every other is the plugin's own. `name` must be the entry's
name: a plugin that answers to another is refused when it is resolved.

**`digline.targets.resolve(name)`** imports the one plugin registered under
`name`, when it is asked and not before, and returns its `Provider`. It raises
**`digline.targets.ProviderNotFound`**, a `LookupError`, where no plugin
declares the name, where the entry gives an object that is not a `Provider`,
and where the `Provider` calls itself by another name. The message names what
to install.

**Whether a provider is installed, without importing it:
`digline.targets.installed()`** returns the names this environment declares
under the group, sorted. It reads the installed packages' metadata and imports
nothing, so asking it costs no plugin's SDK.

```python
from digline.targets import installed

if "bedrock" not in installed():
    print("this suite's judge needs digline-bedrock")
```

What `installed()` does not say:

- **That the plugin loads.** A name is declared by metadata. Whether the
  package imports, and gives a `Provider` of that name, is what `resolve`
  finds out, by importing it.
- **A plugin installed after the first call.** The answer is read once per
  process.
- **Which models a provider prices.** That is the plugin's price list, read
  from the object `resolve` returns.

A plugin may register a second group, `digline.recording_maps`, which the
recorder reads to know a client's call
([ADR 0058](adr/0058-the-recorder-a-call-recorded-where-the-application-makes-it.md)
§6). It is not part of what makes a provider a provider.

### `JudgeBase`, and why a plugin ships two of them

A plugin is a target **and** a judge (ADR 0004). `digline.core` declares `Judge`
and `ClaimJudge` and implements neither — the judge is injected, which is what
keeps an assertion a pure function — and `digline.targets` is where the box it
arrives in lives:

| | |
|---|---|
| `JudgeBase` | model, price list, and the counters below. A plugin writes `_complete` |
| `ScoreJudge` | `(prompt) -> JudgeReply`, satisfies `Judge` |
| `ClaimCountJudge` | `(prompt) -> ClaimReply`, satisfies `ClaimJudge` |
| `loads_lenient` | the JSON object in a reply, however the model wrapped it |
| `SCORE_SYSTEM` `CLAIM_SYSTEM` | what each judge is told, written against the shape `judge_prompt()` produces |
| `LANGUAGE_LINE` | the one line a declared `language` adds at the end of either |
| `RUBRIC_LANGUAGE_LINE` | the line a `ScoreJudge` with no `language` closes with: the rubric's language. |

```python
from digline.core import Faithfulness, LlmRubric
from digline_openai import OpenAIClaimJudge, OpenAIJudge

judge = OpenAIJudge(model="gpt-5-mini")
LlmRubric(
    rubric="One sentence, and it cites the passage.",
    judge=judge,
    threshold=0.8,
    tolerance=0.05,
)
Faithfulness(judge=OpenAIClaimJudge(model="gpt-5-mini"), threshold=0.9, tolerance=0.05)
```

Both protocols, always, because they answer different questions and a plugin
shipping only the first would leave `Faithfulness` with nothing to run on.

**Why it is not optional.** What a judge is sent is the model's *output* — the
thing decision 9 keeps inside the perimeter. A judge that cannot live where the
output lives forces the payload out of it, and no `Disclosure` in the suite
would say so: disclosure governs what leaves the run *document*, not what an
assertion did while producing it. `digline-openai` takes a `base_url`, so a
customer's own Azure deployment or vLLM judges its own runs.

**What judging cost.** `judge.calls`, `judge.spent_usd`, `judge.latency_ms` and
`judge.tokens` accumulate for the life of the object and are **never reset**: a
per-run figure is a delta the caller takes. A call that raises is not counted —
its cost is unknown, and counting it at zero is the undercount that reads as
good news. `Response.cost_usd` is the *target's* and does not include any of
this (ADR 0004 §3). For a target that calls a model through a client `wrap()`
returned, it is every call of the case, priced where the target has a price
list, a provider target's; a function target's is not known, even where it
returns one of its own, and the run says why
([`digline record`](record.md#steps-live)).

`judge.every_cost_known` says whether `spent_usd` is the whole of it. It is
`False` from the first call whose usage was not read or whose cost could not
be computed, which `uncounted_calls` and `unpriced_calls` count, and stays
`False` for the life of the object. Such a call adds nothing to `spent_usd`,
so a `0.0` beside `False` is a cost not known, not a cost of nothing (#569).

Since 0.16.0 the run **does** carry it: `execute()` reads these counters before
the first case and after the last, and writes the difference as the judge line
of `Run.usage` — which is why the delta is the shape, and why a suite that
reuses one judge object across runs still gets a per-run figure. Two assertions
holding the *same* judge instance are one bill; two instances configured
identically are two, and they add (ADR 0025 §4).

### `Run.usage`, and what a line means

`Run.usage` is two `CallTotals` — `target` and `judge` — or `None` on a document
that recorded none, which is every document written before schema 14 and never
a run that consumed nothing.

| Field | Meaning |
|---|---|
| `calls` | calls this line covers |
| `counted` | of those, how many reported their usage |
| `tokens` | the `Usage` counts, summed over the counted calls |
| `spent_usd` | what the line cost |
| `every_call_seen` | `False` where a call was made and is on no line, `None` where not recorded |
| `every_cost_known` | `False` where a call on the line had no known cost, `None` where not recorded |

`counted` below `calls` means the total covers **part** of the run — a target
that reports no counts, or a leg somebody resumed by hand without figures — and
`line.partial` says so. The CLI prints that parenthesis only when it is true,
and `--json` carries `partial` as a field so nothing has to derive it.

The totals cross a boundary; the per-call counts on a recorded response do not
(ADR 0025 §8).

**Two markers say whether a line is the whole bill, since schema 21** (#563).
`calls` counts the calls on the line and says nothing of the ones that are not:

- **`every_call_seen` is `False`** where digline knows a call was made and it
  is on no line: a target call or a judge call that raised. Its cost is
  unknown, so it stays off `calls` and `spent_usd`, and this says so. It is
  **`None`** where digline cannot know whether a call was made: a judged check
  whose judge is not one `judge_totals` can read, such as a judge written as a
  function, or a `Billable` judge that keeps no `raised_calls`.
  **A resumed run's judges' line holds every leg's calls** (#1208): the journal
  carries each case's judges' bill beside its target's. A program that calls
  `execute()` itself with `done` and `spent` passes the third, `earlier`, from
  `Pending.earlier`, beside the evidence
  [`done` needs](#results-kept-by-a-program-done-and-judged_under). Without it the line is the last leg's, `every_call_seen`
  is `False` or `None`, and the run records no `duration`. A run resumed by
  1.10 or before keeps the line it was written with.
- **`every_cost_known` is `False`** where a call is on the line and its cost is
  not known: a `Response` whose `cost_usd` is `None`, a target that returned
  something that is not a `Response`, and a provider reply whose usage the
  plugin could not read, `Completion(usage=None)`, on the target's line or on
  a judge's, where `JudgeBase` counts it in `uncounted_calls` (#629). Such a
  call adds nothing to `spent_usd`. **And a call whose counts were read and
  whose cost cannot be computed**, `Completion(usage=…, unpriced="…")` or a
  price list with no rate for tokens it reports: it is counted, its tokens are
  on the line, and `JudgeBase` counts it in `unpriced_calls` (ADR 0004 §8). It
  is **`None`** for a `Billable` judge that keeps neither count, or keeps one
  at zero and not the other: `true` is read off two zeros, never assumed.
- **Why a cost is not known is said once, after the bill.** `digline run`
  and `digline rejudge` print each distinct sentence a plugin or a price list
  gave, on standard error after the bill line, as *cost not computable: …*.
  With `--json` they are `unpriced`, a list in the envelope both commands
  print, empty where there was none. `execute()` and `rejudge()` hand them to
  `on_unpriced`. They are never in the run document. A list with a sentence
  means some line's `every_cost_known` is `false`; the other way round does
  not hold, because a cost can be not known with no one saying why: a reply
  whose counts were not read, or a target that states no cost and no reason.
  The MCP `run` tool carries it too: in clear as given, and under
  `--names project` each sentence withheld as
  `WITHHELD_WORDS["cost_reason"]`, the list keeping its length.

**A ceiling on the bill, before and during a run.** `execute(max_cost=USD)`
adds up, after each case and once `on_case` has it, what the run has measured
it spent, the target's line with the earlier legs' and the judges' share, and
above `USD` raises `digline.run.CostCeilingReached` before the next case. It
is a `RefusedError` whose `done`, `declared`, `spent_usd` and `ceiling_usd`
are the facts its sentence says; `digline run --max-cost USD` prints it with
the `--resume` command and exits 2. **It stops after the case that crossed the
ceiling, never inside it**, so a run can spend more than its ceiling by at
most one case, that case's target calls and judges together. That holds on a
resumed run too, where what the earlier legs' judges were paid counts. And how much one
case costs is not known before it is made: the cost is read from what the
calls report, and nothing a target or a judge declares bounds it. A ceiling that is not a positive finite
number is refused before the first call, by
`digline.run.refuse_cost_ceiling(max_cost)`, which raises `RefusedError` for
one and returns for `None` or a positive finite figure: `execute()` calls it,
and so does `digline run --check`, so the check gives the refusal the run
would. Before the run, `digline run` prints
an estimate read from the suite's newest stored run, `digline.host.estimate`,
and never compares the two. It reads the newest run of the
series the run names, where the suite has one; never a run that declares
`rejudged_from`; and the line names the series and configuration it read.
([ADR 0064](adr/0064-a-runs-cost-estimated-before-and-capped-during.md))

**What a sample cost and took, in `compare` and `diff`.**
`digline compare` closes with one line about the target's calls.
This run's cost and time per sample, mean and median, come from its recorded
answers where it kept them (`record_responses`), and otherwise its mean cost
comes from its bill: `spent_usd` over `calls`. The reference keeps no
recorded answer, because promotion drops them, so its side is the bill's
mean, and the line says in clear that the reference has nothing else: no
median and no time. What moved is read bill against bill, never this run's
recorded answers against the reference's bill. `digline diff` gives each
run's means and medians, and what moved from the first run to the second, in
argument order. A bill that does not know every call's cost gives no mean,
and the line leaves that side out. It is terminal text: no `--json` key
carries it, and `digline.report.per_sample` builds it.

**A ceiling on a series of runs.** A run's series
is the string `Run.metadata["series"]`, written by `digline run --series NAME`
or `--meta series=NAME` and held to the rule a suite's name follows
(`digline.host.checked_series`). `digline.host.series_spent(store, tenant,
suite, name)` adds up what the suite's runs that name it spent, finished or
not, and returns a
`digline.wire.series.Series`: `name`, `runs`, how many finished, `usd`, the
bills' two lines added up, and `every_cost_known` as above. **A run of the
series that did not finish is in `usd`**, on the cases its journal holds:
`unfinished_counted` is how many. It counts a run stopped before its first case
ended too, which adds nothing to `usd`: `Unfinished.cases_journalled` is `0`
there. Resumed and written, it is counted once, as a
run. `unfinished` is how many runs of the suite, of any series or of none, were
started and never written, which
[`unfinished_runs`](#runs-started-and-never-written-unfinished_runs) lists, and
`unfinished_unread` how many of their journals this digline cannot read: one
written by 1.10 or before names no series, so it is in no sum, and every
sentence says so. The sum is at least what was spent: a case that was
interrupted is on no record. `digline.host.series_ceiling(store, tenant,
suite, name, ceiling_usd, max_cost)` reads it before the first call and
returns a `SeriesCeiling`: `spent` is whether the series is at or above the
ceiling, and `holds` the ceiling the run is given, what is left or `max_cost`
where that is lower, passed as `execute(max_cost=…)`. `digline where --json`
and `digline explain --json` carry the series the run they read names as
`series`, `{name, runs, usd, every_cost_known, unfinished_runs,
unfinished_counted, unfinished_unread}`, or `null`.
([ADR 0073](adr/0073-the-cost-of-a-series-of-runs.md))
**The series' ceiling is held the same way, and can be passed the same way.**
The run is given what is left as its `--max-cost`, so it stops after the case
that crossed it, and the series can end above its ceiling by at most that
case. And what a run that did not finish spent is in the sum as far as its
journal reaches, the judges' calls included: a case interrupted half way is
on no record, and a journal written by 1.10 or before names no series, so a
series can then be above its ceiling with `series_spent` saying it is below.

In a sum, `False` wins over `None` and `None` over `True`, across cases,
judges and the legs of a resumed run. `None` is also what a document written
before schema 21 reads as, and what `CallTotals()` built by hand says: a line
nobody recorded claims nothing. `NO_CALLS` is the line of no call at all,
complete on both. In the run file a marker that is `None` is absent, and on
the wire it is `null`. The terminal's line says three facts, each with its
qualifier beside it: `target: 3 calls · counts: 120 in / 40 out, from 2 of 3
calls · cost: at least 0.008990 USD, not every call priced`. A fact whose
completeness is known and true is exact. The calls are a lower bound where
`every_call_seen` is `False` or `None`: *at least 3 calls, not every call
seen*, or *…, completeness not recorded*. The counts and the cost sum over the
calls and inherit that marker: where only it makes them incomplete, the
figure is exact *on the calls seen*. Where the cost's own marker is `False` or
`None` the cost is a lower bound, *at least …, not every call priced* or *…,
completeness not recorded*, whatever the calls' marker. Counts from only some
calls name that scope, *from 2 of 3 calls*, and take no second one; *counts:
none* is no measurement, not a zero. A sum that six decimals cannot show
reads *under 0.000001 USD* where its ceiling is known, with every call priced
or on the calls seen, and *more than zero* where it is not. Where no figure
can be printed the line says the state: *not known* where not every call was
priced and the known costs sum to zero, *completeness not recorded* where
that was not recorded. A line with no call on it reads *not recorded*, with
no figure: a judge written as a function made its calls, and `0.000000 USD`
would say it cost nothing (#569). A line on which no call
answered while digline knows calls were made, because every one raised, reads
*no call answered, calls made and cost not recorded; not every call seen*,
with no count and no figure. `calls` counts the calls that answered, how many
were made is recorded nowhere, and a call that raised may have been billed.

**`thinking_tokens` is a breakdown, not a fifth quantity.** A model that reasons
before it answers is billed for tokens nobody reads, and since schema 15 `Usage`
says how many of its `output_tokens` those were. They are **inside**
`output_tokens` — both providers that report the split count them there — so the
money is already counted and `Pricing.cost` does not read the field. That is the
opposite of `cache_write_tokens`, which sits outside `input_tokens` and must be
added (ADR 0026 §2).

Three states, and the middle one is the reason there are three: `None` is *the
provider, or this SDK, did not report a split*, `0` is *it reported one and this
reply did no thinking*, and a count above `output_tokens` is refused as a
malformed reply rather than clamped. A total folds two reported sides and stays
`None` if either side is unreported — an unknown amount of thinking is not zero
thinking, and a fold that treated it as zero would report less than the truth.

Anthropic documents its count as **re-tokenised, and therefore approximate**: it
is derived after the fact, so it may not reconcile to the digit with
`output_tokens` or with anything else. Nothing downstream derives anything from
it (ADR 0026 §4).

**Reading a reply.** Lenient about the wrapping — a bare object, a ```` ```json ````
fence, or an object with prose around it all read correctly, because
`response_format` is an optimisation and half the compatible providers refuse
it. Strict about the content: a missing `score`, a score outside `[0, 1]`, a
missing `reason` or a fractional claim count all raise, and `LlmRubric` turns
the exception into **`error`** — neither green nor a regression.

**A reply with no JSON object is asked for once more.** The second call quotes
the first reply and asks for the object alone; it is timed, priced and counted
on the judge's line like the first. Where it holds no object either, the
sample is an `error` whose reason quotes the first reply, so the judge's prose
is what a reader sees. An empty reply, and an object with a wrong field, are
not asked again. ([ADR 0004](adr/0004-every-plugin-is-a-target-and-a-judge.md)
§4, as noted 2026-11-12)

**A reply cut at the cap says it was cut.** Where neither reply held an
object and the provider said one stopped at the cap (`finish` is `length`),
the reason reads *the judge's reply stopped at N tokens, its max_tokens of N,
before it held a JSON object*, with the remedy, instead of *no JSON object*.
Both instructions, `SCORE_SYSTEM` and `CLAIM_SYSTEM`, ask for the object
before any other word. The judges of the three plugins, Anthropic, OpenAI
and Bedrock, default to `max_tokens=1024`.

**A judge can be asked for its reason in a language.** `JudgeBase` takes
`language=`, which every plugin's judge passes on: a name of one line of
letters, spaces and hyphens, at most 40 characters, and anything else is
refused by the argument's name when the judge is built. Declared, the
instruction the judge is asked under, its `instruction`, is the class's
`SCORE_SYSTEM` or `CLAIM_SYSTEM` followed by `LANGUAGE_LINE`, *"Write the
reason in Italian; the score and the JSON shape are unchanged."* Its digest
in `judge_config` is of that instruction, so it moves, and `language` is
recorded beside `temperature`. Undeclared, a `ScoreJudge`'s instruction is
`SCORE_SYSTEM` followed by `RUBRIC_LANGUAGE_LINE`, *"Write the reason in the
language the rubric is written in; the score and the JSON shape are
unchanged."*, and nothing is recorded beside `temperature`. Before
1.6.0, it was `SCORE_SYSTEM` exactly, so the digest moves once
and the first `compare` against an older reference says the judge changed.
A `ClaimCountJudge` has no rubric, and undeclared it is asked under
`CLAIM_SYSTEM` exactly, as before. The class attribute is
`default_language_line`; a subclass may set its own, or `None`.
([ADR 0068](adr/0068-a-judge-set-up-in-the-suite-toml.md) §1, as amended
2026-12-01 and 2026-12-06)

```python
from digline_anthropic import AnthropicJudge

judge = AnthropicJudge(model="claude-haiku-4-5", language="Italian")
```

**A reason that writes out another score is an `error`.** `SCORE_SYSTEM`
says to grade the output alone: *"The input and the context are reference:
the context is what the system was allowed to use, not what you grade."* And
where a reason writes a score out, *score 1*, *score: 0.5*, *score of 0.8* or
a fraction of 1 such as *1/1*, and none of those it writes is within 0.01 of
the `score` returned, the reply is refused as `ScoreJudge` refuses any
malformed one: the sample is an `error` whose reason opens *reason and score
disagree*, kept in the run, and `digline explain` says it under its case
where the samples disagreed. A reason that writes no score is not read, and
*3/5* is a count, not a score. `ClaimCountJudge` is not read this way: its
reason states counts.

### `PromptTemplate`

A prompt file, its digest, and the variables it asks for. Read at construction,
so a path that does not exist fails when the suite is imported.

Substitution is a regex over `{identifier}` — **not** `str.format`. A real
prompt contains JSON, and `format` raises on `{"role": "user"}`; here every
other brace is left exactly as written.

Values render deterministically, because the same `vars` must give the same
prompt on the next machine: strings as they are, numbers and booleans through
`str()`, mappings and sequences as JSON with sorted keys and no spaces. Anything
else is refused by name — an object's `str()` may carry a memory address.

### `Pricing`

USD per million tokens, declared in code by the plugin and replaced by you in
one argument:

```python
AnthropicTarget(
    ...,
    pricing=ANTHROPIC_PRICING.override(
        "claude-sonnet-5", ModelPrice(input_per_mtok=2.5, output_per_mtok=12.0)
    ),
)
```

A price list is a fact about a day, and the plugin's carries the date it was
read. digline does not cut a release because a price moved.

**An unknown model raises.** A model priced at zero passes every `CostBudget`
there is, quietly and in the direction of good news, which is fixed decision 3.

**Tokens of a kind the list has no rate for are not priced, and not zero.**
`Pricing.why_unpriced(model, usage)` says why, or `None` where the list can
price the counts, and the reading asks it before `cost`. The call is then
counted with its tokens and without a cost, and the run prints the sentence
after the bill (ADR 0004 §8). `cost` itself still raises on those counts, for
a caller that does not ask first. Every list built from `Pricing` —
`override`, `free`, `[target.pricing]` — answers for its own rates, so a list
of yours with no cached-read rate moves without doing anything.
**A subclass that overrides `cost` overrides `why_unpriced` too**, or it is
read as unpriced before its own `cost` is asked.

### `HttpTarget`

For an application digline cannot import — a JVM service, a Go binary, anything
behind a gateway. It posts a body built from the case and reads the answer out
of the response by dotted path.

```python
from digline.targets import HttpTarget

target = HttpTarget(
    "http://localhost:8080/classify",
    request=lambda case: {"text": case.vars["text"]},
    output_path="data",
    cost_path="usage.cost_usd",
    latency_from_response="usage.elapsed_ms",
    config_path="config",
)
```

| Argument | |
|---|---|
| `url` | where to post |
| `request` | `(Case) -> Mapping`, the JSON body. A callable, not a template: a real payload has shapes a template cannot |
| `output_path` | dotted path to what the assertions judge |
| `cost_path` | dotted path to the cost, or `None` |
| `latency_from_response` | dotted path to the time the service reports. Left out, digline measures the round trip instead — which includes the network, and is a different number measuring a different thing |
| `config_path` | dotted path to an object saying which model answered and how it was set up, or `None`. See below |
| `expect_config` | the configuration the suite expects the application to report, or `None`. A contradiction errors the case. See below |
| `tools_path` | dotted path to the tool names the model called, in order, or `None` |
| `tool_calls_path` | dotted path to those calls with their arguments, or `None`. Declared alone, the names are derived from it |
| `usage_path` | dotted path to an object of token counts, by `Usage`'s own field names, or `None` |
| `headers`, `timeout` | as you would expect |

Every `*_path` is a dotted path **into the JSON answer**, never a file. Declared
as `str`, deliberately: the declarative loader resolves a `Path`-annotated
parameter against the suite's directory, which would turn `data.answer` into a
filename nobody wrote.

#### `config_path`: the configuration, when the model call is on the other side

The call happened in your application, so your application is the only one that
can say what made it. `config_path` names a JSON object in the answer:

```json
{"provider": "openai", "model": "gpt-4o-mini",
 "temperature": 0.0, "max_tokens": 512}
```

It becomes `Run.target_config`, so `compare` names what moved —
`model gpt-4o-mini → gpt-4o` — instead of reporting the configuration as
unchanged (ADR 0005 §8). Left out, the target declares nothing, which is what it
has always done: absent is not a change.

The keys are a **closed set**, and one that is not in it is refused by name
rather than recorded: `provider`, `model`, `max_tokens`, `temperature`,
`top_p`, `top_k`, `seed`, `region`, `base_url`, `response_format`, `json_mode`.
`provider` and `model` are required. A `null` reads as *not sent*, so the key is
absent. A `base_url` is reduced to host and port before it is recorded — never
the scheme, the path or the userinfo — and withheld under redaction like any
other.

The first answer is the run's configuration, and a later one that disagrees
**errors its own case**: one run measures one system, so two set-ups are two
runs.

#### `expect_config`: the review that makes the value worth recording

Everything above checks the *shape* of what your application reports. Nothing
checks that it is true — over HTTP the measured party writes every field, so the
`provider` and `model` in a run are values nobody reviewed, and they cross a
boundary in clear. `expect_config` is the repair (ADR 0030 §4): the suite
declares, the application agrees, and a contradiction is refused.

```python
target = HttpTarget(
    "http://localhost:8080/classify",
    request=lambda case: {"text": case.vars["text"]},
    output_path="data",
    config_path="config",
    expect_config={"provider": "gemini", "model": "gemini-2.5-flash"},
)
```

The value in the record is then one a reviewer wrote in a file that went through
a pull request, and the application's part is reduced to agreeing with it.

**The keys you name are the keys checked** — partial on purpose, so declaring
`model` does not oblige you to declare a temperature chosen on the other side of
HTTP. Nothing is mandatory. A declared key the application never reports is a
mismatch too: absence is not agreement.

A mismatch **errors its cases**, like the rotation above and for the same reason,
and it cannot be caught earlier: `preflight` sends a `HEAD`, and an `HttpTarget`
has nothing to declare until it has answered. Four things are refused at
construction instead, because each would otherwise produce a green run that
reviewed nothing: `expect_config` without `config_path`, an empty
`expect_config`, a key outside the closed set, and a value that is not a scalar.

It is recorded **beside** `config_hash` and never inside it, so adding the key
costs no re-promotion and a declared model rotation stays comparable (ADR 0030
§7).

**A run says whether the configuration was reviewed.** `SystemConfig.reviewed`
holds the keys `expect_config` declared, which the reported configuration
agreed with. An empty one is *not reviewed*: the suite declared none, and every
value came from the application. `digline log` and the report say it beside the
model, and `compare` does not move: a review is not a parameter.

#### Who reported a configuration

`Run.target_config` and `Run.judge_config` are each a `SystemConfig`, and
`reported` says who said what it holds:

| `reported` | Meaning |
|---|---|
| `"declared"` | the target or the judge has a `config`, and this is it. Empty is *declared empty* |
| `"answer"` | it arrived in the answer, from the application: an `HttpTarget` with `config_path` |
| `"nothing"` | a target or a judge with no `config` to declare, such as a plain function |
| `"no_instrument"` | the judge's side only: the suite holds no judged check |
| absent (`None`) | *not recorded*: a run written before 1.11, or one built by hand |

`reviewed` is present only beside `"answer"`, and absent is *not recorded*. It
is absent too where no answer brought a configuration. A run written before
1.11 holds neither, `digline migrate` writes neither, and no reading says *not
reviewed* of it ([ADR 0084](adr/0084-not-recorded-and-declared-empty.md) §3, §4).

A target of your own that learns its `config` from the application's answers
says so with `config_reviewed`, the `LearnsConfig` protocol: the keys you hold
the answer to, empty where you hold it to none, or `None` where the target
declares its configuration itself.

`preflight` asks whether **anything is listening** before the first case, so a
service that is down fails once with a sentence instead of once per case with a
stack trace. A `404` or a `405` counts as an answer: something is there and the
request was wrong, which is a different problem from nothing being there.

`urllib` only — digline has one runtime dependency and this is not where it
acquires a second. If you need retries, pooling or an auth flow, pass your own
callable: a target is any `(Case) -> Response`.

### What a target may also answer

Each is optional. A target that has the member is asked; a plain function is left
alone.

| Protocol | Asked by | For |
|---|---|---|
| `artifacts() -> Sequence[Path]` | the CLI, on `run` | merged into `Run.artifacts`, so `Suite(artifacts=…)` need not repeat a path the target already knows (ADR 0003). Each path absolute, the one the target read: a relative one is refused, naming the target (ADR 0045 §5) |
| `preflight(cases) -> None` | `execute()`, once, before the first call | raises naming **every** gap at once |
| `config -> Mapping[str, ConfigValue]` | `execute()`, before the first call **and after the last** | recorded as `Run.target_config` (ADR 0005). Asked twice so a malformed one fails before the suite is paid for, and a target that can only learn it by answering — `HttpTarget`, or any plugin recording what the provider said answered — still records one |
| `answers = "captured"` | `execute()`, before the first call | the target reads captured answers back, and the run says it asked the system nothing (ADR 0089). Any other value is refused. A function declares it with `replays_captured(fn)` |

`ProviderTarget` implements the first three. `preflight` checks that each case provides
every variable its templates ask for, and that the model has a price — both are
cheaper to discover before the run than on case thirty-seven with thirty-six
paid calls behind it. It happens in the driver rather than in `Suite`, so a
script calling `execute()` directly is covered too, and so that a `Suite` stays
a declaration that knows nothing about how its outputs are produced.

### `_complete`: what a plugin returns

One method, and it returns a **record**:

```python
def _complete(self, prompt: str, system: str | None) -> Completion:
    reply = self._client().messages.create(**request)
    return Completion(
        text=text_of(reply),
        usage=usage_of(reply),
        finish=finish,  # "stop" | "length" | "tool_use" | "filtered" | "other"
        finish_raw=raw,  # the provider's own word, verbatim
        tools=("search",),  # names, in order — `None` if none were reported
        model=reply.model,  # what the provider said answered
        fingerprint=None,  # OpenAI's `system_fingerprint`, where there is one
    )
```

Everything after `usage` defaults, so a provider that reports none of it writes
`Completion(text, usage)`. **The old `(text, Usage)` pair is still accepted and
always will be** — a plugin written before ADR 0004 §6 keeps working unchanged,
and the pair is the honest return for a provider with nothing else to say.

Three rules a plugin follows, because getting any of them wrong is a boundary
mistake rather than a formatting one:

- **`finish` is normalised, `finish_raw` is not.** The vocabulary is
  `digline.core.Finish` and it is what an assertion is written against, so one
  check works on every provider. Use `finish_of(word, TABLE)` for the
  translation: a word the table does not know becomes `other`, **never `stop`**,
  because calling an unrecognised ending "it finished normally" would turn a
  truncated run green the day a provider adds a stop reason.
- **`tools=None` and `tools=()` are different facts.** `()` is the model calling
  nothing; `None` is nobody reporting. `ToolsCalled` errors on the second rather
  than announcing that no tool was called.
- **A call without a name is `None` at its position, never `""` or `"None"`.**
  None of the three SDKs validates a reply, so a server that leaves the name
  out hands over `None` or no key. Write `ToolCall(tool=None, …)` and `None` in
  `tools`, in the same place. `ToolCall` refuses `""`. The run document omits
  `tool` for such a call and writes `"tool_absence": "not_reported"`, never
  `"tool": null`, which every reader before schema 13 turns into a tool named
  `"None"`. A plain-function target says the same with `"tool": None` in
  `metadata["tool_calls"]`. (ADR 0018 §1, amended 2026-09-17)
- **`usage=None` is *not recorded*, never zero.** Where a count the plugin
  needs is absent from the reply — a field its SDK renamed, or one older than
  the SDK installed — hand over `usage=None`, not a `Usage` with a `0` in it.
  The call is still on the line; its tokens and cost are not, and
  `every_cost_known` says so. A count read and found zero is a measurement and
  stays a `0`. (#629)
- **`unpriced` is a cost you cannot compute over counts you read.** Where the
  counts are known and no rate is — a geography or a cache write your price
  list has no rate for — hand over the counts and `unpriced="…"`: a sentence
  saying why, written for the person who ran the command, who reads it after
  the bill. The case is judged; the call is on the line with its tokens, and
  its cost is not. It is refused beside `usage=None`, which already says the
  cost is not known, and refused empty. (ADR 0004 §8.2)
- **`model` is read out of the reply, never copied from the request.** Echoing
  the requested id back would manufacture the one fact it exists to obtain, and
  would do so identically whether or not the model had rolled underneath. A
  provider that does not say records nothing — `Bedrock` Converse is the case.

`finish`, `tools` and `steps` reach `Response.metadata`, which is **not
persisted** as it is. Under `record_responses` a recorded response keeps those
three from schema 23, beside `tool_calls`, so a replay judges the trajectory the
live run judged (ADR 0057, ADR 0060 §5). The rest of the metadata reaches a run
file only as what an assertion measured out of it, through `Score.metadata`.

### `config`: what decided how the model answered

A run records the verdicts, the rules that judged them, the files under test that
produced them — and, since ADR 0005, the system that answered:

```python
@property
def config(self) -> Mapping[str, ConfigValue]:
    return {
        **super().config,
        **sent(max_tokens=self.max_tokens, temperature=self.temperature),
    }
```

Flat, scalar, and only what was actually sent — `sent()` drops an unset
parameter rather than writing `None`, because "the provider's default applied"
and "we sent nothing for it" are different facts. `provider` and `model` are
always present; a target that declares neither declares nothing, which is what
a plain function does and is not a change.

It does **not** enter `config_hash`, for the reason `Suite.artifacts` does not:
two runs at two temperatures have to stay comparable, and that comparison is the
experiment. What it gives instead is the **named delta** — `temperature 0.3 →
0.7` in the report, in the terminal and in `--json` — and, where a regression
lands in the same comparison, the sentence *"this drop coincides with
temperature 0.3 → 0.7"* beside it.

Two of the recorded fields are **observed rather than sent**, and they come out
of the record above: `resolved_model` — what the provider said answered, where
the target sent an alias — and `fingerprint`. Absence means something different
for them: not *we did not send it*, but *the provider did not say*. They are
what catches a model that rolled under an alias nobody edited; a rotation part
way through a run errors that case, while a rotated `fingerprint` simply goes
absent. `fingerprint` is withheld under redaction, because on a custom
`base_url` its value is written by a server nobody here reviews. (ADR 0005 §9)

`JudgeBase` answers the same property, and a judge's is recorded separately as
`Run.judge_config`: a judge that moved is a change of measuring *instrument*, so
the scores stop being comparable with the baseline whatever the target did, and
the report says so rather than leaving it to be noticed. Beside `provider`,
`model`, `max_tokens` and `temperature` it records the digest of the judge's
instruction, its class's `system`, sixteen hex characters of its sha256: under
`score_prompt_digest` for a `ScoreJudge` and `claim_prompt_digest` for a
`ClaimCountJudge`. A judge asked under new words is a new instrument, and a
comparison says the judge changed. Each key is merged over the judges that
write it, so a suite holding both kinds on one model keeps both
(`JUDGE_PROMPT_DIGESTS`, ADR 0068 §3).

A suite may hold several judges, so `judge_config` records **which** instruments
graded as well as how: `identities` is the set of distinct `provider/model`
labels bound in the run, always recorded, and `values` carries the merged set-up
only when that set has one element. Replacing one of two judges arrives as one
identity removed and one added — never as `model a → b`, which stops being true
the moment a suite grades with three.

What is out, and why. `additional_request_fields` and `extra_body` are the
escape hatch, outside the plugin's own signature, and what is outside the
contract is outside the record. `prefill` is *prompt* — put in the model's mouth
— so it belongs to `Suite.artifacts`, where it gets a diff rather than a scalar.
`token_param` only decides which argument carries the cap that is already
recorded. `response_format` **is** in, reduced to its `type`, and so is the
judge's `json_mode`: they change the shape of the answer, so a regression can
coincide with them.

`base_url` records the **host** — never the path, never the userinfo — because
it is the one recorded field that describes the client's own topology, and it is
the one redaction keeps back.

## The assertions

Every assertion is an immutable dataclass and a pure function
`(EvaluatorInputs) -> Verdict`. A check holds for **every case that declares
what it reads**, and a case that does not is not asked it. Most checks read
nothing of the case, so they hold for every case. One declared with
`needle_from`, `affix_from` or `rubric_from` reads a key of the case's
`expect`, and is asked only of the cases that declare that key
([below](#an-expectation-per-case-needle_from-affix_from-rubric_from)).

| Assertion | Parameters | Threshold | Accepts |
|---|---|---|---|
| `Equals` | — (compares against `Case.expected`) | `1.0` | text, structured, conversation |
| `Contains` | `needle` or `needle_from`, `case_sensitive=True` | `1.0` | text |
| `NotContains` | `needle` or `needle_from`, `case_sensitive=True` | `1.0` | text |
| `Affix` | `affix` or `affix_from`, `at="start"\|"end"`, `case_sensitive=True` | `1.0` | text |
| `Regex` | `pattern` | `1.0` | text |
| `Length` | `minimum`, `maximum`, `unit="characters"\|"words"` | `1.0` | text |
| `Levenshtein` | — (compares against `Case.expected`) | `0.9` | text |
| `OneOf` | `choices` or `choices_from`, `field`, `case_sensitive=True` | `1.0` | text, structured with `field` |
| `IsJson` | `top_level="any"\|"object"\|"array"` | `1.0` | text |
| `JsonSchema` | `schema` | `1.0` | text, structured |
| `LlmRubric` | `rubric` or `rubric_from`, `judge`, **`threshold`**, **`tolerance`** | mandatory | text, conversation |
| `CostBudget` | `max_usd`, **`tolerance`** | `0.5` | all |
| `LatencyBudget` | `max_ms`, **`tolerance`** | `0.5` | all |
| `PiiAbsent` | `patterns=ITALIAN_PII` | `1.0` | text |
| `Faithfulness` | `judge` (`ClaimJudge`), **`threshold`**, **`tolerance`** | mandatory | text |
| `FromAutoevals` | `scorer`, **`threshold`**, **`tolerance`** | mandatory | text |
| `ToolsCalled` | **`expected`** (the tool names, in order) | `1.0` | all |
| `ToolCalledWith` | **`tool`**, **`arguments`**, `match` (`exact` or `subset`) | `1.0` | all |
| `Subsequence` | **`tools`** (these, in this order, anything between) | `1.0` | all |
| `Before` | **`first`**, **`then`** | `1.0` | all |
| `Never` | **`tool`** | `1.0` | all |
| `MaxSteps` | **`limit`**, **`count`** (`model` or `tool`) | `1.0` | all |
| `EachStep` | **`name`**, **`state`**, **`when`**, **`rule`** (three functions), `must_apply=False` | `1.0` | all |

In bold what **has no default and must be declared**. `LlmRubric` because an LLM
judge is not reproducible; the budgets because cost and latency are noisy by
nature — tokens, retries, network — and an implicit tolerance of zero would turn
ordinary noise into a regression on every run.

All of them also accept `name` and `tolerance`. Changing `name` changes the
assertion's identity and produces `new` + `missing` in the comparison.

An `Output` branch that is not accepted produces **`error`**, never a silent
conversion: `Contains` on a dictionary does not stringify it to search inside.

None of these can be vacuously green, and construction refuses it:
`Contains("")` passes on everything, `NotContains("")` fails on everything,
`Affix("")` is true at both ends, `Length()` with no bounds passes on
everything. Those are four `ValueError`s when the suite loads, not four green
runs.

### An expectation per case: `needle_from`, `affix_from`, `rubric_from`

When each case expects something of its own, the
check reads it from the case, by the name of a key in `Case.expect`:

```python
from digline.core import Contains, NotContains
from digline.run import Case

checks = [Contains(needle_from="must"), NotContains(needle_from="must_not")]
cases = [
    Case(
        id="where-is-4821",
        vars={"ask": "Where is order 4821?"},
        expect={"must": "4821", "must_not": "refund"},
    ),
    Case(
        id="how-do-i-return",
        vars={"ask": "How do I send it back?"},
        expect={"must": "label"},
    ),
]
```

`Contains`, `NotContains` and `Affix` take `needle_from` and `affix_from`
beside `needle` and `affix`, and `LlmRubric` takes `rubric_from` beside
`rubric`. Exactly one of the two is declared, and the check refuses both or
neither when it is built.

**A list of texts, for `OneOf`.** A value in
`expect` is a text or a list of texts, `ExpectValue = str | list[str]`.
`OneOf(choices_from="labels")` reads `expect["labels"]` and passes when the
output, or the text at its `field`, is exactly one of them; a single text is
a list of one. A list is held as its texts are: an empty list, an empty text
in it and a text listed twice are refused, naming the case. A check that
reads one text, `Contains`, `NotContains`, `Affix` or `LlmRubric`, meets a
list under its key as an `error` that says so, never as a pass on the list's
first text. A list's `expect_digest` is of its texts sorted, so the same list
in another order is the same expectation, and a text's digest is what it was
before. ([ADR 0069](adr/0069-an-expectation-per-case.md) §2, as amended
2026-12-06)

```python
from digline.core import OneOf
from digline.run import Case

check = OneOf(choices_from="labels", field="data.label")
cases = [
    Case(
        id="t-01",
        vars={"ask": "My parcel never came"},
        expect={"labels": ["refund", "shipping"]},
    ),
    Case(id="t-02", vars={"ask": "Thanks!"}, expect={"labels": "other"}),
]
```

`field` is a dotted path, as `HttpTarget`'s `output_path` is. A path the
output does not hold, or one that holds anything but text, is an `error`, as
`Equals` on two kinds of output is, and never a `fail`.

- **What the check is.** The key's name is part of the check: it enters the
  identity and `config_hash`, so `needle_from="must"` and
  `needle_from="phrase"` are two checks. The values never enter either: a
  case's expectation rewritten between two runs pairs with the same check.
  A `Contains` declared without `needle_from` has the identity it had
  before 1.5.
- **A case that declares no value is not asked the check.** It is not an
  `error`, which would read as the harness failing, and not a pass, which
  would be vacuous. Above, `how-do-i-return` is not asked `not_contains`.
  The plan line before the run says it (*not_contains is not asked of 1
  case, which declares no expect.must_not*). A check no case declares a
  value for is idle, and `digline where` names it as it names any idle
  check. An aggregate over the check (`over="contains"`) counts such a case
  apart, as *N not asked* in its reason, never as suspended.
- **A calibration case or a reviewed answer** that would meet a check
  reading a key it does not declare is refused when the suite is assembled,
  by the case's name. These two name the check they are asked, and a band or
  a person's yes with nothing to hold says nothing.
- **Called on its own**, with inputs that carry no value for the key, the
  check returns an `error` naming the key, never a pass.
- **A moved expectation is said.** The verdict records `expect_digest`, a
  digest of the value it read, in its metadata. `digline compare` and
  `digline diff` read the two documents' digests and say *the case's
  expectation changed* for that case and check, on the row and in the
  sentence, with `expectation_changed` on each row and
  `expectations_changed` beside it in `--json`. No exit code moves: the
  check is the same.
- **The digest is payload.** A short needle can be guessed from its digest,
  so it never crosses: a redacted document and a projection carry none.
  Compared with a redacted or projected reference, a run that read
  expectations cannot say whether one moved, and says that instead
  (`expectations_unread` in `--json`).

([ADR 0069](adr/0069-an-expectation-per-case.md))

### `PiiAbsent`: the counts travel, the text found never does

Binary on purpose: "a bit of PII" is not a degree of quality, and a graded score
would invite a threshold meaning "some leakage is fine".

`Score.metadata` carries one entry for **every** declared pattern — including
the zeroes, because `pii_iban: 0` also says "we looked", and stable keys are
what lets a sampled run fold its metadata — plus `pii_total`. Neither the
`reason` nor the metadata ever carry what was found: it is payload, and it is
payload precisely *because* it is an identifier.

**The counts are not all equally certain**, and that has to be known when
reading them:

| Pattern | Check | How to read the count |
|---|---|---|
| `iban` | mod-97 (ISO 13616) | "I found one" |
| `codice_fiscale` | check character | "I found one" |
| `partita_iva` | Luhn | "I found one" |
| `email` | — | "worth a look" |
| `phone_it` | — | "worth a look" |

Without the checksum any eleven-digit sequence is a VAT number — an invoice
total in cents, an order reference, a timestamp — and an assertion that cries
wolf is an assertion that gets switched off. For email and phone no checksum
exists: they over-report by construction, and it is right that which two they
are should be known.

Spaces are tolerated **inside** the pattern, not stripped from the text:
stripping them would catch `IT60 X054 …` but would also weld neighbouring words
into identifiers nobody ever wrote.

Extensible by construction — `patterns` is a tuple:

```python
PiiAbsent(patterns=(*ITALIAN_PII, PiiPattern("badge", r"\bEMP-\d{5}\b")))
```

Text only: in a `structured` output, deciding which fields contain prose is a
decision, and taken silently it ends up scanning the keys instead of the values.

### `Faithfulness`: the judge decomposes, the core divides

`ClaimJudge` is a protocol separate from `Judge` because they answer different
questions: `Judge` returns a score it decided itself, `ClaimJudge` returns
**what it found** — `ClaimReply(supported, total, reason)` — and the core does
the division. A model asked for the fraction returns a number nobody can check;
two counts can be contradicted by arithmetic, and indeed `supported > total` is
refused at construction.

**Why the tolerance is mandatory.** `total` is decided by the judge, and two
judges on the same text count different claims: the same paragraph is three
claims for one and five for another, so **the denominator moves even when the
output does not**. This is a different noise from a judge scoring the same text
differently: it is structural, and no threshold absorbs it. The remedy is
`Suite.samples` with `Repeated` — several judgements on the same output, folded
by `min_agreement` before the verdict is settled. The tolerance covers the
oscillation that remains.

Empty `context` → **`error`**: faithfulness to nothing is the vacuously green
assertion. `total == 0` → **`error`** as well: an output that claims nothing has
no fraction to report, and calling it `1.0` would reward saying nothing.

Text only: in a conversation or in a `structured` output, deciding which part
holds the claims to check — the last turn? every assistant turn? which fields? —
is a real decision, and must not be taken silently.

### `FromAutoevals`: autoevals scorers as assertions

`Score` deliberately has the same shape as `autoevals.Score`, so adapting a
scorer costs a handful of lines and their taxonomy becomes compatibility instead
of work to redo. Nothing in `digline.core` imports `autoevals`: the protocol is
structural, and the core does not acquire a dependency for a shim.

One delicate point, and it is the constraint from ADR 0001: in autoevals
`score is None` means "skip". Here it becomes **`error` with a mandatory
reason**, never `pass`. A skip turning green would be a vacuously green
assertion dressed up as interoperability. A legitimate skip — "this assertion
does not apply to this case" — stays a decision of the driver, which simply does
not invoke it.

**Two things digline cannot see about an adapter.** Both let a result be kept
that a new run would not give, by `digline run --resume` and by
[`execute(done=...)`](#results-kept-by-a-program-done-and-judged_under), and
both leave a baseline promotable. They are declared, not closed.

- **A scorer that is not a dataclass is its type's name and nothing more.**
  autoevals' own scorers are ordinary classes, so changing the model, the
  prompt or any setting of one moves no digest. **Declare the scorer as a frozen
  dataclass** whose fields are what decides its score, and every field is read:

  ```python
  @dataclass(frozen=True)
  class Factual:
      model: str = "gpt-5"

      def __call__(self, output, expected=None, **kwargs):
          return Factuality(model=self.model)(output, expected, **kwargs)
  ```

- **`judged` on an adapter used alone is in no digest.** It says whether the
  scorer asks a model, and changing it moves neither the check's `identity` nor
  `config_hash`. It changes a verdict in one place: a reviewed answer that names
  no check asks the judged ones, so moving `judged` from one adapter to another
  of the same name changes which of them the person's answer is held against
  (#1190). **Name the check** in `ReviewedAnswer(check=...)`. Inside a
  `Repeated` the field is read, and a change is refused.

### Negations live in the assertion, not in the threshold

`NotContains` exists as a type rather than as a `Contains` with an inverted
threshold because a threshold reads as "how well": a suite writing "it must not
apologise" as `Contains("sorry", threshold=0.0)` would be green on every output,
apologies included.

### `IsJson` and `JsonSchema` are not the same question

`IsJson` accepts **text only**: a `structured` output is already decoded by
whoever produced it, so the check would always pass — vacuously green. And text
that cannot be decoded is **`fail`** here, not `error`: being decodable *is* the
question. In `JsonSchema` the same input is `error`, because there the question
was about the shape and could not be answered. An `error` is neither green nor a
regression: the distinction decides what CI does.

### `Levenshtein` is graded, and that is the reason to have it

`Equals` answers "identical or not", so a model sliding from an exact match to a
near-exact one is indistinguishable from one sliding to nonsense: `0.0` for
both. Here the first scores `0.97` and the second `0.2`, and `compare()` sees
the difference. Normalized similarity `1 - distance / max(len)`, an in-house
algorithm with no dependencies — `digline.core` is the library Plumbline imports
and it stays bare. It reads `Case.expected` instead of carrying the expected
string itself: the expected value is the case's data, not a parameter of the
assertion.

`Score.metadata` carries `distance` and `length`; the `reason` **quotes neither
string**, for the same reason the judge's `reason` does not cross the perimeter.

### The budgets are not binary

`CostBudget` and `LatencyBudget` give a graded score
(`cap / (cap + measure)`, `0.5` exactly at budget) rather than pass/fail. That is
needed so `compare()` can see the **drift**: a cost rising from 0.01 to 0.09
under a cap of 0.10 is invisible to a threshold and visible here. The raw values
— `cost_usd`, `max_usd`, `ratio` — live in `Score.metadata` and cross the
boundary, because they are measurements.

## When the answer changes on its own

Two different noises, and they go in two different places.

**The system oscillates** — same input, different answers. That is
`Suite.samples`: the driver calls the target N times per case and folds the
verdicts. It needs the driver because it needs to call the target more than
once.

**The judge oscillates** — same output, different votes. That is `Repeated`,
which wraps an assertion and asks it N times:

```python
Repeated(
    inner=LlmRubric(rubric="…", judge=judge, threshold=0.7, tolerance=0.05),
    samples=3,
    min_agreement="2/3",
)
```

`min_agreement` is a count of samples, so **write it as one**. `0.67` in that
slot is refused at construction — three samples produce `1/3`, `2/3` and `3/3`
and nothing else — and it is refused for a good reason: see
["k out of n"](#k-out-of-n-when-a-number-is-a-count) below.

It takes `threshold`, `tolerance` and `accepts` from `inner` and they cannot be
passed: two copies of a threshold drift apart. Wrapping an assertion **changes
its identity**, so the first comparison afterwards shows a `new` and a
`missing` — deliberate, because it is the right way for "this check is now judged
three times" to reach whoever reviews the PR.

### What the numbers mean

With a single sample the fold is the **identity function**: a suite that does not
sample produces the same bytes as before.

With several samples the score is the **mean** of the per-sample scores — so
raising `samples` never trips `CostBudget` by itself: what the user pays per
answer has not changed. The total spent goes into
`Score.metadata["total_cost_usd"]`.

`agreement` is **the fraction of samples that gave the same verdict as the
majority**. Not the variance, not the spread: it answers the question one
actually asks — *if I run it again, does it still say the same thing?* A rubric
oscillating between 0.80 and 0.88 is noisy and harmless; one oscillating between
0.69 and 0.71 around a threshold of 0.70 is not, and only agreement tells them
apart. The `spread` (max − min) is reported alongside for anyone who wants the
other view.

Only a *judged* verdict — `pass` or `fail` — can be the majority. An errored
sample counts against agreement and never for it: four samples that could not
judge do not "agree", and the fifth does not get to decide the check alone
([ADR 0006 §12](adr/0006-repeated-samples-and-the-noise-floor.md)). With no
errored sample this is the same number it always was.

Below `min_agreement` the outcome is **`error`, not `fail`**: a judgement that
does not repeat is not a failure, it is a judgement that could not be given —
and it means a suite that is too noisy cannot be promoted to reference.

**The reason of a check that failed in every sample keeps each sample's
words where they differ.** Before 1.6.0, only
*mean of 3 samples (0.000000, 0.000000, 0.000000)* was left. Now, as where
the samples disagreed, the reason closes with what each sample said:
*mean of 3 samples (…); 2 samples: too long; 1 sample: no refund window*.
Samples that failed for one reason keep that reason alone, as before. It is
the `reason`, so it stays where it is born, and no key is added.

In `Score.metadata`: `samples`, `agreement`, `spread`, `errored_samples`,
`scores` (the raw scores), and `judgements` and `in_favour`, the single
judgements the folded score rests on and how many of them passed, summed
through every fold: a `Repeated` of 3 under `Suite(samples=2)` is 6, where
`scores` holds the two inner means. All numbers, so they cross the boundary:
the software house sees how unstable a check is without seeing what it was
judging.

### The interval, and the noise floor

On the `Score` itself, not in `metadata`: `samples` (the raw per-sample scores,
in order), `sample_min` and `sample_max`. **Absent when there is one sample** —
a suite left at `samples=1` writes the file it always wrote. They are fields
rather than three more keys in the bag because `compare()` reads them to decide
an outcome, and a rule that reads a stringly-keyed bag is a rule one typo
disables silently.

They travel, for the same reason `spread` does: they measure the system's own
variability, not what it judged.

`compare()` reads them as a **noise floor**, and only where a check asks for one:
an assertion that declares `floor_standard_errors` gets a floor, and one that
declares none is decided by its tolerance alone. After the declared tolerance, a
movement that lands inside the floor is `unchanged`, and the delta says so:

```python
delta.within_noise  # True when the floor is what called it unchanged
delta.noise_min, delta.noise_max, delta.noise_samples
```

`Outcome` gains no member — a movement within noise **is** `unchanged`, and the
fact rides beside it, in `--json` as in the report.

**It never rescues a flip.** `pass` → `fail` is rule 3 of `compare()` and sits
above the numeric branch, so a drop through the threshold is reported whatever
the samples did, and whatever width the check declares. The floor can never wave
a failure through.

The floor is that many standard errors **of the movement**,
`width · √2 · sd / √K` either side of the baseline's score, where `sd` is the
standard deviation of the judged samples and `K` their number. The `√2` is there
because what `compare()` judges is the difference between two means, and the
dispersion of a difference of two means is `√2` times one mean's.

`sd` and `K` come from the **baseline's** samples, never this run's: the
baseline is the promoted, reviewed measurement, and a noisy new run is not
allowed to widen its own excuse.

There is no floor, and the tolerance alone decides, in five cases:

- the check declares no width;
- the verdict was not sampled;
- fewer than two of the baseline's samples were judged, so a standard deviation
  is not defined;
- the samples agree: five votes out of five leave a standard deviation of zero,
  and no multiple of zero is an interval;
- the check is binary: its samples are 0 or 1, and that is the tolerance's
  business by rule, not because their dispersion vanishes.

Where a width is declared and one of the last three leaves no floor, the reason
of a movement that gets reported says which one, so a declared floor that did
not apply is never silent.

An **aggregate** keeps the range of its samples as its floor: ADR 0050 leaves it
outside.

An **aggregate** has no samples of its own, so it gets an interval a different
way: the driver evaluates it once more per sample index — the sample-0 verdict
of every case, then the sample-1 verdict, and so on — and records those N values.
It costs no call to anything. The recorded score does not change: it is still
computed from the folded per-case verdicts, and the per-sample values answer a
different question whose only job is to size the noise.

## Aggregates: the verdict on the run

With ground truth, the question that decides a release is not "did case 14 pass" but
"is precision still above 0.60". It is a `Verdict` like any other — mandatory
threshold, so a **gate by construction** — and `compare()` says whether it regressed.

```python
Suite(
    ...,
    assertions=[Contains(needle="MATCH", name="agrees_with_mark")],
    run_assertions=[
        Precision(over="agrees_with_mark", threshold=0.60, tolerance="1/21"),
        Accuracy(over="agrees_with_mark", threshold=0.65, tolerance="1/21"),
    ],
    cases=[Case(id="art-01", label="positive"), ...],
)
```

`over` names **one** per-case assertion, the one answering "does it agree with the
mark?". From there the matrix: positive+pass = TP, positive+fail = FN,
negative+pass = TN, negative+fail = FP.

| Aggregate | Formula |
|---|---|
| `Precision` | `TP / (TP + FP)` |
| `Recall` | `TP / (TP + FN)` |
| `Accuracy` | `(TP + TN) / counted` |
| `F1` | `2TP / (2TP + FP + FN)` |
| `PassRate` | `passed / counted`, no label; see [A pass rate](#a-pass-rate-passrate-and-no-label) |

Separate dataclasses and not a `Metric(kind=…)`: `Precision(over=…)` reads as English, and
moving from precision to recall is **a different question**, hence a different identity
and a different baseline.

`F1` sits beside the others because precision and recall trade against each other: a
stricter prompt that keeps fewer items and gets more of them right **raises precision and
lowers recall**, and each of the two numbers alone tells half the story. `F1` is the one
that falls when the trade was a bad one. Written as `2TP / (…)` and not as `2PR / (P + R)`:
same number, but one denominator to check instead of three, and no decision to make about
what `F1` means when precision has already gone to `error`.

`Suite` refuses an `over` that no assertion carries **and** one that two assertions share:
they are the same mistake seen from two sides. And if an aggregate counts a matrix, every
case must have a `label`; `PassRate` counts none, and needs none.

### A pass rate: `PassRate`, and no label

**For a pass rate you need no labels.** `PassRate(over=…, threshold=…, tolerance=…)` is
the share of counted cases in which the check `over` names passed, and it reads that
check's verdict and nothing else:

```python
Suite(
    ...,
    assertions=[Contains(needle="done", name="finished")],
    run_assertions=[PassRate(over="finished", threshold="9/10", tolerance=0.0)],
    cases=[Case(id="t-01"), ...],
)
```

- **A case the check could not judge (`error`) is counted, as not passed.** `Accuracy`
  leaves it out of the matrix; a pass rate keeps it in, because a check that errored did
  not pass, and a rate that rose because a case stopped being judged would be a figure
  improved by doing less. The reason says how many.
- **Left out, as for `Accuracy`**, and named beside the figure: a suspended case, a
  canary, a calibration case and a reviewed answer. And a case the check
  [does not apply](#a-check-that-does-not-apply) to, which neither passed nor failed.
- **The count is `considered`**, with `passed`, `not_passed` and `errored_counted`
  beside it and no matrix cells. A reference counted over another number of cases is
  not compared with it, in either direction: *measured over 12 cases here and 10 in the
  reference* is not a movement
  ([ADR 0012](adr/0012-the-reading.md) §3). *From 1.7.0* the two are compared on the
  cases both runs judged, where both documents record them
  ([ADR 0078](adr/0078-the-aggregate-over-the-cases-both-runs-judged.md)).
- **The threshold is mandatory**, and an empty denominator, every case left out, is
  `error` and never `1.0`. `by_group`, the tolerance and a fraction like `"9/10"` work
  as they do on the other aggregates. In `suite.toml` its token is `pass_rate`.

Ten cases, eight passing, one failing and one an error, and an eleventh suspended:

```text
pass_rate 0.800000 = 8/10 (10 counted, 1 suspended, 1 could not be judged and counts as not passed)
```

**For a rate over every check of a case**, name as `over` a
[check of your own](#custom-assertions) that combines them, since digline ships none, or
declare one `PassRate` per check. `over` names one check, here as on every aggregate.

Until `PassRate`, a pass rate was asked for by labelling every case `positive` and
declaring `Accuracy` over the check. That still computes, over the cases it could judge;
it is no longer the way, because the label said nothing about the case.

### Per class: `by_group`

An aggregate over the whole run is an average, and an average carries a class that is
broken. `by_group=True` keeps the whole-run figure and adds one aggregate per group
present in the cases:

```python
run_assertions = (
    [
        Precision(
            over="agrees_with_mark", threshold=0.60, tolerance="3/20", by_group=True
        ),
    ],
)
cases = ([Case(id="art-01", label="positive", group="refunds"), ...],)
```

With three groups that is four verdicts, named `precision`, `precision[group=…]` — and
those names are a **public format**: they land in `Run.aggregate[].assertion` in every run
file and baseline, in `compare --json`, and in both documents.

| | |
|---|---|
| **All of them or none** | There is no `Precision(group="x")`, in Python or in TOML. The class that degrades is the one you were not watching, so watching a class you named is watching your own assumptions. |
| **The expansion adds** | The whole-run figure keeps its identity, its threshold and its baseline. `config_hash` still moves, because the new gates join it — so a baseline promoted before the flag is comparable but not promotable. |
| **Groups come from the cases** | Never from a declaration. A group exists because a case carries its name, and its aggregates are `new` or `missing` when that changes, like any other check. `diff()` refuses such a pair outright: a changed group set is a changed configuration. |
| **Same machinery, smaller set** | Thresholds, tolerance and the ADR 0006 §7 noise floor are inherited and computed over the group's cases. No new semantics anywhere. |

Two things to expect on a small class. The **declared tolerance goes quiet**: a tolerance
measured over twenty cases means nothing over three, where one case is a third of the
group — the measured floor is what still sizes itself to the denominator. And an aggregate
can **error**, where a class carries one label only and the denominator is empty. That is
not a malfunction: the suite asserted something the class cannot answer, and `error` is the
accurate report of it. It changes no exit code, exactly as it did before.

**A failing class beside a green pipeline is a legitimate reading.** `compare` gates on
*movement*: a class under its threshold in this run that was under it in the baseline is
`unchanged`, so nothing got worse and the exit code is 0. The threshold says the system
does not meet the bar; the comparison says it has not moved. The report prints that
sentence under the figures rather than leaving a reader to conclude it is a defect. The
`classifier` example ships exactly this, on purpose — see its README.

**Two bars on one figure are two aggregates with two names.** A strict bar and a loose
one over the same check fit in one suite when each has its own `name`:

```python
run_assertions = [
    Accuracy(over="agrees_with_mark", threshold=0.5, tolerance=0.0, name="loose"),
    Accuracy(over="agrees_with_mark", threshold=0.9, tolerance=0.0, name="strict"),
]
```

`name` is part of an aggregate's identity and the threshold is not, so these are two
verdicts with two identities and two baselines, and with `by_group=True` on both each
expands under its own name, `loose[group=…]` and `strict[group=…]`. Left on the default
name, the two arrive as two `accuracy` verdicts of one identity, which `compare()` can
pair only by their order. Both bars are gates, like every aggregate, and nothing on an
aggregate makes one of them a reading only: a bar you want to watch without gating on goes
in **a suite of its own**, as the cases of an experiment do
([`declarative.md`](declarative.md#by_group-splits-an-aggregate-by-class)).

Empty denominator → **`error`**, not `1.0`: if the system kept nothing, precision is
undefined, and `1.0` would be the most dangerous possible answer.

**The two exclusions never get separated from the number.** `suspended_excluded` is the
only value in the product that improves by *removing* work — suspending a failing case
raises the ratio without anyone lying — so it travels next to the figure in the `reason`,
in the metadata and in the report's table.

### Where to put the threshold

**An aggregate is a contract about present behaviour, not a target.** The threshold is set
where the system *is*, by measuring it, and the comparison protects against getting worse.
A threshold set where you wish you were makes the gate red by construction, hence useless
for CI and soon ignored.

With the numbers from the brief: measured precision ≈ 0.62, hence a **threshold of 0.60**,
not 0.70. You reach 0.70 by improving the prompt and *then* raising the threshold — which
is a change to the configuration, visible in `config_hash` and in a PR.

## "k out of n": when a number is a count

`min_agreement` is a fraction of the samples and nothing else: with three samples there
exist `1/3`, `2/3` and `3/3`, and that is all. Written in decimal it stops being obvious,
and that cost two mistakes in one hour of real suite work:

- `min_agreement=0.67` for "two out of three". `2/3` is `0.666…`, so `0.67` sits
  **above** it: every case with two votes out of three went to error, silently and for the
  opposite reason.
- `tolerance=0.4` for "two out of five". This one worked — but only because `2/5` is exact
  in decimal. It was right by luck.

So the fraction can be written as one — `"2/3"` or `Fraction(2, 3)` — and a float that
lands on no reachable `k/n` **is refused at construction**, with the list of the ones that
exist. A float that *does* land on one is accepted and reaches the same verdict as the
fraction: the gate compares at `FLOAT_PRECISION` like every other limit, so `0.666667` and
`"2/3"` agree (they did not before ADR 0009 §7 — the guard rounded and the gate did not,
so `0.666667` was accepted and then rejected two-of-three as `error`). **Write the
fraction anyway.** It says what it means, and it is the form that cannot be spelled
wrong. The refusal looks at the value, not the notation: `"2/4"` is as impossible with
three samples as `0.67` is.

For an aggregate's tolerance the form counts as an expression, not as a check — the
denominator is the number of counted cases, which the suite knows and the assertion does
not: `tolerance="1/21"` says "one case" where `0.047619` says nothing. It says one
case only while the aggregate counts 21. Where a run counts another number, `compare`
says so on standard error, *accuracy: tolerance 2/21 over 27 counted cases. Written
as a fraction of 21 cases, it allows 2.57 of these 27, not 2.*, and moves nothing:
rewrite the fraction for the count, or leave it if the share is what you meant.

## The tolerance is measured, not chosen

For a deterministic assertion the tolerance is `0.0` and there is nothing to
decide. For one that is not — `LlmRubric`, the budgets — **an invented number
produces either false alarms on every run or a threshold that never trips**. The
procedure:

1. Freeze the system: no changes to the prompt, the model, the cases.
2. Run the suite 5–10 times and promote the first run to reference.
3. Compare the others with `--json full` and take the largest `delta` in
   absolute value for each assertion.
4. The tolerance is that maximum plus a margin — doubling it is reasonable.
5. Put it back in the suite; from then on, whatever exceeds that threshold is a
   fact, not noise.

If at step 3 the maximum is as large as the differences you want to catch, the
tolerance is not the remedy: that check is too noisy to be a gate, and it has to
be made stable — `Repeated` with `min_agreement`, a tighter rubric, a judge at a
lower temperature.

The tolerance is the **declared** control and stays a judgement someone makes.
Beside it, a sampled check that declares `floor_standard_errors` gets a **noise
floor**, computed from the baseline's samples, see
[the noise floor](#the-interval-and-the-noise-floor). They are checked in that
order, both produce `unchanged`, and the reason says which one spoke.

### A tolerance that switches the check off

`compare` reads a flip between pass and fail before it reads the tolerance, so a
tolerance only ever judges a score that stayed on one side of its threshold. On
the passing side a score moves by at most `1 - threshold`. On the failing side it
moves by at most just under `threshold`. **A tolerance at least as wide as the
wider of the two holds every movement there is**, and the check speaks only when
it flips. That happens far lower than 1.0: at `threshold=0.5` a tolerance of
`0.5` is already there, and at `threshold=0.8` one of `0.799999`.

digline does not refuse it, because a tolerance is the suite's choice. It says
so, on stderr, where the suite is loaded: `digline run` prints one line per
such check, before the first call, and the exit code does not move.

```text
digline: tolerance 0.5 on 'loose' (threshold 0.5) covers every movement its score can make without crossing the threshold: compare will report this check only when it flips between pass and fail
```

`digline.core.tolerance_is_blind(threshold, tolerance)` is the rule, and
`digline.run.blind_tolerances(suite)` returns the checks it names, per case and
over the run. Every front end that runs a suite says the line: `digline run`
and `digline rejudge` on stderr and in `--json`'s `notes`, the MCP `run` tool in
its `notes`, and `pytest --digline-run` on stderr beside the planned-call count.
`digline.run.suite_notes(suite)` composes them, with the `KIND` note below, so
each front end says the same lines in the same order (#396).

**Silence is not a clean bill.** Four ways to a blind check cannot be seen from a
threshold and a tolerance, and the line says nothing about them:

- **A tolerance wide for how the scores actually move.** `0.9` on a check whose
  scores move by `0.2` is as blind. Only the measurements show it: the procedure
  above.
- **Scores on a grid.** The rule assumes any score in `[0, 1]` can occur. A
  binary check folded over five samples scores `0, 0.2, … 1`, and at
  `threshold=0.5` a tolerance of `0.4` already holds every move on either side.
  `examples/classifier` declares exactly that, on purpose.
- **The noise floor.** A second way to `unchanged`, where a check declares a
  width: that many standard errors of the movement, computed from the baseline's
  samples rather than written as a number. A wide width over a baseline that
  wobbled widely blinds the check the same way, and this rule reads only the
  threshold and the tolerance, so it cannot show it.
- **A threshold that moved between the baseline and this run.** The sides are
  drawn at the suite's threshold. A baseline measured under another one has
  sides of its own, and `compare` reports that change as a loosened rule.

A command doing the five steps (`digline calibrate`) is planned and not written
yet: first we need to see how the procedure behaves by hand.

## Custom assertions

Inherit from `AssertionBase` and be a dataclass — `identity` is derived from the
declared fields, so without a dataclass there is nothing to fingerprint (and the
message tells you so).

**What digline reads before anything is paid for:** `name`, `identity`,
`threshold` and `tolerance`, and the check must be callable. A `Suite` that
holds a check without one of them is refused at construction with
`AssertionShapeError`. The error names the missing members and the file and
line where the class is written. A run assertion is read for `over` and
`requires_label` as well. `AssertionBase` and `RunAssertionBase` provide
`identity`. A class that inherits neither has to define every member itself.

```python
from dataclasses import dataclass
from digline.core import (
    TEXT_ONLY,
    AssertionBase,
    EvaluatorInputs,
    OutputKind,
    Verdict,
)


@dataclass(frozen=True, slots=True)
class MaxWords(AssertionBase):
    limit: int
    name: str = "max_words"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        assert isinstance(inputs.output, str)
        words = len(inputs.output.split())
        return self._binary(words <= self.limit, f"{words} words (limit {self.limit})")
```

`AssertionBase` gives four exits: `_error(reason)`,
`_not_applicable(reason, metadata=...)`, `_binary(ok, reason)` and
`_graded(value, reason, metadata=...)`, plus `_accept(output)` which applies
`accepts`. **Threshold and tolerance are excluded from the identity**: they are
*how* you judge, not *what* you check, so raising a threshold leaves the
verdicts paired and the comparison says so. A `tolerance` of `None` declares
none, which the run document omits; `0.0` declares `0`, which it writes. Only
the [uncertain reading](explain.md#a-verdict-that-is-not-firm) tells the two
apart; a check typed `tolerance: float` is accepted as before.

**A judge is in the identity by its type, not its value.** Two functions are
one judge to it, and so are two `AnthropicJudge`s on different models; a model
moved is the run's configuration, which `compare` reads. **Replacing a judge
written as a function with a judge that is a class changes the identity of
every check that holds it**, so against a baseline taken with the function each
of its verdicts is `missing` and the new run's `new`, until the baseline is
promoted again. Measured on digline 0.34.0: one `LlmRubric` with a plain
function and with `AnthropicJudge(model="claude-haiku-4-5")` gives two
identities, and with two different functions gives one.

**`KIND` is optional on a check of your own.** Every check `digline.core` ships
declares what kind of check it is, as a class variable:

```text
KIND: ClassVar[CheckKind] = "deterministic"
```

| `KIND` | Means |
|---|---|
| `deterministic` | The same response always gets the same verdict: the same answer, or for a check on the steps the same trajectory. |
| `judged` | A model decides, so the verdict is noisy by construction: `LlmRubric`, `Faithfulness`. |
| `budget` | A declared ceiling on cost or latency, scored graded rather than pass/fail — `cap / (cap + measured)`, `0.5` exactly at the cap — so drift under the cap stays visible to `compare()`. Over the cap the verdict fails, whatever the score rounds to: `CostBudget`, `LatencyBudget`. |
| `aggregate` | One verdict about the whole run, from every case's outcome: `Precision`, `Recall`, `Accuracy`, `F1`. |
| `wrapper` | Its nature is the thing it wraps: `Repeated`, and `FromAutoevals`, whose scorer may or may not call a model. |

The list of checks the home of digline.dev shows is built from it, and since
0.14.0 digline reads it in three more places — **optional, but no longer
unread**:

- a [calibration case](#casecalibration-watching-the-judges-scale) may only name
  a check whose `KIND` is `judged`, and `rejudge --judge-samples` asks only
  those checks again;
- a verdict of a `judged` check is written with `"judged": true`, which is what
  `explain`'s shape reading reads;
- **a check whose class declares no `KIND`** — read through `Repeated` — is left
  out of that reading, and every front end that runs the suite names it before
  the first call, in the places the blind tolerance above is said (#396):

  ```text
  digline: max_words declares no KIND, so the shape reading leaves it out; declare KIND = "judged" or "deterministic" on its class to have it read
  ```

  Nothing fails without it; the line is there so the exclusion is never silent.

**`FromAutoevals` is answered on the instance.** It declares `wrapper` and wraps a
scorer, not an assertion, so there is no `KIND` to read through. Its `judged` field
says whether the scorer asks a model: `True` makes it judged, `False` says it does
not, and the default, `None`, leaves the adapter out of the shape reading.
The preflight notice uses the outer check's name. Pass `judged=True` or
`judged=False` when constructing the adapter. A bare `FromAutoevals` keeps its identity
when you set this field. A `Repeated` check includes the inner adapter's fields in
its own identity. If that identity changes, verdicts with the same outer name on
the same case may not be compared because the reference and this run hold a
different check under that name. In that case `compare` can exit 2.
*Until 2026-09-19 the adapter had no such field, and this paragraph said it was
neither judged nor announced; the field has been there since that day.*

The class declaration `KIND` is a `ClassVar`, not a field, so it never enters `identity` or
`config_hash`: declaring it, or changing it, leaves every stored baseline paired
and promotable. `MaxWords` above works without it, and is announced.

**A check that is partly judged and partly deterministic declares `judged`.**
`deterministic` promises that the same response always gets the same verdict, and a
check that asks a model on any path cannot keep that promise, whatever its other half
computes. What the declaration decides, read through `Repeated`:

| | `KIND = "judged"` | any other `KIND` |
|---|---|---|
| the verdict in the run | written with `"judged": true`, read by `explain`'s shape reading | not written as judged |
| a calibration case, a reviewed answer, a capture source, `criteria` | may name it | refuse it by name, when the suite is built |
| a reviewed answer about the whole answer | runs it | does not run it, except the trajectory checks (`ToolsCalled`, `ToolCalledWith` and the five on the steps), which every reviewed answer that carries steps runs |
| `at_least` | may be declared on it | refused |
| `rejudge --judge-samples` | calls it that many times per answer, deterministic half included | calls it once |

Which judge the check holds is recorded either way: the run finds judges in a
check's fields, not by its `KIND`. **`Repeated` around a mixed check** declares
`wrapper` and is read as what it wraps, so it is judged exactly when the check inside
declares `judged`; nothing is declared on the `Repeated`. Where whether a model is
asked depends on how the check is built rather than on its class, it can do what
`FromAutoevals` does: declare `KIND = "wrapper"` and carry a `judged: bool` on the
instance, which the same reading reads, and add `"judged"` to the class's
`IDENTITY_EXCLUDED`, beside the fields `AssertionBase` already leaves out, so that
answering it moves no identity. Where the two halves can be told apart, two
checks, one `judged` and one `deterministic`, say more than one mixed one: each has
its own verdict, and a reviewed answer can name the half it is about.

### A custom aggregate

`RunAssertionBase` is the same thing one level up: the dataclass declares `over`,
`threshold`, `tolerance`, calls `self._normalize()` in `__post_init__` — that is
what accepts `"2/3"` where the field says `Ratio` — and implements
`__call__(outcomes: Sequence[CaseOutcome]) -> Verdict`. The exits are
`_error(reason, matrix)`, `_graded(value, reason, matrix)` and `_ratio(num, den,
label, matrix)`, which is the one needed almost always: it puts the exclusions
next to the number without you having to remember.

**Both `_ratio` and `_graded` refuse an empty denominator, in the same words**:
`error`, *"nothing to measure: … has an empty denominator (0 counted, 2
suspended, 0 could not be judged)"*, and never a grade. `_ratio` reads it off
its own denominator. `_graded` reads it off the matrix: no case counted, with a
label or without one, while the matrix names where the outcomes went, suspended,
errored, a canary or a calibration case. That needs the matrix
`build_matrix(outcomes)` builds. A `Matrix()` that counted nothing names no
outcome, says nothing about a denominator, and is graded as before. Up to and
including 0.34.0 `_graded` refused nothing, so a mean over no score passed at
whatever the aggregate's code said, `1.0` included.

`build_matrix(outcomes)` builds the confusion matrix; a metric that does not
count one — one over raw scores instead of outcomes — still hands it to
`_graded`, overrides `requires_label` with `False`, and `Suite` stops demanding
a `label` on every case.

## The judge

`Judge` is a protocol: `__call__(prompt: str) -> JudgeReply`, with
`JudgeReply(score: float, reason: str)`. The core composes the prompt from the
rubric, the input and the output; you supply the call to the model.

**Called from the library, a judge judges once.** A `Judge`, or an `LlmRubric`
called on its own, makes one call and returns one score: nothing repeats it.
Repetition is declared, never implied. `Repeated` around the check asks the
judge N times and folds the votes, and `Suite.samples` calls the target N
times per case through the driver
([When the answer changes on its own](#when-the-answer-changes-on-its-own)).

`JudgeReply` validates at construction: score in `[0, 1]`, non-empty `reason`.
It is the boundary an LLM enters through, that is, the least reliable input in
the system.

A judge that raises, that returns a score out of range or that gives no reason
produces a verdict in **`error`**, not a failure: not having been able to judge
is a different thing from having judged badly.

A judge that answered and whose **price** raised is not one that blew up.
`JudgeBase` counts the call, its tokens on the judge's line and its cost not
known, and raises `JudgePriceRaised`, from `digline.core`: the check is `error`
with *the judge answered, and pricing its reply raised …*. Before ADR 0004 §8
the line read as complete over such a call.

### A judge that cannot answer

Since 0.16.0 a judge can **decline** rather than invent a score. It raises
`JudgeAbstained(reason)`, imported from `digline.core`, and the check is
`error` carrying the judge's own sentence — *the judge declined to score: …* —
instead of our sentence about a judge that blew up.

The shipped `ScoreJudge` and `ClaimCountJudge` raise it when the model's reply
declares it, and only then:

```json
{"abstain": true, "reason": "the answer is a refusal, so there is nothing to score"}
```

Three rules, and they are the contract rather than an implementation detail:

- **`abstain` absent is not an abstention.** A judge that never declines
  behaves exactly as it did: a missing `score` and a `"score": null` are still
  broken replies.
- **A value that is not `true`/`false` is a broken reply**, not a declining.
- **`reason` is mandatory.** A declining with no reason is refused, because the
  sentence is the whole of what an abstention is worth.

A reply that declines *and* scores has declined: a judge that supplied both has
not scored.

Declining is not a low score. `0` says the output was read and failed the
rubric; declining says it could not be read against the rubric at all. For
`ClaimCountJudge` the distinction is sharper: an output that asserts nothing is
`"total": 0`, which is an answer, while declining says the judge could not tell
what it asserts. (ADR 0004 §7)

### The prompt a judge receives

**One shape, for every assertion that asks a judge anything.** This is interface,
not an implementation detail: anybody writing a judge — and everybody writing a
*fake* judge, which is every test — has to parse it, and reading digline's source
to find out was friction 32.

```text
<instruction, when the assertion has one>

Rubric:
<the rubric>

Context:
<the context lines, one per line>

Input:
<the input>

Output to judge:
<the output>
```

Three rules, and they hold for `LlmRubric`, for `Faithfulness` and for whatever
comes next:

1. The **instruction comes first, never after the output.** A trailing line is
   what made `Faithfulness` unusable with a fake: the fake split on the output
   label and counted the trailing instruction as a claim nothing supported, so
   every score halved with the suite green.
2. The output is **last**, behind `Output to judge:`, which appears **once**.
   `digline.core.JUDGE_OUTPUT_LABEL` is that string — import it rather than
   typing it, and `prompt.split(JUDGE_OUTPUT_LABEL, 1)[1].strip()` is the whole
   of what a fake needs.
3. Sections appear in the order above and are **omitted when empty** — no blank
   `Context:` heading when there is no context.

`ClaimJudge` receives the same shape. Its instruction asks for two counts:

```text
Decide which claims in the output are supported by the context, and report how
many claims the output makes and how many of them the context supports.

A claim is supported only if the context states it or entails it. Knowing it to
be true from elsewhere does not make it supported.
```

## The run that was killed

A run is written once, at the end. That used to mean a suite killed part way
through — a supervisor, a memory-pressure reaper, `Ctrl-C` — lost every call it
had already paid for.

digline now keeps a **journal** beside the run while it goes:

    .digline/<tenant>/runs/<suite>/.pending/<run key>.<leg>.jsonl

One record per **case**, written and `fsync`ed before the next case starts, in
the same directory the runs live in and therefore covered by the same
`.gitignore`; where git does not ignore that directory, `digline run` says so
(below). It holds exactly what the finished run file would hold and nothing
more — a suite that does not record its answers does not journal them either —
and it is **deleted the moment the run file exists**. A completed run looks
exactly as it did before.

To finish one:

```console
$ digline run --suite suite.py --resume
digline: tenant 'northwind' · 112 of 144 cases × 5 samples = 560 calls to the target; 32 cases already judged
2026-09-11T09-14-02-000000-00-00-81c684c28b62
```

With no key it takes the most recent unfinished run; `--resume KEY` names one.
A plain `digline run` never resumes, and says on stderr that a journal is
pending so the calls in it are not abandoned by accident.

**It also says whether that journal's process is still running.** Each leg's
header records the process id and the host that opened it, and the note reads
the newest leg's: the process is *still running* (unless another process has
taken that id since), *has ended*, or *cannot be told from here*, because the
journal was opened on another host or by a digline that did not record it.
Neither field is a fact the run asserts, so no resume is refused over them, and
a running process is not a refusal either: nothing locks a journal, and the
note is there so you do not resume a run another process is still paying for
(ADR 0017 §5).
A program reads the same rows, with the same answer about the process,
through [`unfinished_runs`](#runs-started-and-never-written-unfinished_runs).

What the run was launched with, `--meta` and `--series`, is not asked for again:
the journal keeps it and the resume writes it. A value named again beside
`--resume` is the one the document carries.

**A resumed run says that it was resumed, and differs in nothing else.** Its
`resumed_at` holds when each leg after the first began, and its
[times](#how-long-a-run-took-duration-and-judge_time) are its own. Every other
key is the one the run would have had with nothing killing it. It
carries the `created_at` of the run it finishes, writes the file that run was
going to write, and states nothing that is untrue of either half. That is
guaranteed by the refusals rather than assumed: a resume is refused, before the
first call of the new leg, when any of these has moved since the run started —

| | |
|---|---|
| `config_hash` | thresholds, tolerances, `samples`, `min_agreement`, the aggregates |
| the cases | their ids, data, labels, groups and order, every number to its last digit |
| the artifacts | the files under test, a prompt or an agent's tool definitions, each digested |
| `target_config`, `judge_config` | a different model, temperature or endpoint answered |
| `record_responses` | the document would carry answers for half its cases |
| `git_commit`, the digline version | the code around the suite, and the engine |

Half a run under one prompt and half under another is not a run.

**A resume is refused as well where a case holds an object nothing can write
down**: a function, a class, an instance of a class of your own that is not a
dataclass. Two of one type look the same, so whether the case changed cannot be
known. The refusal names the case, the field and the type, and the way out is to
put there what the checks read of it. These are told apart, each by its type and
its exact value:

- text, numbers, `None`, `Decimal`, `Fraction`, `complex`, bytes;
- `date`, `datetime`, `time`, `timedelta`, and a time zone that has a name;
- a path, a `UUID`, an address, a network or an interface of `ipaddress`, a
  compiled regular expression;
- a member of an `Enum`, by its class, its name and what it stands for;
- a dataclass, and a mapping, a set, a list or a tuple of any of these.

**A path is its text.** What the file holds is not read: a question kept in a
file and named by a path can change unseen. Declare the file in
[`Suite.artifacts`](#suiteartifacts-the-files-that-are-the-thing-under-test), or
read it into the case.

**What no refusal sees**, declared and not closed:

- an **attribute beside the contents**: one set on a dataclass that is not one of
  its fields, or on an instance of your own subclass of `list`, `dict` or another
  container. Only the fields and the contents are compared. Where a check reads
  such an attribute, make it a field;
- a **check's own number** below the sixth decimal. `identity` and `config_hash`
  round, so `limit=0.4999999` and `limit=0.5000001` are one check. A threshold
  is compared at the same six decimals, so there the two give one verdict;
- a [`FromAutoevals`](#fromautoevals-autoevals-scorers-as-assertions) scorer that
  is not a dataclass, and `judged` on an adapter used alone;
- the settings of **several judges that differ among themselves**: `judge_config`
  records that they differ and the value of none, so moving one of them again is
  not seen. Each check's model is.

**An alias that rolled between the halves errors, it is not averaged.** What the
provider said answered is journalled as it is learnt and given back to the target
and the judges on resume, so a model that changed across the seam raises on the
first call of the new leg exactly as it would have on the next call of the old
one: that case errors, the run is still written, and it exits 2 and cannot be
promoted (ADR 0005 §8).

**Errored cases are retried.** An errored verdict exits 2 and cannot be
promoted, so a resume that kept them would finish a run nobody can use — the
usual cause is a provider that stopped answering, not a suite that stopped
meaning anything. `--keep-errors` keeps them as journalled.

For a script that drives digline itself, the four steps are one call:

```python
from digline.host import measure, prepare

prepared = prepare(
    suite,
    target,
    now=utc_now_iso(),
    git_commit=commit,
    artifacts=artifacts,
    resume=None,
)
print(prepared.plan.sentence())  # say what it will cost, first
measured = measure(suite, target, store=store, prepared=prepared)
print(measured.ref.key)
```

`prepare()` decides what the launch is and refuses a resume that would not be
one; `measure()` opens the journal, runs, writes and deletes it. Underneath,
`execute()` gained `done=` — results it must not call for — and `on_case=`, a
callback per finished case. The driver still knows nothing about the store.

### Results kept by a program: `done` and `judged_under`

A program that keeps results somewhere of its own hands them back to `execute()`
through `done`, and the cases in it are not called again. **It has to say what
they were judged under**, with the value digline gave it while that run was
going:

```python
def keep(progress: CaseProgress) -> None:
    rows.write(progress.result, progress.judged_under)  # beside each other


execute(suite, target, created_at=now, on_case=keep)

# later, perhaps in another process
execute(
    suite,
    target,
    created_at=now,
    done=rows.results(),
    spent=rows.spent(),
    judged_under=rows.judged_under(),
)
```

`JudgedUnder` holds what a resume compares, under the same names: `tenant`,
`environment`, `suite`, `config_hash`, `cases_digest`, `artifacts`, `pinned`,
`target_config`, `judge_config`, `record_responses`, `git_commit` and
`digline_version`. It is the same value for every case of a run, and
`dataclasses.asdict` gives what JSON can write.

**Keep it only where the cases may be.** It holds no case's text, but
`cases_digest` is computed from the cases, and whoever has it can check a guess:
where a case is short, the right guess is confirmed. It is not a secret, and it is
not a value to publish either: leave it out of a log, a metric or a message that
goes where the cases may not.

Before the first call, `execute()` raises a `ValueError` when `done` is not empty
and `judged_under` is missing, or differs from what this run is. The sentence
names the fields that moved and says to judge the cases again. It is asked for
every result, an error included: a result is paired with a case by its id and
with a check by its `identity`, and neither moves with a case's data, a
threshold, `samples`, `min_agreement`, a prompt or a model.

**Take it from the run the results come from, never from the suite as it is
now.** A value computed today matches today's suite whatever has changed, and
keeps a verdict nobody measured. digline cannot tell the two apart. Results kept
by a digline that handed out no evidence have none, and results judged by another
version of digline are refused, as `--resume` refuses them: judge them again.

**Two facts are yours to hand over, in both runs**, because `execute()` opens no
file and reads no repository:

- **the files under test.** Pass `artifacts=read_artifacts(...)`, and `pinned=`
  where the suite pins one. Where the suite or its target declares files and
  `artifacts` is not passed, a `done` that is not empty is refused;
- **the commit.** Pass `git_commit=`. **Nothing tells you when it is missing**:
  without it a change of the code around the suite, a check's own code included,
  keeps the old result. If you cannot name a commit, drop the results you kept
  whenever that code changes.

A commit that ends in `-dirty` is one text however much the tree changed, here
and in a resume. What no refusal sees is otherwise the same list as
[above](#the-run-that-was-killed). `prepare()` and `measure()` do all of this for
a program that keeps a journal, and take the same `artifacts` and `pinned`.
([ADR 0017](adr/0017-the-journal-and-the-resumed-run.md) §4.1)

`measure()` also passes `around_target`, entered around each call of the
target and left before the assertions run: the collection of the calls the
target makes through a client `digline.recorder.wrap()` returned, which gives
an agent's response the steps of all its calls (ADR 0060 §3). Its type is
`digline.core.AroundTarget`. A script that calls `execute()` itself passes
`around_target=digline.recorder.collecting` for the same reading; without it,
a target's response is what the target reports. What the response then
carries is in [`digline record`](record.md#steps-live).

`measure()` also takes `accepting_baseline_schema`, and it is `None` by
default, which is the case the example shows. With the default, before anything
is called, a run is refused when the suite's baseline cannot be read: a run made
against it would be paid for and could not be compared. **At a schema this
digline does not read**, it can be accepted. The refusal is `DocumentRefusedError`, which `REFUSALS` catches; its
`declared_schema` is the schema the baseline declares, and its sentence names
it, with `digline migrate` for an older baseline and a newer digline for a
newer one. To run anyway, pass that schema in `accepting_baseline_schema`,
exactly; on the command line that is `--accepting-baseline-schema N`, on `run`
and on `rejudge`. **A damaged file, or another suite's**, is refused and nothing
accepts it: one that is not JSON, one that declares no schema, one that names
another tenant or suite. The sentence names the file and says to put it back as
the repository has it. Taking it away and running with none is a decision, and
belongs to the person who promotes. `digline run --check` says the same, and no
baseline is no refusal.
`refuse_unreadable_baseline(store, suite, accepting_schema=None)` is the same
check on its own, for a script that writes runs without `measure()` (#621).
It returns whether a baseline file stands for the suite, and
`measure()` keeps that answer in `Measured.baseline_found`.

The reasoning in full is
[ADR 0017](adr/0017-the-journal-and-the-resumed-run.md).

## The name table's directory

The name table maps the tokens in a projected reference back to the text they
stand for ([ADR 0036](adr/0036-the-name-table-and-the-process-that-owns-it.md)).
**digline does not write it.** The process that owns the table does, in a
format of its own, and hands digline two callables. The table still lives in
the tenant's directory, like everything else in the perimeter, under one
reserved name:

    .digline/<tenant>/name-table/

A program outside digline reaches it from a store:

```python
from digline.store import FileResultStore

store = FileResultStore(project_root)  # the directory that holds .digline/
where = store.name_table_dir("northwind")  # .digline/northwind/name-table/
where.mkdir(parents=True, exist_ok=True)  # the owning process creates it
```

`name_table_dir` checks the tenant the way every tenant is checked — one safe
path segment, so `..` or `a/b` is refused with `PathRefusedError` — and returns
the path. It creates nothing, does not resolve links, and reads nothing.

**What the reservation holds, and how.**

- **The name is a directory, not a file.** A table kept in SQLite is at times
  several files: `-journal` while a transaction is open, `-wal` and `-shm` in
  WAL mode. Every one of them, and anything another engine keeps, sits inside
  the directory, so one name covers them all.
- **digline writes nothing under it and reads nothing from it.** Nothing is
  refused at run time, because nothing needs to be: every path digline builds
  goes through `baselines/`, `runs/` or `register/`, and none walks the
  tenant's directory. A test keeps that true, with a planted SQLite file and
  its companions left byte for byte unchanged through a run and a promotion.
- **It is kept out of git.** The table is the re-identification key and is
  never committed. The `.gitignore` digline generates in `.digline/` ignores
  `*/name-table/`. **A `.gitignore` generated before this rule existed does not
  have that line, and digline never rewrites one that is already there**:
  add `*/name-table/` to it by hand before the table is written.

**Where git would commit either directory, the front end that wrote the run
says so.** `.digline/.gitignore` is written only where none exists, so one you
already had may lack `*/runs/` — and a run file is written unredacted, and a
journal names the host it ran on — or `*/name-table/`. After every run it
writes, `digline run` asks `git check-ignore` about the tenant's `runs/` and
`name-table/` and prints a line on stderr for each git would not ignore, and so
does `digline rejudge`, which writes a run of its own;
`pytest --digline-run` prints the same lines, and the MCP server writes them to
its log. Git decides, so a rule kept at the repository's root or written
another way counts. Where git cannot answer — no repository, no git — nothing
is said. It is never a refusal, and the exit code does not change.

**Where the store sits in a linked git worktree, `digline run` and `digline
record on` say so**, one line on stderr: *this .digline/ is in a git
worktree: what is written here goes with the worktree*. A linked worktree is
one whose `git rev-parse --git-dir` is not its `--git-common-dir`. The check
only reads, and git is not called where it is not installed; outside a
repository nothing is said. It is never a refusal, and the exit code does not
change.

What is inside the directory, its format, its lock and its retention are the
owning process's. `tenant_dir` is not documented and stays internal: the
reserved directory is the only part of a tenant's layout a program outside
digline is given.

## Reading and promoting from a program

A program that drives digline reads a run, reads a baseline and promotes, and
catches what digline refuses. These are the names it does that with. Each one
is published by name: listing a class above does not make its methods public.

```python
from digline.host import REFUSALS, load_suite, promote, resolve_key, utc_now_iso
from digline.store import FileResultStore, RunRef

suite, loaded = load_suite("suite.py")
store = FileResultStore(project_root)
try:
    key = resolve_key(store, suite, "latest").key
    run = store.read_run(RunRef(tenant=suite.tenant, suite=suite.name, key=key))
    baseline = store.read_baseline(suite.tenant, suite.name)  # None: first round
    reference = promote(
        store,
        loaded,
        key,
        target=None,  # the suite's own target; a spec names another
        replacing="none",  # or the baseline key compare printed
        promoted_at=utc_now_iso(),
    )
except REFUSALS as refused:
    print(refused)  # a sentence written for a reader
```

`promote` also takes `accepting_pins`, the paths whose movement this promotion
accepts, and it is empty by default, which is the case the example shows. With
the default, a promotion is refused when a pin cause holds against the
reference it replaces: a pinned file that drifted, or a pin the reference held
that lost its path beside a pinned file with no reference. The refusal is
`UnacceptedPinsError`, which `REFUSALS` catches, and its sentence names the
paths. To promote anyway, name them in `accepting_pins`, exactly the paths the
causes implicate, no more and no fewer; on the command line that is
`--accepting-pin`, once per path
([ADR 0053](adr/0053-promote-refuses-a-pin-nobody-named.md)).

`promote` also takes `excluding`, the cases this promotion leaves out of the
reference, and `excluded_by`, the person who says so, mandatory beside any case
and never read from git or the environment. Both are empty by default. A run
whose case ids are not the ones the suite declares now is refused as
`CasesChangedError`, and a case the suite no longer declares can be named in
`excluding`: the reference is written without it and records it, with the
person and `promoted_at`, in `Run.excluded_at_promotion`, a tuple of
`Exclusion`; the run is not touched. So can a case
the suite still declares, where it measures the system: it stays declared and measured, and leaves this
reference only
([ADR 0072](adr/0072-promoting-a-case-that-does-not-pass.md) §3). A case the
run does not carry, a reviewed answer, a canary or a calibration case the suite
still declares, any case of a run with run-level checks, and a case with
nobody's name beside it are refused as `ExclusionRefusedError`. Both refusals
are in `REFUSALS`. On the command line that is `--exclude CASE --by NAME`
([ADR 0065](adr/0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md)).

`promote` also takes `accepting_contradictions`,
the reviewed answers whose contradiction of the person this promotion
accepts, with `excluded_by` as the person who accepts, mandatory here too.
Empty by default. A case is accepted only where its verdict is unstable, read
by `reviewed_stability(run, others)` across the suite's other stored runs:
its samples split or one errored, its judgements under `--judge-samples` fall
on the two sides of the threshold, or the runs disagree. A stable
contradiction, a case the run does not carry, one no judge contradicted the
person on, and an acceptance with nobody's name on it are refused as
`AcceptanceRefusedError`, condition 14, before any other. The reference
records each in `Run.accepted_contradictions`, a tuple of
`AcceptedContradiction`: `case_id`, `check`, `direction`, `against` of
`judgements`, `by` and `at`. It holds for this run alone. On the command line
that is `--accept-contradiction CASE --by NAME`
([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §6).

### Reading: `read_run` and `read_baseline`

- **`FileResultStore.read_run(ref)`** returns the `Run` stored under a
  `RunRef`. It refuses `RunNotFoundError` when there is no such run,
  `PathRefusedError` for a name that is not one safe path segment or a file
  that leads out of the store, `TenantMismatchError` or `SuiteMismatchError`
  when the document names another tenant or suite than the address it was
  read through, and `DocumentRefusedError` for a document this version cannot
  read. That refusal begins *"the run at <path> could not be read:"*, ends a
  schema refusal with the advice in its direction, `digline migrate` for an
  older document and a newer digline for a newer one, and says which document
  it was in `role`, `"run"` or `"baseline"`, beside `declared_schema`, which
  holds the schema when that is why and `None` otherwise (#672).
- **`FileResultStore.read_baseline(tenant, suite)`** returns the baseline, or
  `None` when the suite has none yet in that perimeter. The first round is not
  an error. It refuses the way `read_run` does, and one way more:
  **`NotAReferenceError`** for a projected document that is not a reference:
  one with answers, or one with no `promoted_at` that names its writer. That
  is a served projection standing where a reference belongs
  ([ADR 0038](adr/0038-the-projection-of-a-run-nobody-promoted.md) §1). A
  projected document that names no writer and has no `promoted_at` is a
  reference from before promotions were stamped, and is read
  ([ADR 0084](adr/0084-not-recorded-and-declared-empty.md) §1).

### Bringing a store to the current schema, from a program that imports no suite

A digline reads the schema it writes and refuses an older one with
`DocumentRefusedError`, naming `digline migrate`; the digline before it refuses
the newer one. So every reader of a store moves at once, CI included: 1.11
refuses a document of schema 26, and 1.10 one of schema 27.

**`migrate_suite(store, tenant, suite, *, dry_run=False)`** moves what the store
holds for one suite, its runs and its reference. It is what `digline migrate`
calls.

```python
from pathlib import Path

from digline.store import FileResultStore, migrate_suite

store = FileResultStore(Path("."))
planned = migrate_suite(store, "acme", "support", dry_run=True)
if planned.absent:
    print("nothing is stored under those two names")
elif planned.ok:
    migrate_suite(store, "acme", "support")
```

**It does not import the suite's file, and does not need one.** `digline migrate`
loads the file it is given only to read the two names from it. A program that
hosts digline and never imports a suite needs three things: the root that holds
`.digline/`, the tenant, and the name the suite is stored under. The names are on
disk: `.digline/<tenant>/runs/<suite>/` and
`.digline/<tenant>/baselines/<suite>.json`. A fresh clone holds the second alone,
because the runs are not in git. There is one call for each suite: nothing moves a
whole store.

It returns a **`MigrationReport`**:

- `migrated`: for each document moved, its path and the schema it came from.
- `already_current`: how many needed nothing.
- `refused`: for each document that could not be moved, its path and the reason.
  It is left as it was, and the others are moved anyway.
- `absent`: true when no document is stored for this tenant and this suite.
- `ok`: true when `refused` is empty and `absent` is false.

With `dry_run=True` the report is the same and nothing is written.

**A name nothing is stored under is not a migration that went well.** `absent`
is true and `ok` is false, for a mistyped name as for a suite never run in this
store. Where every document was already current, `ok` is true and
`already_current` counts them. `digline migrate` prints *no document is stored for
suite 'support' in tenant 'acme': nothing was migrated* and exits `0`, because a
suite never run has nothing to bring up to date.

A name that is not one safe path segment, and a link that leads out of the store, raise
`PathRefusedError`, which is in `REFUSALS`, before any document is read. A file
the system does not let digline read or write raises the `OSError`: what was moved
before it stays moved, and calling again carries on from there.

**Then commit the references.** The reference, `.digline/<tenant>/baselines/`,
is versioned and has moved, so the migration is a change to commit. The runs
are ignored by git and are rewritten in place.

**The way back is a copy, and only a copy.** Nothing migrates a document down,
and the older digline refuses what was moved. The reference comes back from the
commit before the migration. The runs come back only from a copy of `runs/`
taken before it, because git holds none. A journal is not migrated: finish or
abandon an interrupted run with the digline that started it, before moving.

### Deleting: `delete_run`

**`FileResultStore.delete_run(ref)`** removes the run `ref` names, its journal
legs, and every replay chained from it, in any suite of `ref.tenant`. It is the
sixth method of the `ResultStore` protocol, and the one whose reach is a whole
tenant rather than one suite: a replay can be filed under any suite of the
tenant, so a backend has to list them all. The command over it is
[`digline delete`](delete.md). ([ADR 0044](adr/0044-the-run-delete.md))

**The contract.** After it returns, neither `ref` nor any replay chained from
it through documents the delete could read is returned by `read_run`,
`scan_runs`, `list_runs` or `pending`, in any suite of the tenant.

It returns a **`Removal`**:

- `run`: a **`RemovedRun`** for the run asked for.
- `replays`: one `RemovedRun` per replay, in the order removed, leaves first.
- `unread`: how many documents of the tenant could not be read. **A count of
  unknowns, not of missed replays**: it says nothing about whether any of them
  was a replay.
- `nothing`: true when there was no document, no legs and no replay. **Not an
  error**: a repeated delete returns it, and so does a mistyped key, because
  nothing remembers a removal.

A `RemovedRun` carries:

- `ref`: the run's own `RunRef`. Its key is `key_of(created_at, config_hash)`
  read from the document, never a file's name, and its tenant and suite are the
  ones the document declares.
- `created_at`: read before removing, from the document or a leg's header.
  `None` only for a run with no document and no readable leg.
- `legs`: how many journal legs were removed. `document`: whether a document
  was.
- `filed_as`: a **`Filing`** — `tenant`, `suite` and the file's `name` — set
  whenever the file's name, the address the document declares and its key do
  not all agree. `None` where all three agree. A `Filing` is not a `RunRef`: a
  reference that carried a file's name would not refer.

**Everything it refuses, it refuses before removing anything**, in this order:

1. `PathRefusedError` for a tenant, suite or key that is not one safe segment.
2. The baseline: the error reading it raised, when it cannot be read, and
   **`PromotedRunError`** when its key is `ref.key`, whether or not the run is
   still there. Promote another run first. This holds for a run that is only a
   journal, one that an older digline left unfinished among them: after an
   upgrade, migrate the reference, then delete.
3. The document under the key: `TenantMismatchError` and `SuiteMismatchError`
   as `read_run` raises them, `DocumentRefusedError` for one that is not a JSON
   object, **`KeylessRunError`** for one without `created_at` or `config_hash`,
   and `MisfiledRunError` for one whose key is not its name. A document at an
   older schema is removed, not refused.
4. The tenant: `DirectoryUnreadableError` for a directory that cannot be
   listed, `PathRefusedError` for a path to remove that leads out of the store,
   and `KeylessRunError` for a replay on the chain with no key of its own.

`PromotedRunError` and `KeylessRunError` are in `digline.host.REFUSALS`.

**Its limits, beside it.** There is no lock, so a delete racing a write loses:
a live run writes its document after, `promote` can write a baseline from a run
this removed, and `rejudge` can file a replay after the delete looked. Two
suites that share a key reach each other's replays. Nothing committed is
touched, nothing outside the store is reached, and it is not an erasure. Each
is said at length on [the command's page](delete.md#the-limits).

**A backend of your own** has to raise `PromotedRunError` itself, from a
baseline it reads in its own plan: `digline.store.refusal_for_a_promoted_run`
writes the sentence. `tests/test_promotion_conditions.py` holds the classes in
this repository to it, and yours, if it lives elsewhere, only by the protocol's
docstring.

### Listing: `suite_runs`

**`suite_runs(store, tenant, suite, *, mint)`** returns a suite's runs and
the key of its baseline: the list the first screen of `digline view` shows, for
a program that shows it somewhere else (#276). It returns a **`SuiteRuns`**:

- `runs`: `(key, run)` pairs in key order, which is chronological. A key is
  what `RunRef(tenant=..., suite=..., key=key)` takes, so `read_run` needs
  nothing more.
- `baseline_key`: the key the baseline is known by, the one a row is marked
  with. `None` when there is no baseline, **or** when one is there and could
  not be read. `baseline_refused` tells the two apart. It is empty for the
  first and holds what refused the read for the second.
- `skipped`: how many files the scan left out for their schema, by version.
- `unreadable_count`: how many files this version cannot place at all. A
  **count**: `Listing.unreadable` is the file names, and the two are named
  apart so that one is not read for the other.
- `advice()`: what to do about `skipped`, in the direction the versions say.
- `listing`: the store's scan as it returned it, **in clear only, and
  deprecated**. It is `None` on a projected list, because its `runs` and its
  `unreadable` are file names, which a projected list keeps off the page.
  Read `skipped`, `unreadable_count` and `advice()` instead, in either
  regime. It stays in clear for now because a published `digline-mcp`
  passes it to `runs_json`, and it is removed in a release of its own (#362).
- `refused`: `(key, what refused it)` for each run the scan found and the read
  did not show. **One run the store refuses does not take the others down.**
- `unnamed`: on a projected list, how many files were left out **without a
  name**, because their only name is a file name that is not a run key. Always
  0 in clear.
- `misfiled`: how many files the scan left out because their name is not
  their run's `key_of` (ADR 0040). A count in both regimes. In clear, `note()`
  also says each file and what to do about it. On a projected list the names
  are kept off the page. `Listing.misfiled` is the files themselves, as
  `Misfiled(stem, key, taken, safe, sharing)`, and `read_run` refuses a run
  addressed by such a name with `MisfiledRunError`, a `DocumentRefusedError`.
- `note()`: one line naming everything above that was left out, and a
  baseline whose run is not in the list. Empty when there is nothing to say.
  **An empty note does not mean nothing is missing**: a run removed from the
  store is named only where the baseline remembers it, as with `resolve_key`.
  - It is in English, for a terminal and for `--json`.
  - It names three refused runs and counts the rest. Every one is in
    `refused`.
  - It is true beside the list and beside one case's history alike.

**`left_out(listed, *, locale)`** is that line as a document shows it, in the
document's language. `locale` is mandatory, with no default, as on
`render_html`. Only the frame is translated: in clear, a refusal's sentence is
the store's and stays in English. It adds what to do about runs skipped for
their schema, which `note()` leaves to `advice()`, because a page has
no second line to put it on (#339).

**`left_out_parts(listed, *, locale)`** is the same line before it is joined:
a tuple of `LeftOutPart(lead, items)`, from `digline.report`, in the same order
and the same words. `lead` is a part with its own label (`ignored:`,
`refused:`, `left out for their name:` …), which is all that says what the part
is where nothing frames it. `items` are the files a misfiled part names, one
sentence each, in clear only. `left_out` is these parts joined with `; ` and
stays for a caller that wants one line. `digline view` shows the parts under
the list and under a case's history, as a list with no frame of its own: a
frame said twice what each lead says, and over a piece of advice it said the
advice was the thing not shown (#440). `runs_page` and `case_page` take either
in `ignored`.

`runs_page(..., against=None)` takes each run held against the reference, by
key, as a `digline.report.pages.Against`: the exit code `digline compare`
gives it, how many checks got worse, and `compare`'s sentence, or no code and
the refusal's sentence where the comparison was refused. Given, the list has a
column *Against the reference*. Keyword-only and optional: without it there
is no column, as before. `digline view` fills it with
`digline.host.compared`, one row at a time, leaving out the reference's own
run and each partial measurement.

Each `run` in `runs` is a `Run`, a frozen dataclass. These are the fields a
list of runs reads:

- `created_at`: when the run was made, an ISO 8601 UTC timestamp with
  microseconds. Where digline wrote the run's file, its key begins with it.
- `environment`: where inside the perimeter the run was made, as the suite
  declared it ([`Suite`](#suite)).
- `results`: one `CaseResult` per case the run holds.
- `aggregate`: the verdicts about the run as a whole
  ([aggregates](#aggregates-the-verdict-on-the-run)), each a
  [`Verdict`](#verdicts-and-comparison). Empty when the suite declares none.

**It opens every document.** Aggregates are in the run, and the store keeps no
index, so every stored run is parsed in full. That is what `digline view` pays
for the same screen.

**`mint` is mandatory, with no default.** `None` lists in clear. A
[`Minter`](#the-projection) lists projected: every run goes through
`project_served`, and through **one check on the minter for the whole list**.
One name gets one token on every row, which is what lets a row's aggregates be
held against the baseline's by name.

- **A run that cannot be projected is left out and named by its key, never
  shown in clear.**
- **A key is the name of the file the run is stored in.** Where digline wrote
  the file, the name is a time and a digest, which the projection leaves
  alone, so it names nothing. **A file somebody named otherwise is left out by
  the scan before it is read, and counted in `misfiled`**, on both lists
  (ADR 0040 §4, §5):
  - **in clear**, the note names the file, and says the name it should have
    where one can be said;
  - **projected**, the note gives the count and names no file, because a file
    name can be a person's. A refused file is named only if its name has a run
    key's form, and anything else the projection cannot name is counted in
    `unnamed`, control characters included.
- **The store answers *what is a run's key* one way, `key_of`, since 0.28.0.**
  `--run latest` leaves a renamed newest run out, resolves to the newest run
  filed under its key, and says in its note which file it left out. That was
  #332, ruled in ADR 0040.
- **On a projected list, `refused` and `baseline_refused` carry the refusal's
  type, not its sentence**, because a sentence can quote a name.
- **A minter that answers wrong refuses the whole call**, as
  `ProjectionRefusedError`: an answer without a token's form, one name given
  two tokens, or two names given one, anywhere in the list. So does anything
  the minter raises. digline never opens the table; it calls what it is handed
  ([ADR 0036](adr/0036-the-name-table-and-the-process-that-owns-it.md) §2).
- **One minter is not proved to be one table.** Nothing on a projected
  document says which table minted it, and that is ADR 0036's open question.

`PathRefusedError` is raised when `tenant` or `suite` is not one safe name.
A suite with no runs is an empty list, not a refusal. A run directory that
exists and cannot be opened is not an empty list: it raises
`DirectoryUnreadableError`, because nothing in it was read (#365).

`scan_runs` and `list_runs` stay internal. `suite_runs` is the read for a
program that shows runs. `resolve_key(store, suite, "latest")` is the one for a
program that needs only the newest.

### One case across runs: `case_history`

**`digline.report.case_history(runs, case_id)`** folds `(key, run)` pairs
into one case's history, oldest first, as a **`CaseHistory`** of
**`CaseEntry`** rows. It is the table `digline view` shows at `/case/<id>`, and
its input is the list `suite_runs` returns (#278):

```python
from digline.host import suite_runs
from digline.report import case_history

listed = suite_runs(store, tenant, suite, mint=None)
history = case_history(listed.runs, case_id)
print(listed.note())  # what the history does not cover
```

On a page, show `left_out(listed, locale=...)` there instead, or lay out
`left_out_parts(listed, locale=...)`.

Both are frozen dataclasses. A **`CaseHistory`** carries:

- `case_id`: the case it follows, as it was asked for: a name in clear, or a
  token on projected runs.
- `entries`: one `CaseEntry` per run given, oldest first.

A **`CaseEntry`** is how one run judged the case:

- `run_key`: the key the run was given under, the one `suite_runs` lists it
  by. `RunRef(tenant=..., suite=..., key=entry.run_key)` reads that run, so a
  row is tied to its run by this field and not by its position. It is the key
  as given: `case_history` does not check it against the run.
- `created_at`, `environment`, `config_hash` and `git_commit`: the run's own,
  copied from it. `git_commit` is `None` where the run was made with no git.
- `verdicts`: the case's verdicts in that run, each a
  [`Verdict`](#verdicts-and-comparison). Empty when the run had the case and
  judged nothing, and when the run does not have the case.
- `suspended`: why the case was set aside in that run, or `None` when it was
  not. On a redacted or projected run the reason is withheld, and a
  placeholder stands in its place. This is what tells an empty row apart: a
  case that was suspended, and not merely unjudged.
- `present`: `False` when the run does not contain the case at all.

- **The order is the rule:** `created_at`, then the key, so two renderings of
  one history put the rows in the same order.
- **A run the case is not in is a row with `present=False`**, not a missing
  row. A case added or removed shows as a gap.
- **The history covers the runs it was given, and only those.** A run the
  read left out is no row at all, and the rows around it close up, so the gap
  reads as continuity. What was left out is in `SuiteRuns.note()`, and in
  `left_out` for a page. **Whoever shows a history shows that line beside
  it.**

It refuses, as `DifferentRegimesError`, two ways:

- runs of which some are projected and some are not;
- projected runs and a `case_id` that is not a token. A name in clear matches
  no token, so every row would read `present=False`, which says *this case is
  in no run*. On a projected page, ask for the case by the token its links
  carry. A caller holding the name gets the token from its own minter.

**Runs in clear and an id with a token's form are not refused.** A case id is
free text, and that form is a legal one.

### Setting a case aside: `suspension_snippet`

**`digline.report.suspension_snippet(case_id, reason)`** returns the line that
suspends a case, `Case(id='...', suspended='...')`, for a person to add to the
suite and commit (#279). It is the line `digline view` shows at
`/suspend/<id>`. digline produces it and never applies it: `Case` is Python in
the user's repository, and a suspension is a decision about the suite, so it
goes through the review every other one goes through.

```python
from digline.report import suspension_snippet

line = suspension_snippet(entry_case_id, "flaky since the 2026-09 model update")
```

- **Both strings go into the line through `repr`**, so the line parses back
  to the same case id and the same reason, whatever either holds: quotes,
  backslashes, line breaks. That is the reason to call this rather than build
  the line by hand: a copy of the quoting is a copy of a rule about what
  reaches a file under review.
- **On a projected document the line carries a token.** The `case_id` there
  is the token the page's links carry, and the line puts it in the suite as
  if it were the case's name. So the line is usable as it stands only where
  the store is in clear. Where the runs are projected, the line names a case
  no suite has.

The page `digline view` serves the line on, `digline.report.pages.suspend_page`,
stays internal: its navigation links to `digline view`'s own screens.

### The first round: `render_run_html`

**`digline.report.render_run_html(run, *, locale)`** renders one run on its
own: the document `digline report` writes when the suite has no baseline yet
(#277). `read_baseline` answers `None` on a first round, and `render_html`
cannot take that `None`.

```python
from digline.core import compare
from digline.report import render_html, render_run_html

baseline = store.read_baseline(suite.tenant, suite.name)
if baseline is None:
    document = render_run_html(run, locale="en")  # look first, then promote
else:
    document = render_html(
        compare(run, baseline),
        run,
        baseline,
        locale="en",
        declared=suite.declared(),  # the `Suite` load_suite returned
    )
```

- **It is the same document as `render_html` wherever a section is about the
  run**: the header, the aggregates, the files under test, what answered and
  what judged. Where a section was about two runs, it says there is no
  reference, and groups the cases by what each verdict is.
- **It is not a verdict.** There is no headline, because "worse" is a relation
  and there is nothing to be worse than.
  - `digline report` still exits `2` on a first round with an unjudged case, a
    lost scale or nothing judged. A program gets the same number from
    [`run_exit_code(run, declared=...)`](#the-exit-code-exit_code-and-run_exit_code).
- **`locale` is mandatory**, for `render_html`'s reason: the document has a
  recipient.
- **On a projected page, project first**: `project_served(run, mint)`, or
  `suite_runs(..., mint=...)`. The document names nothing. Its header says
  it is redacted, and **beside that, that its names were replaced by strings
  and are kept by the data owner** (#313). A configuration parameter whose
  value was kept back still shows as a string and *not included*, even where
  the parameter is one of digline's own: that is #323.

It is not a way to skip the reference. A run with a baseline can be rendered
on its own, and that is a look at the run, not a comparison.

**`render_html(..., exit_code=None)`.** Given the code a front end computed
for the pair, `exit_code(headline(...))` below, the document says it under
its answer, *Exit code 1: what digline compare and digline report return for
this pair.*, and what decides it. Keyword-only and optional: without it the
document says neither, as before. `digline report` and the comparison page
of `digline view` pass it, so the file and the page say the same line. The
package cannot compute it itself: `digline.wire` imports `digline.report`.

### The exit code: `exit_code` and `run_exit_code`

The number `digline compare`, `report` and `explain` exit with, for a program
that shows a run and has to say whether it passes (#318). Both are in
`digline.wire` and both are pure. Neither needs a store, and both need **the
suite's declaration**, `suite.declared()`: which cases the suite measures, and
which watch the model or the judge. A run document does not record it, and
whether a run judged anything is read against it
([ADR 0049](adr/0049-a-run-that-judged-nothing-does-not-pass.md) §3):

```python
from digline.core import compare
from digline.report import headline
from digline.wire import exit_code, run_exit_code

declared = suite.declared()  # the `Suite` load_suite returned
baseline = store.read_baseline(suite.tenant, suite.name)
if baseline is None:
    code = run_exit_code(run, declared=declared)  # a first round
else:
    head = headline(
        compare(run, baseline), run, baseline, locale="en", declared=declared
    )
    code = exit_code(head)
```

`declared` is keyword-only and has no default, like `locale`: a path that
forgot it would read the run alone, and a judged canary would turn a suite that
measures a subject green. Pass `None` only for a document with no suite behind
it. Then the cases the document carries are what counts.

| Code | Constant | Means |
|---|---|---|
| `0` | `EXIT_OK` | proceed |
| `1` | `EXIT_WORSE` | a check got worse, a canary moved, or the judge contradicted a person about a reviewed answer (`reviewed_passed_no`, `reviewed_failed_yes`, [ADR 0059](adr/0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md) §1) |
| `2` | `EXIT_UNJUDGED` | a case could not be judged (`unjudged`), a calibration case left its band (`scale_lost`), a pinned file drifted from the reference (`pinned_drifted`), a pin the reference held lost its path beside a pinned file with no reference (`pinned_lost`, [ADR 0051](adr/0051-a-pinned-path-the-run-no-longer-records.md)), the run judged nothing (`nothing_judged`), or a check could not be paired with its reference, a `missing` and a `new` on one case, scope and name (`unpaired`, #642). Each is named in `unjudged_causes` by that key |

**Why a code is `1` is one function's answer**, `causes_of_one(head)` in
`digline.core`. It returns every cause that holds, each named as the headline's
field for it: `worse`, `canary_moved`, `reviewed_passed_no`,
`reviewed_failed_yes`. `exit_code(head)` is `1` exactly where it is not empty,
because it calls it. Read it wherever you print a `1`: `head.worse` alone is
`False` beside a `1` that a canary or the judge caused. It also reads a
`RecordedOutcome`, a register line's. `causes_of_one_alone(run)` is the same
for `run_exit_code(run)`, where only a contradiction exits `1`.
([ADR 0012](adr/0012-the-reading.md) §2, as amended 2026-12-17)

- **In `--json`** it is `exit_one_causes`, a list, beside `exit_code` on
  `compare`, `explain` and each register line of `log`. On `where` it is
  `run_exit_one_causes` beside `run_exit_code`, and
  `compared_exit_one_causes` beside `compared_exit_code`, on the suite and on
  each item of `suites`. Empty where the code is not `1`. `null` on a register
  line that exits `1` and was written before the causes were recorded. Added
  keys, so `output_version` stays 8.
- **A canary that moved is not a worsening.** The report answers *Did it get
  worse?* with *No* and says beside it that the measure is not reliable. A
  canary whose score dropped is counted among the checks that got worse too, so
  `worse` is `True` there and the answer is *Yes*.

Two more codes are exported beside them, and `exit_code()` never returns
either, because neither is a verdict on the suite. `EXIT_USAGE` (`64`) is the
command line refusing the request. `EXIT_INTERNAL` (`70`) is a failure nobody
anticipated: the command line prints its traceback and exits `70`, never `1`,
so a gate that measured nothing neither passes nor reports a regression
([ADR 0041](adr/0041-the-exit-code-of-a-failure-nobody-anticipated.md)).

**All three of `0`, `1` and `2` mean digline ran.** A non-zero exit is not a
failure of digline: `0` and `1` are a verdict on the suite — nothing got worse,
something did — and `2` is a verdict on the run: something could not be judged,
so it says nothing about the suite. `EXIT_USAGE` and `EXIT_INTERNAL` are not
verdicts at all, and `exit_code()` never returns either. Two of this project's
surfaces group these differently, and each is right about a different
question. digline's line falls between the three codes `exit_code()` can
return and the two it cannot. `digline-action` groups `0` and `1` as the
verdict on the suite and puts `2` with the rest, as one of digline's own codes
that is not a verdict on the suite.

- **`exit_code(head)` is the rule**, read from a `Headline`. A regression or a
  moved canary outranks the causes of `2`. A suspended case never fails, and a
  run of suspensions only does not pass: where none of the cases the suite
  measures was judged, `head.nothing_judged` is true and the code is `2`.
  **A case is judged when none of its verdicts is `error`**, which
  `case_judged(case)` in `digline.core` answers, and which
  `nothing_judged` and `unjudged_cases` both read. A case asked no check,
  as when every check reads a key of `expect` the case does not declare,
  holds no verdict: it is judged, and it is not one that could not be, but
  a run of such cases only still judged nothing. So is a case whose every check
  does not apply, and a run of nothing else judged nothing either. Before
  1.6.0, a `pass` beside an `error` made a case judged for
  `nothing_judged` and unjudged for `unjudged_cases`, so a run whose judge
  was down on every case exited `0` from `digline run` while its headline
  said no case was judged
  ([ADR 0049](adr/0049-a-run-that-judged-nothing-does-not-pass.md) §3, as
  amended 2026-12-07; #829). A
  suite of canaries and calibration cases only is judged by them. The
  headline's `locale` does not change the number
  ([ADR 0049](adr/0049-a-run-that-judged-nothing-does-not-pass.md)). A check
  the comparison could not pair with its reference, a `missing` and a `new`
  on the same case under the same name, makes `head.unpaired` above `0` and the
  code `2`: neither side was counted, and the sentence gives both scores
  (#642). Which of the six causes of `2` hold is `unjudged_causes` on
  `compare --json`, in the order this reads them, and there even when a
  regression makes the code `1`
  ([ADR 0053](adr/0053-promote-refuses-a-pin-nobody-named.md)).
- **`run_exit_code(run)` is the same rule with nothing to compare against.**
  *Worse*, a moved canary, a drifted pin and a lost pin are relations, so it
  cannot see them. What is left is `1` for a reviewed answer the judge
  contradicted, whose expected verdict is a person's; `2` for an unjudged case
  or a lost scale, read from the run alone; and `2` for a run that judged
  nothing, read against `declared`.
  - **It is held to `exit_code` by a test**: for any run, given the same
    declaration, it equals `exit_code` of the run compared with itself, in
    clear, redacted and projected.
  - `digline report` and `digline explain` compute their first-round code
    through it, so a program and the CLI cannot disagree.
- **On the wire**, `compare --json` and `explain --json` already carry the
  same number as `exit_code`, and MCP's `compare` and `explain` tools too.

### Promoting: `promote`, and why not `promote_baseline`

`promote(store, loaded, key, *, target, replacing, promoted_at)` makes the run
`key` the baseline of the suite `loaded` holds, and returns the reference it
wrote. That is the value a projection starts from
([ADR 0034](adr/0034-the-store-outside-and-the-reference-that-names-nothing.md)
§2).

- `key` is a run key. `latest` is refused: resolve it with `resolve_key`, which
  also returns the note on what its scan skipped.
- `target` is the spec of the target the run was measured with, as `--target`
  takes it, or `None` for the suite's own. **It is a parameter because only
  the caller knows which target was measured.** A suite with several targets
  would otherwise sign a run of one system as the reference for another
  ([ADR 0022](adr/0022-the-declared-price.md) §5).
- `replacing` is the reference this promotion replaces, as `compare` printed
  it: a key, or `none` where the suite has no baseline yet
  ([ADR 0031](adr/0031-the-reference-promote-replaces.md)).
- `promoted_at` is the signature's time, read by the caller: `utc_now_iso()`.

It refuses every condition `digline promote` refuses, because it is what
`digline promote` calls. The conditions are the ones
[ADR 0002](adr/0002-three-worlds-and-where-the-data-lives.md) §8 collects,
plus the moved reference from ADR 0031. The last one checked is
`BaselineMovedError`, raised when the baseline changed after `compare` read it.

**A reference that does not pass its own checks
is written all the same.** A reference is a measurement, and a failure in it is
one; but from then on `compare` reads that failure as the norm, since a failure
that stays a failure is no movement. So it is said, never refused, and no exit
code moves:

- `digline promote` names, on standard error, the cases that measure the system
  and the run-level checks the reference does not pass, each failing case with
  its checks. `promote --check --json` carries them as `failing`,
  `{"cases": [{"case_id", "checks"}], "run_level": [...]}`, or `null` where it
  would refuse. `digline view` says the same sentence beside its promote
  button. A canary, a calibration case and a reviewed answer are never named:
  each has a reading of its own.
- `compare()` returns them on every comparison as
  `Comparison.reference_failing`, and the cases added since the reference that
  this run fails as `Comparison.added_failing`. The headline says the first as
  *"The reference itself does not pass 2 cases and 1 run-level check: bad
  (agrees); bad-two (agrees)."*, which counts the run-level checks and names
  the cases, and the second as *"1 of the cases added since the reference
  fails in this run: bad."*. `--json` and the MCP server's `compare` carry
  `reference_failing_cases`, `reference_failing_checks` and `added_failing`,
  and under `full` the names, as `reference_failing` in `failing`'s shape and
  `added_failing_cases`.

([ADR 0072](adr/0072-promoting-a-case-that-does-not-pass.md))

**`FileResultStore.promote_baseline` is not documented, and that is on
purpose.** It takes the configuration hash the run must match as an argument.
That hash is the suite's, over the price of the target measured, and the value
a caller finds in reach is the run's own `config_hash`. Passed that value, the
check compares the run with itself and passes every time. It also takes the
suite's declaration, which no run document carries
([ADR 0049](adr/0049-a-run-that-judged-nothing-does-not-pass.md) §5).
`promote` takes what the suite was loaded as and computes both itself, so
there is nothing to pass wrongly. A program that implements a store of its own meets
`promote_baseline` on the `ResultStore` protocol, and what that protocol owes
is documented there.

### Asking first: `check_promotion`

`check_promotion(store, loaded, key, *, target, replacing, accepting_pins=...,
excluding=..., excluded_by=..., accepting_contradictions=...)` takes what
`promote` takes, less `promoted_at`, and returns a `PromotionCheck` instead of
writing. It is what `digline promote --check` calls.

- **It asks every condition `promote` asks, in the same order**, the moved
  reference included: `replacing` is typed, so the reference present now is
  read against it. What it answers is an instant old by the time anybody reads
  it; the promotion that follows asks again beside its write.
- **A refusal is returned, not raised**, when it is one of
  `PROMOTION_REFUSALS`, the conditions a promotion names: `refusal` is
  `(name, message)`, the class's name and its sentence, and `would_write` is
  `False`. Anything else raises as it would from `promote`, a run that is not
  there among them, because the question could not be asked.
- **It writes nothing**: not the baseline, not a directory, not a run.
- **It loads the target as `promote` does.** The configuration hash in force
  is computed over the declared price of the target measured, and that price
  is an attribute of the target object, which importing the suite (or the
  module `target` names) builds. A `suite.py` with no target, and a TOML
  suite, load none.

`PromotionCheck` carries `tenant`, `suite`, `run`, `replacing`, `cases` and
`checks` (of the reference that would be written, `None` where it would not),
`config_hash` (in force), `run_config_hash` (the run's, `None` where the run
could not be read as this suite's), `excluding`, `accepting_pins`,
`accepting_contradictions`, `refusal` and `would_write`. `digline promote
--check --json` prints the same keys, with `output_version`; they are the keys
a `promote --json` would carry, which does not exist today.

**A store of your own has to implement `check_promotion`.** It joined the
`ResultStore` protocol with `promote --check`, beside `promote_baseline`, and
a store that does not define it no longer satisfies the protocol. It takes
`promote_baseline`'s arguments less `promoted_at`, raises what
`promote_baseline` would raise first, and returns the reference it would
write, with `promoted_at` empty; it writes nothing. Share one body between the
two, as `FileResultStore` does: `tests/test_promotion_conditions.py` walks
`check_promotion` for conditions 8 and 11 and the document's conditions, as it
walks `promote_baseline`.

### Asking of a reference: `check_reference`

`check_reference(loaded, reference, *, target, suite_spec, base, root)` holds
a reference against the suite in force from its document alone, and returns a
`ReferenceCheck`. It is what `digline reference` calls. `reference` is the
document `read_baseline` returns, through `need_baseline` on the command line:
no run is read, so it answers where the run the reference was promoted from is
not in the store, as in a fresh clone. ([ADR
0086](adr/0086-checking-a-reference-without-its-run.md))

- **It asks four conditions**, each an entry in `asked` with `condition`,
  `holds` and `message`: `config_hash`, over the declared price of the target
  `target` names, as `promote` computes it; `cases`, against the suite's
  declaration, counting the cases left out at promotion; `pins`, the digest of
  each file the suite declares not to change, read now against `base` and
  `root` as `digline run` reads it, against the one the reference recorded;
  and `document`, every other condition `refusals_for` asks, with the
  exclusions and accepted contradictions the reference recorded, one entry per
  refusal. The message of one that does not hold is the promotion refusal's,
  ended with the next step.
- **It says what it did not ask.** `not_asked` is never empty: the cases'
  text, whether the target answers as it did, and the target's configuration
  are asked of no document. On a projection, the cases and the pins are not
  asked either; on a redacted reference, the pins. `not_applicable` names the
  conditions that are a relation with a run.
- **`every_asked_holds`** is whether every entry in `asked` holds. It never
  says that the reference stands, and `reference_check_json`, which `digline
  reference --json` prints, carries it under that name for that reason.
- **It writes nothing and calls no target.** The target is loaded, as
  `promote` loads it, for its price and the files it answers.

The conditions themselves are `reference_conditions(reference,
expected_config_hash, *, declared, pins)` in `digline.store`, beside
`refusals_for`, returning `ConditionAsked` entries; the pins are
`digline.core.pins.pins_held`, which reads two sets of digests the way
`compare` reads two runs'. The conditions are asked of the digline that runs
them, not of the one that promoted the reference: a release that adds one can
turn an old reference from `holds` to `does not hold`, and says so in its
changelog entry.

### The declaration: `Declared` and `project_declared`

A run document does not record which cases its suite declares, and whether a
run judged anything is read against that declaration
([ADR 0049](adr/0049-a-run-that-judged-nothing-does-not-pass.md) §3). So a
program that gives a run its exit code, or its headline, hands it the
declaration. These are the names it does that with, in `digline.core`:

- **`Declared(subject=…, watching=…)`** is two frozen sets of case ids and
  nothing else. `subject` holds the cases that measure the system. `watching`
  holds the canaries, the calibration cases and the reviewed answers, which
  watch the model or the judge
  ([ADR 0059](adr/0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md)
  §1). `every` is the two together. A suspended case is declared, under its
  kind.
- **`suite.declared()`** returns it for a loaded suite. A program with no suite
  file builds it by hand from the ids it knows.
- **`declared.of(run)`** narrows it to what `run` is about. A run of the suite
  is about every case declared. A partial measurement is about the cases it
  chose, and a selection with no subject case, of a suite that declares some,
  counts nothing: both sets come back empty
  ([ADR 0076](adr/0076-a-partial-measurement.md) §3).
- **`project_declared(declared, mint)`** returns the same declaration with
  each id minted as a projection mints a `case_id`. A projected run names its
  cases by token, so a declaration in clear held against it finds none of
  them, and the run reads as one that judged nothing
  ([ADR 0054](adr/0054-the-names-a-server-lets-out.md) §7).

A declaration in clear, held against runs a projection served:

```python
from digline.core import project_declared, project_served
from digline.host import one_table
from digline.store import FileResultStore, RunRef
from digline.wire import run_exit_code

table = one_table(mint, where="reading")  # mint: the owning process's
ref = RunRef(tenant=tenant, suite=name, key=key)
run = FileResultStore(project_root).read_run(ref)
declared = suite.declared().of(run)  # in clear

shown = project_served(run, table)
code = run_exit_code(shown, declared=project_declared(declared, table))
```

`code` is the code the run has in clear. `declared.of(run)` and
`project_declared(suite.declared(), table).of(shown)` give the same tokens.

**One table for the declaration and every run it is held against.**
`project_declared` checks nothing of what `mint` answers.
`digline.host.one_table(mint, *, where)` wraps the minter, holds it to one
token per kind and text for as long as you keep the wrapper, and refuses
an answer without a token's form, a name given two tokens and a token given
two names, as `ProjectionRefusedError`. `where` names the reading in the last
two of those sentences. A declaration and a run
minted through two tables do not pair. Every case then reads as undeclared,
and the code is `2`, not a pass.

**A declaration left in clear beside a projected run shows its case ids.**
Nothing refuses the pair. No declared id is the token of a case the run
carries, so every case of the declaration counts as absent from the run, and
`absent_cases`, `Headline.absent_cases`, `compare --json`'s key and the page
`render_html` writes list the ids as they are in the suite. The code is `2`,
as above, and the names the projection left out of the run are in the answer
beside it. So a program that projects a run passes the declaration through
`project_declared`, with the same table, before it composes anything from the
two. `digline-mcp` does under `--names project`.

**What it does not say.**
- **Which suite the declaration belongs to.** It carries no tenant, no suite
  name and no `config_hash`. A declaration held against another suite's run
  is not refused.
- **That there are two sets.** A `Declared` may gain a set beside `subject`
  and `watching` in a minor, as `watching` gained the reviewed answers. Read
  `every` for every declared case, and do not assume `subject` and `watching`
  are all of it
  ([ADR 0087](adr/0087-what-a-program-reading-a-store-may-rely-on.md) §3).
- **A case's data, its order or why it is suspended.** It has the ids and
  their two kinds, nothing else.
- **What a run carries.** A declared case the run does not carry is one of
  the cases that count, and it is not judged. **It does not make the code
  `2` by itself**: `2` says that no case that counts was judged, so a run
  that judged its other subject cases keeps the code it has without the
  missing one, `0` where nothing else moved. `compare` says the same: a
  case missing from a run is not a regression
  ([ADR 0076](adr/0076-a-partial-measurement.md), *Context*, item 3). What
  refuses such a run is `promote`, with `CasesChangedError`, naming the case
  ([ADR 0065](adr/0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md)
  §2). **`absent_cases(run, declared)`**, in `digline.core`, returns them,
  sorted, and `()` with no declaration. `compare`, `explain` and `view`'s
  comparison page name them, and say *every case could be judged* only when
  there are none; `Headline.absent_cases` holds them, which is
  `absent_cases` on `compare --json`, and `explain --json` states them as a
  fact of kind `absent` whose `absent_cases` lists them. None of them moves
  the code. **Only a case the run would have had to carry** is absent: a
  partial measurement is read against the cases it chose, and a re-judge,
  which carries its source's answers, names none
  ([ADR 0012](adr/0012-the-reading.md) §3, as amended 2026-12-16).
  *Corrected 2026-12-16:* this said *"A declared case the run does not carry
  counts, and counts as not judged"*, which a reader took to mean the code
  becomes `2`. It does not, and it never did.

**The cases by kind: `CaseKinds`.** `suite.case_kinds()` returns a
**`CaseKinds`**, in `digline.core`: the declared cases in four frozen sets of
ids, **`subject`**, **`canaries`**, **`calibration`** and **`reviewed`**.
A case is of one kind only, which `Case` holds, and a suspended case is in its
kind. **`counts()`** is how many of each, keyed by those four names, and
**`declared`** is the same cases as a `Declared`, equal to
`suite.declared()`. A `suite.toml` gives the same value without building its
target or its judges, through
[`read_toml_declaration`](#a-suitetomls-declaration-read_toml_declaration).

It sits beside `Declared` and not inside it, which ADR 0087 §3 would have
allowed: a `Declared` a program builds by hand would carry three sets nobody
filled, and an empty one reads as *none of that kind*. A `CaseKinds` is built
from a suite and from nothing else.

What it does not say: what a run is about (`of(run)` is `Declared`'s, and a
partial measurement's choice is not applied here); the ids projected
(`project_declared(kinds.declared, mint)` projects the two sets the exit code
reads); and a kind that a minor may add, as `Declared` may gain a set.

### Two runs side by side: `diffed`

**`digline.host.diffed(left, right, *, keys, locale)`** returns what `digline
diff` reads of two runs, as a **`Diffed`**. The command prints that reading
and nothing else, so a program and the terminal cannot read a pair
differently. `keys` are the two runs' keys, as `RunRef.key` takes them, in the
order of the command's arguments.

```python
from digline.host import diffed

reading = diffed(whole, partial, keys=(whole_key, partial_key), locale="en")
print("\n".join(reading.lines()))  # what `digline diff` prints
```

- **`difference`** is `diff(left, right)` from `digline.core`.
- **`labels`** are the two names every line gives the runs.
- **`sides`** has one line per run: its label, its key where the label is not
  the key, and its environment.
- **`header`** is what differs about the two systems, the commits first, then
  which side is a partial measurement.
- **`sentence`** is the counts.
- **`summary`** lists the differing checks, at most `SUMMARY_LIMIT`, and
  then how many were left out.
- **`per_sample`** is each side's cost and time per sample, or `None`.
- **`timing`** has the timing lines `compare` also prints.
- **`lines()`** is all of it in the command's order, blank lines included.

**A partial measurement beside a run of the suite** is read the way the
command reads it
([a partial measurement](#a-partial-measurement-run-case-and-samples)). A
case's check is paired where both runs hold the case, and is on one side only
where one does. An aggregate is read on the cases both runs judged
([ADR 0078](adr/0078-the-aggregate-over-the-cases-both-runs-judged.md) §6).

**The same outcome as the command.** Where `diffed` returns, `digline diff`
exits `0`. Where it raises, the command refuses with the same sentence and
exits `64`:
- `UsageError` for two keys that name one run;
- `diff()`'s refusals for two runs not measured the same way, among them two
  partial measurements at different sample counts.

Each of those is in `REFUSALS`.

**What it does not say.**
- **Which run is better.** Neither side is a reference, so no exit code is
  derived from a diff ([ADR 0008](adr/0008-the-two-run-report.md) §1).
- **What the command says on standard error.** Neither the note that
  resolving `latest` makes nor the warning about a document from a newer
  digline is in the reading. It takes two runs already read, not keys to
  resolve.
- **The `--json` document.** That is `digline.wire.diff_json`, built from the
  same `difference`, `labels` and `sentence`.

**What is stable, and what is not.** The fields are the promise: `difference`,
`labels`, and the presence and types of the others. **The text of `lines()`,
`header`, `sentence` and `summary` may change in a minor**, as any line
`digline diff` prints may. A program that needs a number or a check reads
`difference`, never a sentence
([ADR 0087](adr/0087-what-a-program-reading-a-store-may-rely-on.md) §2).

### Runs started and never written: `unfinished_runs`

**`digline.host.unfinished_runs(store, tenant, suite)`** returns one
**`Unfinished`** per run of `suite` that was started and never written, in key
order, which is the order they started in. It reads the
[journal](#the-run-that-was-killed) through a `FileResultStore`. It needs no
suite file, and it writes nothing. `Series.unfinished` is how many rows it
has, read through it: a journal whose run file is already written is a run
that finished, and neither counts it.

```python
from digline.host import unfinished_runs
from digline.store import FileResultStore

for row in unfinished_runs(FileResultStore(project_root), "acme", "support"):
    print(row.key, row.created_at, row.pid, row.host, row.process)
```

- **`key`** is the run's key, the one `digline run --resume KEY` takes.
- **`created_at`** is when the run started, as its first leg recorded it. It
  is the time the run's document will carry once the run is finished.
- **`cases_journalled`** is how many cases the journal holds a result for.
- **`legs`** is how many processes wrote the journal.
- **`pid`** and **`host`** name the process that opened the **newest** leg.
  After a resume, the first leg's process is the one that was killed.
- **`process`** is what this process can tell of that one, read when the row
  is built. It is the answer the note of `digline run` prints, from
  `digline.host.process_state(pid, host)`.
- **`series`** is the series the run was launched under, or `None` for none.
- **`usage`** is what the cases journalled cost, a `RunUsage`: the target's
  calls and the judges'. A case that was interrupted is on no record, so it is
  at least what the run spent.
- **`refusal`** is set for a journal this digline cannot read, and the run is
  still named, because it holds paid work. `created_at` is said there too where
  the first leg's header could be read, as in a journal 1.10 wrote, and is `None`
  where it could not. `series` and `usage` are then `None`.

**What `process` means.** One of four words, and only the first two are an
answer:
- **`running`**: the journal was opened on this host, by host name, and a
  process with that pid exists now. It may belong to another user. That is
  all it says. It does not say that the process is digline, or that it is
  writing this journal: a pid the system gave to another process since reads
  `running` too.
- **`ended`**: the journal was opened on this host, and no process with that
  pid exists now.
- **`elsewhere`**: the journal was opened on a host with another name, so
  nothing can be asked from here. This machine under a host name it has since
  changed reads the same way.
- **`unknown`**: the journal records no process, because a digline from
  before the header carried one wrote it; the system is Windows, where the
  question cannot be asked without ending the process; or the system refused
  the question.

**`running` and `ended` read only the host name and the pid.** Two machines
or two containers that report one host name and share the store are one host
here, so either answer can then be wrong. And the answer is the moment's: the
process can end, or a pid be reused, right after the row is built. **The
reading is of the moment, and at best**, and it is wrong in those cases without
knowing it.

**The words may grow.** `ProcessState` may gain a value in a minor. A reader
treats one it does not know as `unknown`. `pid` and `host` stay in the journal
for as long as `JOURNAL_VERSION` does not move
([ADR 0087](adr/0087-what-a-program-reading-a-store-may-rely-on.md) §1).

**What it does not say.**
- **Whether the run can be resumed.** A resume is refused when the suite, its
  cases, its files or its configuration moved since the run started, and only
  `digline run --resume`, through `prepare`, asks that.
- **Which cases are done.** It gives the count.
- **A journal whose run file was written.** That run is finished, so it is
  left out here. `digline run` removes such a journal and says so.
- **Why a journal is empty.** A run killed before its first case was
  journalled has `cases_journalled` at `0`. So does a run refused before its
  first call that left its journal behind, which the reading does not tell
  apart (#1183).

### A suite's runs by key: `run_keys`

**`digline.host.run_keys(store, tenant, suite)`** returns a **`RunKeys`**:
the suite's stored runs by key, without building one. It is for a program
that reads a store and wants the keys and the days, which
[`suite_runs`](#reading-and-promoting-from-a-program) gives only by reading,
and projecting, every document.

```python
from digline.host import run_keys
from digline.store import FileResultStore

for listed in run_keys(FileResultStore(project_root), "acme", "support").keys:
    print(listed.key, listed.day)
```

- **`keys`** is one **`RunKey`** per run, in `suite_runs`'s order: key
  order, which is chronological where digline named the files.
- **`RunKey.key`** is the stored file's name, the key `read_run` takes.
- **`RunKey.day`** is `YYYY-MM-DD`, the date a key of `key_of`'s form begins
  with, or `None` for a file named otherwise.
- **`skipped`**, **`unreadable_count`** and **`misfiled`** are the scan's
  exclusions, the same three counts `SuiteRuns` carries: files at another
  schema by version, files this version cannot place, and files whose name is
  not their run's key. Counts, never names.

**What to do about `skipped`** depends on the direction: a version below the one
this digline writes is a store to
[migrate](#bringing-a-store-to-the-current-schema-from-a-program-that-imports-no-suite),
and one above it asks for a newer digline. **`RunKeys.advice()`** says which, in
the sentences `digline list` prints, and is empty where nothing was skipped. It is
what `SuiteRuns.advice()` says of the same counts.

It costs the store's scan: each file is opened for its schema, its
`created_at` and its `config_hash`, and no `Run` is built.

**What it does not say.**
- **Whether each run can be read.** A document the read would refuse is
  listed here by key, and is in `suite_runs`'s `refused`, not its `runs`.
- **Which run is the reference.**
  [`baseline_key`](#the-references-run-baseline_key) reads that.
- **The time of day.** It is in the key, made safe as a file name, and the
  slug cannot be turned back into a time; `read_run(ref).created_at` is the
  time.
- **Anything a run holds.**

### The reference's run: `baseline_key`

**`digline.host.baseline_key(store, tenant, suite)`** returns the key of the
run the suite's reference was promoted from, the string a `RunKey.key`
matches, or `None` where the suite has no reference. It reads one document,
the reference. `suite_runs` says the same as `SuiteRuns.baseline_key`, by
reading and building every run as well.

```python
from digline.host import baseline_key, run_keys
from digline.store import FileResultStore

store = FileResultStore(project_root)
reference = baseline_key(store, "acme", "support")
for listed in run_keys(store, "acme", "support").keys:
    print(listed.key, "reference" if listed.key == reference else "")
```

A reference this digline cannot read raises what `read_baseline` raises,
`DocumentRefusedError` among them, and is never `None`: `None` says there is
no reference, and a reference that is there and unread is not that.
`suite_runs` says the second case as `baseline_refused`.

**What it does not say.**
- **Whether the run is stored.** A reference is committed and `runs/` is
  not, so in a clone or in CI the key names a run that is not there.
- **Whether the reference still holds** against the suite.
  [`check_reference`](#asking-of-a-reference-check_reference) asks that.
- **Who promoted it, or when.** The register keeps the history, and the
  reference's `promoted_at` the time.

### A `suite.toml`'s declaration: `read_toml_declaration`

**`digline.host.read_toml_declaration(path, *, root=None)`** returns a
**`TomlDeclaration`**: the suite's `tenant`, `environment` and `name`, as
`[suite]` writes them, and `kinds`, its cases by kind as a
[`CaseKinds`](#the-declaration-declared-and-project_declared). It opens the
suite file and the cases files it names, and nothing else: **no plugin is
imported, no target or judge is built, and no credential is looked up.**
Loading the suite does all three, because its judges are built from their
coordinates when it is loaded.

```python
from pathlib import Path

from digline.host import read_toml_declaration

declaration = read_toml_declaration(Path("suite.toml"))
print(declaration.tenant, declaration.name, declaration.kinds.counts())
declared = declaration.kinds.declared  # what run_exit_code is handed
```

The cases are read by the function `load_suite` reads them with, held to the
same perimeter, `root` or the suite's directory, and each case is refused by
`Case` as it is there. A file, a `[suite]` or a cases file that cannot be read
raises `UsageError`.

**What it does not say: `not_read`.** A field, so a program reads it rather
than this page: `checks`, `target`, `judges`, `config_hash` and `loads`. The
checks, the target and the judges are not built, so `config_hash` is not
known, and a suite that `load_suite` would refuse, for one of them or for a
rule `Suite` holds across its cases (two cases with one id, a canary in a
suite of one sample), is read here without a refusal. The words may grow in
a minor. Nor does it read a `suite.py`, which is code: importing it is the
only way to know what it declares.

### The cases in a file: `read_cases`

**`digline.host.read_cases(path)`** returns the cases a cases file holds, a list
of [`Case`](#case), in the file's order. It is for a host tool that has to show
or check the cases and has no reason to load the suite. It opens that one file,
and nothing else: **no module of the suite is imported, no provider is looked
up, and nothing is called.** So it reads the file beside a suite whose provider
is not installed, or whose `suite.py` does not import.

```python
from digline.host import read_cases

for case in read_cases("captured.json"):
    reviewed = case.reviewed_answer
    if reviewed is None:
        print(case.id, dict(case.vars))
    else:
        print(case.id, reviewed.input, reviewed.output, reviewed.good)
```

- **Each case is whole**, as [the cases file](declarative.md) writes it: `vars`,
  `expected`, `label`, `group`, `context`, `metadata`, `expect` and the rest. A
  suspended case is there, with its reason.
- **The answer a person reviewed** is
  [`Case.reviewed_answer`](#casereviewed_answer-a-persons-yes-or-no-about-an-answer),
  or `None` where the case has none: `output` the answer, `input` the question
  it replies to, and `good` the person's yes or no, `None` while it waits for
  one. Where the person changed their mind, `good` is the first verdict and
  `revised` the one after it.
- **A suite that also needs the file** loads it the same way, beside its own
  cases: [`docs/record.md`](record.md#from-recordings-to-cases-digline-record-import).
  A relative `path` is read from the process's working directory.

**A file that is wrong is refused whole, with `UsageError`:** one that cannot be
read, is not a regular file, is not UTF-8, is not JSON, nests its values too
deep or holds an integer too long to be read, is not an array, or has an entry
that breaks one of the rules below. The message names the file, and the entry by
its position. It can also quote the case's id or a value of the case, so show it
only to somebody who may read the file. No case is returned from a file with one
bad entry.

**What is checked in an entry, and what is not.**
- **Checked:** the entry is an object with no unknown field and an `id` that is
  not empty; `expect`, `calibration` and `reviewed_answer` are objects, and the
  last two have no unknown field; `low` and `high` are numbers that make a band;
  in the reviewed answer, `input` and `check` are text, and `good` and
  `held_out` are `true` or `false`; `expected`, `group` and the reason in
  `suspended` are not empty where they are given; and no two kinds of case are
  declared at once.
- **Not checked: the type of `id`, `vars`, `context`, `metadata`, `suspended`,
  `label`, `group` and `canary`.** Each is returned as the file has it. A `vars`
  that is a string, a `label` that is text or a `group` that is an array builds
  a `Case` whose attribute is not of the type `Case` declares. `expected`, and
  the `output` of a reviewed answer or of a calibration, can be any JSON value
  by design.

So a program that reads a file it did not write asks for the type before it
uses a value: `dict(case.vars)` raises on a `vars` that is a string, and an `id`
that is an array is not a key of a `dict`.

**A file that does not exist is an empty list, and not an error.** The first
import creates the file, and a suite that loads it has to work before that. A
tool that was given the path checks for itself that it exists, or a mistyped
path reads as *no cases*. Only a missing file is: a path the process may not look
up and a link to a file that is not there are a `UsageError`.

**What it does not say.**
- **What a run was made with.** It reads the file as it is now. A case edited,
  added or removed since the run reads as it is today, and the run keeps its
  own copy of what it recorded. Nothing here tells the two apart.
- **Which suite the file belongs to**, or whether that suite loads. The rules
  `Suite` holds across its cases are not applied: two cases with one id are both
  returned.
- **That the file is inside the suite's directory.** It reads the path it is
  given. `load_suite` and `read_toml_declaration` hold the path to the
  perimeter, and this does not.
- **Cases written in a `suite.py`**, or built there from anything else. They are
  code, and only importing the suite gives them. The same is true of the check
  a case is judged by.
- **Who may read it.** The cases are payload, and the file holds them in clear.
  An answer held out to test the rubric is returned like the others, with
  `held_out` true: shown to whoever tunes the rubric, it no longer tests it.

### The recorder, as `record status` reads it: `record_status`

**`digline.host.record_status(root, *, tenant=None, loaded=None)`** returns
one **`TenantRecorder`** per tenant, with its switch and its recordings: every
tenant with a switch file or recordings, or `tenant` alone. `digline record
status` calls it and prints it, and `--json` is
`digline.wire.recorder_status_json` of it, so a program and the command read
the recorder the same way.

```python
from digline.host import load_suite, record_status

_, loaded = load_suite("suite.py", root=project_root)
for tenant in record_status(project_root, loaded=loaded):
    for recorded in tenant.suites:
        print(recorded.suite, dict(recorded.not_recorded), recorded.since_last_import)
```

- **`TenantRecorder.suites`** is one **`SuiteRecordings`** per suite:
  `calls`, `episodes`, `orphans`, and **`SuiteRecordings.not_recorded`**, the
  calls every process said it did not record, counted by reason (`ceiling`,
  `sampled out`, `off for this tenant`, `config invalid` and the others the
  recorder names).
- **`SuiteRecordings.since_last_import`** is how many of the suite's
  recordings were written after its last import, and
  **`SuiteRecordings.imported`** whether its draft holds any case from the
  recordings: `False` is *never imported*, with the total beside it. Both are
  read for the suite `loaded` names, what `load_suite` returned, and are
  `None` for every other suite: *not read*, never *nothing arrived*.
- **`SuiteRecordings.import_not_read`** says why they are `None`:
  `"not_named"` for a suite `loaded` does not name, and `"no_capture"` for
  the one it names where that suite declares no capture source, which has no
  draft to import into. That suite is answered, not refused. `None` where the
  import was read.
- `tenant` defaults to the suite's where `loaded` is given.

**What it does not say.**
- **Any recording.** It reads counts and sizes, and returns no payload.
- **A call the recorder never saw.** A process that keeps no counts file is
  counted in `uncounted`, not under a reason.
- **What `since_last_import` is for a suite not named.** `None`.

Under ADR 0087 the promise is on the fields, not on the sentences the command
prints from them
([ADR 0087](adr/0087-what-a-program-reading-a-store-may-rely-on.md) §2).

**The document `record status --json` prints.** The same reading, under
`OUTPUT_VERSION`, and the keys are the promise, as they are for every other
`--json`. It carries no `exit_code`: the status is not a gate. At the top,
**`output_version`** and **`tenants`**, one object per tenant, each with
**`tenant`**, **`switch`** and **`recordings`**.

`switch`, the tenant's switch file and what the recorder will do with it:

| key | type | what it says |
|---|---|---|
| `path` | string | where the switch file is, or would be |
| `state` | string | `absent` (no file), `valid` or `invalid` |
| `on` | boolean | whether the recorder records for this tenant: `false` for an absent or invalid file |
| `sample`, `redact`, `ceiling`, `interval` | number, string, integer (bytes), number (seconds), or `null` | the values the recorder will use, a default where the file declares none; `null` unless `state` is `valid` |
| `declared` | array of strings | which of those the file declares itself |
| `refusal` | string or `null` | why an invalid file is refused: the sentence the application prints on standard error |
| `production_refusal` | string or `null` | why a valid file would still be refused in production |

`recordings`, what was written under the tenant:

| key | type | what it says |
|---|---|---|
| `path` | string | the tenant's recordings directory |
| `size` | integer | the bytes of the recordings as written, the measure the ceiling is held against; the disk holds more |
| `stopped_at_ceiling` | boolean | the recorder stopped at the ceiling and left its marker |
| `unreadable` | integer | recordings that could not be read |
| `uncounted` | integer | processes that wrote recordings and keep no counts file, so what they did not record is *not counted*, never *nothing* |
| `stale_gate_markers` | array of strings or `null` | the run keys of gate markers older than the staleness no writer reads any more; `null` for a marker that could not be read |
| `suites` | array | one object per suite, below |

Each suite:

| key | type | what it says |
|---|---|---|
| `suite` | string | the suite's name |
| `calls`, `inside_episodes` | integer | the single calls recorded, and how many of them were made inside an episode |
| `episodes`, `interrupted` | integer | the episodes recorded, and how many the application raised inside |
| `orphans` | integer | the calls marked orphans |
| `not_recorded` | object of integers | the calls every process said it did not record, by reason |
| `noted` | object of integers | the calls recorded with something noted, by note |
| `imported`, `since_last_import` | boolean or `null`, integer or `null` | whether the suite's draft holds a case from the recordings, and how many recordings came after its last import; `null` where the import was not read |
| `import_not_read` | string or `null` | why the import was not read: `not_named`, a suite `--suite` does not name, or `no_capture`, the suite it names declares no capture source; `null` where it was read |
| `from_gate` | integer | the recordings kept apart as the gate's, counted in none of the above |
| `setups_in_force` | object | per form, `single_calls` and `episodes`, the first eight characters of the setup the import holds, or `null` |
| `under_earlier_setups`, `earlier_setups` | integer, array of strings | the eligible recordings under another setup, and those setups, eight characters each |

**What `from_gate` counts, for whoever reads the traffic.** While a `digline
run` is in progress, every call of the application written under the same
root and tenant is counted apart as the gate's, in `from_gate`, and is in no
other count and in no import: not only the calls the run itself made. The rule
errs towards the gate on purpose
([ADR 0058](adr/0058-the-recorder-a-call-recorded-where-the-application-makes-it.md)
§4, as amended 2026-11-05), and
[the recording's format](recording-format.md#a-run-in-progress-the-gates-calls)
says how a writer reads the marker.

### Where `run --json` prints no run: the plan, and a run that stopped

Two documents of `digline run --json` carry no run, and each is printed where
nothing was printed before. A program tells them apart by key: a run has
`key`, a plan has `target_calls`, a stop has `reason`. Neither moved
`OUTPUT_VERSION`
([ADR 0087](adr/0087-what-a-program-reading-a-store-may-rely-on.md) §4, §5).

**`digline run --check --json`** prints the plan, exit `0`, with every line
`--check` says still on standard error. Nothing is called and nothing is
written. `digline.host.run_check_of(planned, *, max_cost)` builds it as a
`digline.wire.RunCheck`, whose `estimate` is a `digline.wire.RunCheckEstimate`
or `None`, and `digline.wire.run_check_json` renders it:

- `tenant`, `suite`, `cases`, `samples`, `target_calls`, `reused`,
  `calibration_calls` and `reviewed_calls` are the plan's counts.
  `judge_calls_at_least` is `true` where a judge's calls are a floor, not a
  count, and `sentence` is the plan as the terminal says it.
- `partial` is the partial measurement chosen, or `null`, and `max_cost` the
  ceiling the run would be given, or `null`.
- `estimate` is `from_run`, the run it was read from, `usd`, `same_config`,
  and `every_cost_known`, **which is that run's**: no call of the run about to
  be made has been priced. Where there is no estimate it is `null`, and
  `no_estimate` says why.

**A run that stopped before it was written** prints a
`digline.wire.RunStopped` under `--json`, built by `digline.host.stopped_of`
and rendered by `digline.wire.run_stopped_json`. The three classes are
`digline.wire`'s, beside the functions that render them, and `digline.host`
does not export them: the host builds them, the wire owns their shape. The exit code and the sentence on standard
error are the ones the command already gave. It carries `tenant`, `suite`,
`run`, the key the run would have had, and:

- `reason`: `max_cost` for the run's own ceiling (exit `2`); `series_ceiling`
  for a series' ceiling, during the run (exit `2`) or already spent before its
  first call (exit `64`); `interrupted` for Ctrl-C, or code the suite reached
  that asked the process to end; `refused` for a refusal inside the run
  (exit `64`). The words may grow in a minor;
- `journal`, the key of the journal the stop left, as
  [`unfinished_runs`](#runs-started-and-never-written-unfinished_runs) reads
  it after the stop, and `cases_journalled`; both `null` where none was left;
- `spent_usd` and `ceiling_usd` for a ceiling, `series` for a series' one,
  and `refusal`, the refusal's type name. Its sentence is not in it: it can
  quote the suite's own code, and it stays on standard error.

Not a stop: a request refused before the plan, which still prints nothing; a
failure nobody anticipated, exit `70`; and a signal the process does not
catch, after which nothing can print. **A `SIGTERM` is one of those**: `digline
run` installs no handler for it, so a run ended that way prints no document,
under `--json` or not, and leaves its journal for `unfinished_runs` to find.

### A comparison's rows, for a program

`compare(run, baseline)` returns a `Comparison`, and **`Comparison.deltas`** is
its rows, one `AssertionDelta` per check on either side. Five fields of a row
are what a program keys and filters on:

- **`case_id`**: the case, or the empty string for a check of the whole run;
- **`assertion`**: the check's name, `score.name` in the run file;
- **`outcome`**: one of the `Outcome` words, which may grow, as
  `not_compared` was added in 1.6.0 (below);
- **`scope`**: `case` or `run`;
- **`canary`**: whether the row is a canary's, which watches the model rather
  than measuring the system.

The other fields are described where their reading is, below.

#### `FalseWorse`: what a check's noise floor says

`AssertionDelta.false_worse` is a **`FalseWorse`**, or `None`. It says how often
this check is reported worse when nothing changed, read from the reference's
samples
([ADR 0090](adr/0090-what-a-checks-noise-floor-says-about-its-own-false-alarms.md)).
It is about the check against this reference, not about what the run did, so it
does not depend on `outcome`.

**`None` is *no question to ask*:** the reference's verdict was not sampled or
has no score, the row has one side only, or it is an aggregate's, a reviewed
answer's or a calibration case's. **A `FalseWorse` whose `absent` is set is
*asked, and no rate can be stated*:** every number in it is `None`, and `bound`
and `replayed` are `False` and say nothing.

| Field | Type | What it holds |
|---|---|---|
| `rate` | `float` or `None` | how often a run of an unchanged system reports this check worse past its floor, between 0 and 1. It assumes independent, roughly normal samples and a run as noisy as the reference |
| `bound` | `bool` | `True` where the tolerance is wider than the floor: the real rate is at most `rate` |
| `replayed` | `bool` | `True` where the reference's samples were judged again over stored answers, which vary less than live ones: the real rate is higher than `rate` |
| `degrees_of_freedom` | `int` or `None` | the reference's judged samples less one |
| `smallest_drop` | `float` or `None` | the smallest drop of the score the check reports. A real worsening of about that size is reported about half the time |
| `drop_from` | `"tolerance"`, `"floor"` or `None` | which of the two sets `smallest_drop` |
| `flips_at` | `float` or `None` | the distance from the reference's score down to the threshold, where it is nearer than `smallest_drop`; `None` otherwise |
| `absent` | a word or `None` | why no rate is stated: `undeclared`, the check declares no `floor_standard_errors`; `fewer_than_two` judged samples in the reference; `binary`, they are all 0 or 1; `tied`, they are all equal. `None` where a rate is stated |
| `reference_sd` | `float` or `None` | the standard deviation of the reference's judged samples |
| `run_sd` | `float` or `None` | the same of this run's, and `None` also where fewer than two were judged |

Read `absent` before `rate`, and say `bound` and `replayed` beside the rate: a
rate shown without them claims more than was measured. The words of `absent` may
grow in a minor, so show one you do not know as it is. The same facts are in
`--json` under the names in
[*What `--json` promises*](#what-json-promises).

### `Loaded`: what `load_suite` returns

`Loaded` is the second value `load_suite` returns, and it is published as an
**opaque value**. Keep it and pass it back to `load_target` and to `promote`.
What is committed is its name and that path. Its fields are internal.

Until it was named here, `load_suite` returned it and `load_target` took it,
both documented, while the type itself had no name on this page. Publishing
it closes that gap too: `load_target` no longer takes a type the page does not
name.

### `REFUSALS`: what to catch

`REFUSALS` is a tuple of every exception class digline raises on purpose, with
a sentence written for a reader. Anything else that escapes digline is a bug
and should travel as one: digline's command line exits `70` on it, with the
traceback. What it commits to:

- **Complete.** Every refusal digline defines is in it, and a test fails on
  one that is not. digline's own command line, `digline view` and
  `digline-mcp` all catch this tuple, and nothing narrower.
- **Named, never copied.** Write `except REFUSALS`. The tuple is read from the
  installed digline, so a refusal added in a later version is caught without
  your code changing. A copied list is how a refusal once reached a person as
  a closed connection.
- **A class leaves it only with a changelog entry.** Adding one is an ordinary
  change. Removing one would stop your code from catching it without anything
  turning red, so it is announced as a break.
- **The message is for a reader inside the perimeter.** It can name the
  tenant, the suite, a path or a run key. Whether to show it across a boundary
  is up to the program showing it.

It is a tuple because `except` takes a class or a tuple of classes, and nothing
else. It is meant for catching, not for extending. To catch your own errors
beside digline's, compose them: `except (*REFUSALS, MyError)`. digline's
command line does the same with `OSError`. No program outside digline has
needed digline's front ends to show one of its errors as a refusal. **If a
plugin ever does**, the form is a common base class the refusals inherit,
which can be added without breaking a caller of the tuple.

**`RefusedError` is the refusal that has no name of its own.** Most of the
sentences digline writes for a declaration it cannot accept are raised as it:
`Contains(needle="")`, a `Suite` that names a check it does not have, an
endpoint that does not answer at preflight. It is a subclass of `ValueError`,
so `except ValueError` still catches it, and it is in the tuple. A bare
`ValueError` is not, and has not been since ADR 0041 §4.2. When one reaches a
front end it is a failure nobody anticipated: the command line exits `70` on
it, and `digline-mcp` passes it on as an unexpected error.

Some validators still raise a bare `ValueError` on purpose. These are `Score`,
`Verdict`, `Usage`, the `Run` family, and the parsers that run inside a
target's or a judge's call. The same `raise` also guards digline's own
computation, or is caught before it could reach a front end. A program that
builds those values catches `ValueError`, as before.

`NOT_REFUSALS` is exported beside it and is not documented. It is the other
half of the classification's bookkeeping and stays internal.

## A run re-judged from another suite's answers

`Run.rejudged_from` is the key of the run whose recorded answers a re-judge
judged. From schema 27 that run may be one of another suite of the same tenant,
and then `Run.rejudged_from_suite` says which, a `SourceSuite`:

| Field | What it holds |
|---|---|
| `suite` | the other suite's name |
| `verified` | what both sides recorded and was compared equal: `artifacts`, the files under test, and `target_config`, the target's configuration. What is not here is the word of whoever ran `rejudge --from-suite` |

`None`, an absent key in the document, is a run of the document's own suite.
That is every re-judge without `--from-suite` and every document written before
schema 27, which `digline migrate` leaves without the key.

**A program that reads `rejudged_from` alone sees a key and looks for it in the
wrong suite.** It still knows that the target was not asked, which is what the
key is there to say. But resolved in the document's own suite, that key usually
names nothing, and the read is a *run not found*. It can also name **another
run**: a key is a time and a `config_hash`, neither holds the suite's name, and
two suites with the same checks can each hold a run under one key. So read the
two together:

```python
from digline.store import RunRef


def source_of(run):
    """The run these answers were recorded in, or `None` for one that measured."""
    if run.rejudged_from is None:
        return None
    other = run.rejudged_from_suite
    suite = run.suite if other is None else other.suite
    return RunRef(tenant=run.tenant, suite=suite, key=run.rejudged_from)
```

In code, `rejudge(suite, source, key=…, from_suite=…)` takes the `SourceSuite`,
which `source_identity(source, target_config=…, artifacts=…)` returns or refuses
with a `ReplayError`. Without it, a run of another suite is refused. The
command, and what it checks, are in
[`rejudge`](rejudge.md#another-suites-answers-from-suite)
([ADR 0083](adr/0083-rejudging-another-suites-recorded-answers.md)).

## Whether a run measured the system

A run can judge answers that nobody asked the system for. `measured_the_system`
in `digline.core` says whether this one did, and every reading of digline's asks
it there. A tool that shows runs, or schedules them to watch a system, asks it
too:

```python
from digline.core import Run, measured_the_system


def watched(run: Run) -> str:
    found = measured_the_system(run)
    if found:
        return "the system was asked"
    return "only the judging was measured: " + ", ".join(found.facts)
```

The answer is true where the run asked the system, on at least one case. Where
it did not, `facts` names each thing the run records that says so:

| Fact | What the run records | Its `answers_from` |
|---|---|---|
| `rejudged` | `rejudged_from`: a stored run's answers, judged again | that run's |
| `reviewed_round` | `rejudged_only: "reviewed"`: a round on the reviewed answers alone, always beside `rejudged` | that run's reviewed answers |
| `captured` | `answers: "captured"`: the target declared that it reads answers back | `before_the_run` |
| `no_case_asked` | every case is a reviewed answer or a calibration case | `before_the_run` |

`answers_from` is the run's **kind**, `system` or `before_the_run`, and
`compare` pairs two runs of one kind. A re-judge is of the kind of the run it
replays, so it still compares with the reference that run compares with.

`unpairable(run, reference)` says whether `compare()` would refuse the two, and
why: `reviewed_round`, `run_before` (the run's answers were given before it, the
reference asked the system), `reference_before` (the other way round), or `None`.
`compare()` raises `UnpairableRunError`, in `REFUSALS`, with a sentence that says
which and what to do.

`refuse_unpairable(run, reference)`, from `digline.core`, is that refusal on its
own: it returns `None` where `unpairable` does, and otherwise raises
`UnpairableRunError`, a `ValueError`, with the sentence `compare()` raises.
`reference` may be `None`, which is how `digline compare` asks before it looks
for a reference: then only a round of `digline rejudge --reviewed` is refused,
because no reference would change that answer.

**What it cannot say.** A target that reads captured answers back and does not
declare it writes a run this answers *yes* of. On a run written before 1.11,
`captured` and `reviewed_round` were not recorded and are never reported;
`rejudged` and `no_case_asked` were, and are
([ADR 0089](adr/0089-a-target-that-declares-it-replays-captured-answers.md)).

## What `--json` promises

`digline compare --json` and `digline run --json` print an object whose first
key is `output_version`, currently `9`. It is bumped when the shape changes and
is **not** `SCHEMA_VERSION`: that one versions documents already on disk and
comes with migrations, because a run file written last month must still be
readable. This one versions what a pipeline parses on stdout today, where
nothing is migrated and the only question is whether the consumer knows the
shape moved. A reworded sentence must not bump the storage schema, and a new
field inside a `Run` must not bump the output contract for consumers who saw no
change.

**Since 2026-10-12, a change in what a number means is a bump too**, even when
its key and its type stay the same: a consumer that reads the number would
otherwise go on parsing it and be wrong in silence, with the version unchanged.
**Since 2026-10-25 that covers any value, not only a number**: a count or a
boolean whose meaning moves is a bump as well. The version does not cover a
word in a vocabulary changing, such as an outcome or a kind a consumer matches
on: the value is still a string.

**Version 9 comes with a third outcome**, a check that
[does not apply](#a-check-that-does-not-apply) to its case, and changes what
existing keys hold because of it. No key is renamed or removed.
- `status` in a run document may be `not_applicable`, and its `score` is then
  `null`. Under 8 a `null` score was always an `error`;
- `outcome` on a delta of which one side does not apply is `unchanged`, with
  `delta` `null`, or `regressed` where the check started applying and fails;
- `stopped_applying`, and `rules_stopped_applying` on the headline, are read
  from that outcome. They are true for any check, and for one that failed in
  the reference as for one that passed. Under 8 they read an `EachStep`'s pass
  alone;
- an aggregate's `considered`, and the rate over it, leave out the cases the
  check did not apply to. Under 8 an `EachStep` that applied to no step was
  counted as passed.

It adds `started_applying` and `rules_started_applying`, the inverse, and
`not_applicable` on a check's agreement row in `explain --json` and on `diff
--json`'s `counts`
([ADR 0092](adr/0092-not-applicable-a-third-outcome.md) §8).

It also adds [who reported a configuration](#who-reported-a-configuration):
`reported` and `reviewed` on each configuration of a run document, and
`reviewed` on `log --json`'s sightings and spans. `null` is *not recorded*, and
an empty `reviewed` is *not reviewed*. `absence` there may be `no_instrument`, a
suite with no judge, which read `declared_nothing`.

**`rejudged_from` may name a run of another suite**, and that is a change in
what the key holds. Under 8 it always named a run of the document's own suite.
Where `rejudged_from_suite` is beside it, the key is of the suite named there
([below](#a-run-re-judged-from-another-suites-answers)). It adds
`rejudged_from_suite` to a run document, `{suite, verified}`, and to `compare
--json`, the suite's name, each absent where the answers are the suite's own; and
`source_suite` to each entry of `log --json`'s `replays`, `null` there.

**Version 8 changes what `outcome` holds on an aggregate's delta whose count
moved.** Where both documents record what it needs, such a delta is compared on
the cases both runs judged and reads `regressed`, `improved` or `unchanged`,
where version 7 read `not_compared`. `common`, beside it, carries the figures it
was read on ([ADR 0078](adr/0078-the-aggregate-over-the-cases-both-runs-judged.md)).
No key is renamed or removed.

**Version 7 changes what three values mean, and adds a word.** No key is
renamed or removed.
- `nothing_judged` on `compare --json` reads a case as judged only when none of
  its verdicts is `error`. Under 6 a `pass` beside an `error` was enough, so a
  run whose judge was down on every case read `false`;
- `outcome` on a delta whose two sides counted different cases is
  `not_compared`, where it was `regressed` or `improved`;
- `kind` on a check fact of `explain --json` follows that `outcome`;
- `counts` has the word `not_compared` and counts those deltas, which under 6
  were counted under none.

**Version 6 lets two keys be `null`.** In the `reviewed` object of a run
document's case, `check` is `null` for an answer reviewed as a whole, about every
judged check of the suite, and `good` is `null` for an answer that still waits
for a person's verdict. Before, the first was always a string and the second
always a boolean
([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md)).

**Version 5 renames five keys, each to the one thing it holds.**
- `sent` is `asked` on each entry of `log --json`'s `rolls`: the one model a
  roll was asked for, where a sighting's and a span's `sent` hold every model
  the side sent;
- `artifacts` is `artifact_body` in the `disclosure` object of a run document,
  and the parameter of the same name moved with it:
  `Disclosure(artifact_body=True)`. What the flag lets through is an artifact's
  body, everything its record holds beyond the path: today the text and the
  text's digest, which never cross apart. A run document's `artifacts` is the
  artifacts themselves;
- `scope` is `reading` at the top of `explain --json`: which of the two
  documents was read, `comparison` or `run`, where each fact's `scope` is a
  check's, `case` or `run`;
- `runs` is `rows` on the MCP tool `list_runs`: the listing's rows, where `runs`
  on `log --json` is a count;
- `runs` is `sides` on `diff --json`: the two runs compared, `left` and `right`.

No document carries both an old name and its new one. `reported` on `log
--json`'s sightings and spans stays as version 4 named it; what moved is the
Python field behind it, `Sighting.answered` and `IdentitySpan.answered`, which
is `reported` too. `unpriced`, on `run --json` and `rejudge --json`, was
added under 4 and ships first under 5.

**Version 4 renames keys, and one concept has one name.** The value a
verdict's `score.name` holds is `assertion` in the run file, `compare --json`'s
`deltas`, `diff --json`'s `checks` and `explain --json`'s `facts`, and it went
by three other names. Each is `assertion` now:
- `name` on a verdict in the MCP tools `get_run` and `get_baseline`, and in each
  aggregate row of `list_runs`;
- `name` on each entry of `log --json`'s `spread`;
- `check` on each entry of `shape`, in `compare --json full` and in
  `explain --json`'s shape facts;
- `rule` on each entry of `compare --json full`'s `suite_deltas`.

And `answered` is `reported` on `log --json`'s sightings and spans, the verb
every sentence already used for an id the provider reported and nothing
attests. No document carries both an old name and its new one, and nothing
else in the contract's keys moved (#678). Two names stay as they are, because
they are not this concept: `name` on an `explain` setting fact, which holds a
rule's name, a configuration key or an artifact's path according to `kind`, and
`check` on a calibration band, which is the name the suite declared and may
differ from the verdict's `score.name`. The keys added under version 3 are
kept: `every_call_seen`, `every_cost_known` and `error_kind` shipped under it in
0.34.0, and `unpaired`, on `compare`, ships first under 4.

**Version 3 is the first bump for a change of meaning, and it leaves version 2
ambiguous** (#669). In 0.33.0, under `output_version: 2`, `noise_min`,
`noise_max` and `noise_samples` on a case row and `within_noise`, the count and
the boolean, changed what they mean: the floor became the baseline's score ±
`width · √2 · sd / √K`, and it applies only where a check declares a width
(ADR 0050). So version 2 means two things, and nothing in a document tells them
apart. `digline_version`, where a document carries one, names the digline that
wrote the run, not the one that produced the comparison: that is the digline
installed when `compare` ran, and no `--json` output records it. A consumer
holding a version-2 document can tell the two apart only by knowing which
digline it ran. That is a cost, and version 3 does not undo it. Version 3 itself
changes no key and no type.

**Version 2 is the first bump, and the first change that is not an added key.**
Every earlier addition was something a consumer could ignore while parsing the
same bytes it parsed before. This one rewrites bytes inside values you already
read: DEL (U+007F) and the C1 block (U+0080–U+009F) are written as their JSON
escape spelling — six ASCII characters where there used to be one — in every
string digline renders for a program, keys included. So a pipeline that pulled a
control character out of a provider-supplied string, such as a tool name or a
model id, now reads `\u009b` where it used to read the character itself. Nothing
else moves: no key added or removed, no number changed, and any text without
those two ranges is byte-identical.

The reason is that the same fact must not read differently at two front ends.
`digline-mcp` hands its documents to an SDK that serialises them itself, so
escaping the finished text — which is what the CLI used to do, invisibly to a
parser — could never cover it, and a tool name carrying U+009B reached an MCP
client raw. The only surface both front ends share is the value.

At version 1, `compare --json` carries `worse`, `unjudged`, `suspended`,
`config_changed`, `artifacts_changed`, `target_config_changed`,
`judge_config_changed`, `within_noise`, `counts`, `reasons_available`,
`sentence` and `exit_code`; `--json full` adds `deltas`, `target_config_deltas`,
`judge_config_deltas` and `shape`.

`exit_code` is the number the process exits with, in the object — the same
`0` / `1` / `2` a shell sees, computed by the one function that knows a
regression outranks an unjudged case. It is there because the same object is
returned by the MCP server's `compare` tool, which has no process to exit, and
a caller made to re-derive it from `worse` and `unjudged` would have to know a
precedence rule it should never have to think about. `digline diff --json` has
no such field and must not: neither side of a diff was approved by anybody, so
there is nothing to gate on. A golden key set in the tests fails the build when
the command prints a key the set does not list, so an addition is deliberate and
visible, not forbidden. It needs no bump: *added* keys leave a consumer working,
which is why these arrived without one. Each delta carries `within_noise`, `noise_min`,
`noise_max` and `noise_samples` beside its outcome, and `noise_width`, `noise_sd` and
`noise_judged`: the width the check declares, the standard deviation of the baseline's
judged samples, and those samples. From them the floor is
`noise_width · √2 · noise_sd / √noise_samples` either side of the baseline's score, and
the `√2` is not optional: what is judged is the movement between two means, whose
standard error is `√2` times one mean's (ADR 0050, decision 1 as amended 2026-10-21).
`null`, `null` and `[]` there mean the range an aggregate carries, or no floor at all.
`explain --json` carries the same three on each check, and `noise_source`: `reference`
for the floor a movement was judged against, `run` for the samples a run read alone
took, which is not a floor, and `""` where there is no interval: a movement judged
without a floor, or a check that took no samples.

Each delta also carries `before_interval`, and so does each check of `explain --json`,
under the same name: the range the reference's own samples spanned, as
`{"min", "max", "samples"}` — the shape `diff --json` writes an interval in — or
`null` where the reference holds no samples for the check, either because it took one
sample or because it has no verdict for it. On `explain --json` it is `null` as well
where the reference holds the same check twice on one case and their samples spanned
different ranges, because a check fact carries no order to pair them by. It is on a
flip too, where `noise_min`, `noise_max` and `noise_samples` stay absent: it is the
scale of the movement, **never** the floor it was judged against, and no verdict reads
it (ADR 0006 §6, noted 2026-10-24; #1). An added key, so `output_version` does not move.

**How often a check raises a false alarm** is on each delta and on each check of
`explain --json` too ([ADR 0090](adr/0090-what-a-checks-noise-floor-says-about-its-own-false-alarms.md)),
read from the reference's samples:

| Key | Value |
|---|---|
| `noise_false_worse` | the rate at which an unchanged check is reported worse, or `null` where none is stated |
| `noise_degrees_of_freedom` | the reference's judged samples less one |
| `noise_false_worse_bound` | the rate is an upper bound, because the tolerance is wider than the floor |
| `noise_replayed` | the reference's samples came from a replay, so the real rate is higher |
| `smallest_reported_drop`, `smallest_reported_drop_from` | the smallest drop reported, and whether the `tolerance` or the `floor` sets it |
| `smallest_reported_drop_flips_at` | the distance to the threshold, where that is nearer |
| `false_worse_reason` | why no rate is stated: `undeclared`, `fewer_than_two`, `binary` or `tied` |
| `false_worse_reference_sd`, `false_worse_run_sd` | the standard deviation of the judged samples in the reference and in this run. One check's two are too few samples to say which side is noisier: `run_noise`, below, says it for the run |

`expected_false_worse`, on `compare --json` and on `explain --json`, is the run's
count: `{count, of, bounded, replayed, run_noise}`.

**Whether the run was noisier than its reference** is `run_noise`. The rates and
the count assume it was not, so where it was they understate.

| Key | Value |
|---|---|
| `state` | `noisier`; `not_detected`, which does not say that the noise is the same; or `not_assessable` |
| `reason` | why it is `not_assessable`: `too_few_cases`, fewer than five could be read. `null` otherwise |
| `cases` | how many cases were read: those whose spread moved at all |
| `varied_only_in_run`, `varied_only_in_reference` | the checks whose samples varied on that side and were all equal on the other. A few of each happen by chance, so read the two together |
| `unequal_samples` | the checks left out because they were not judged the same number of times on the two sides. One unjudged sample is enough |

It reads the checks that declare a noise floor, one number per case, with a
signed-rank test across the cases. If the cases are independent, a run where
nothing changed reads `noisier` at most about 5 times in 100
([ADR 0090](adr/0090-what-a-checks-noise-floor-says-about-its-own-false-alarms.md) §4).
In Python it is `Comparison.expected_false_worse.noise`, a `RunNoise`. No exit
code reads it.

**No reading is made on a row about the judge**, a reviewed answer's or a
calibration case's: `AssertionDelta.false_worse` is `None` there, and on the wire
every key of the table is `null`, the two booleans `false`. Absent, not zero: the
rate is of being reported worse, and those rows are in no count of what got
worse.

Three more keys are added, so `output_version` does not move for them either.
Each line of `usage`, wherever an output carries one (`run --json`, and the MCP
tools `run`, `get_run` and `get_baseline`), carries
`every_call_seen` and `every_cost_known`, `true`, `false` or `null` where not
recorded ([`Run.usage`](#runusage-and-what-a-line-means); #563). Each case of
`get_run` and `get_baseline` carries `error_kind`: `raised` where the target or the mapper raised, `shape` where the
target returned something that is not a `Response`, and `null` where the case did
not error there or the run was written before schema 21 (#425). The sentence that
says what failed is the reason, which does not cross; the word does. `shape` is
the target's alone, because nothing checks what a mapper returns.

### The same fact in different documents

Two facts take a different form depending on the document that carries them.
Each form below is the one the code writes today.

- **`modules_unchecked`**, the modules the run found already loaded rather than
  read from source (ADR 0052):
  - **the run file:** a list of module names. The key is absent when the run did
    not record the fact, and `[]` when it recorded none (`digline.core.run`,
    the encoder of a `Run`).
  - **`compare --json`:** a count, `0` included, or `null` when the run did not
    record it (`digline.wire.compare`, from the headline).
  - **the MCP tools `get_run` and `get_baseline`:** the list, or `null`
    (`digline.wire.run`, `run_document`).
  - **`compare`'s terminal output:** one line per name
    (`digline.report.render`, `module_lines`).
  - **the HTML report:** a count in a sentence, and a sentence of its own when the
    run did not record it.
- **`promoted_at`**, when a reference was approved, where that was not
  recorded:
  - **a run file:** the key is absent (`digline.core.run`);
  - **the MCP tools `get_run` and `get_baseline`:** `""` (`digline.wire.run`);
  - **`log --json`:** `null` (`digline.wire.log`).

A verdict's check was a third, until `output_version` 4: it is `assertion` in
every document that carries a verdict now (#678). `runs` was a fourth, until
`output_version` 5: an integer on `log --json`, an object on `diff --json` and an
array on `list_runs`. It is a count of runs wherever it stands now, at the top of
`log --json` and in each entry of its `spans` and `spread`; `diff --json` names
its two runs `sides`, and `list_runs` its rows `rows`.

`get_run`, `get_baseline` and `list_runs` have no counterpart among the CLI's
`--json` outputs. [`mcp.md`](mcp.md#what-the-responses-are) has the table of
what each tool returns.

## Verdicts and comparison

`Verdict(score, threshold, status, reason, tolerance, *, assertion_id)` with
`status` in `"pass" | "fail" | "error" | "not_applicable"`. `passed` is
derived, and true for a `pass` alone. It is not possible
to build one that contradicts itself: a `status` disagreeing with
`score >= threshold` is refused. `assertion_id` is keyword-only and has no
default. An empty one is refused with `UnidentifiedVerdictError`, which is in
`REFUSALS`: it is what `compare()` pairs on, and one derived from the name would
pair verdicts that were never the same check. An assertion built on
`AssertionBase` passes its `identity` and never meets it.

`Verdict` and `Score` are frozen dataclasses. Beside the constructor's
arguments, a **`Verdict`** has three fields more:

- `judged`: `True` when a model placed the score on its scale, meaning the
  check's `KIND` is `judged`. The driver stamps it and an assertion never sets
  it. It is a copy of a declaration, not a measurement: no comparison, gate or
  exit code reads it, and it is outside `assertion_id` and `config_hash`.
- `origin`: who wrote the metadata keys, `"builtin"` or `"foreign"`, or `None`
  for *not recorded*, a verdict written before schema 22 or built by hand.
  `origin(assertion)` answers it, and the driver stamps it as it stamps
  `judged`, on every verdict and every aggregate, followed through `Repeated`.
  `builtin` means a class in `digline`'s own package that does not declare
  `FOREIGN_METADATA`. **It is about who wrote the metadata, not who wrote the
  class**: `FromAutoevals` is digline's class and `foreign`, because the keys
  it records are the scorer's. A projection reads it
  ([below](#the-projection)), and nothing compares on it (ADR 0034 §17.3).
- `check_type`: The type its check was declared
  with, the word a `suite.toml` builds it from (`"llm_rubric"`,
  `"contains"`, …, `CHECK_TYPES`), or `None` for *not recorded*: a verdict
  written before schema 25, built by hand, or from a check digline has no
  word for, a suite's own class or a plugin's. `check_type(assertion)`
  answers it, read through `Repeated`, and the driver stamps it beside
  `judged`. Outside `assertion_id` and `config_hash`, and a projection
  crosses it in clear as digline's vocabulary. The comparison of a re-judge
  with the run it was made from reads it, and never pairs two verdicts of one
  name whose types differ or are not recorded
  ([rejudge](rejudge.md#a-round-on-the-reviewed-answers-alone-reviewed);
  ADR 0067 §1 (d)).
- `recorded_pass`: `None`, except on a verdict read from a document that an
  earlier digline wrote as a `pass` and that is read as `not_applicable`
  ([below](#a-check-that-does-not-apply)). It is a `RecordedPass`, with the
  two fields of the pass that a `not_applicable` verdict cannot hold:
  `samples`, how many, and `sample_means`. Writing the verdict back writes the
  pass it was read from, byte for byte. Nothing compares on it.

A verdict's **`Score`**, `verdict.score`, carries:

- `name`: the check's name, never empty. It is what a table of results heads
  a column with. On a projected run it is a token.
- `score`: the number, between 0 and 1, or `None` when there is no score. A
  `None` is never a pass: the verdict that carries it is `error` or
  `not_applicable`.
- `metadata`: what the assertion measured
  ([the keys sampling adds](#what-the-numbers-mean)).
- `samples`, `sample_min` and `sample_max`: the per-sample scores and the
  interval they span, empty and `None` with one sample
  ([the interval](#the-interval-and-the-noise-floor)).
- `sample_means`: `True` when each of `samples` is itself a mean of
  judgements, as when a sampled suite runs a `Repeated` check. Never declared:
  the fold stamps it, and only together with `samples`.
- `errored_at` and `not_applicable_at`: the samples the scores leave out,
  counted from 0, because they could not be judged or because the check did not
  apply to them. Empty with one sample.

### A check that does not apply

A check may answer that it **does not apply** to a case: it read everything it
needs and found nothing its rule is about. Its status is `not_applicable`, with
no score and a mandatory reason. It did not pass and it did not fail, and it is
not an `error`: nothing went wrong. Of the checks digline ships, `EachStep`
says it. A check of yours says it with
[`_not_applicable(reason)`](#custom-assertions). From 1.11.0
([ADR 0092](adr/0092-not-applicable-a-third-outcome.md)).

- **An aggregate leaves the case out**, under `not_applicable_excluded`. Where
  the check applied to no case at all, the aggregate is `not_applicable` too
  and moves no exit code. Where it had no case to count and one of them could
  not be judged, or has no label, it is the `error` it always was.
- **In a case sampled several times** the verdict is judged on the samples the
  check applied to. `applied_samples` in the metadata says how many they were,
  beside `samples`, and so does the reason. Where it applied to none the
  verdict is `not_applicable`, or an `error` if one of them errored.
- **A run in which nothing applied exits 2**, and `promote` refuses it: it
  judged nothing.
- **On a reviewed answer** it neither agrees with the person nor contradicts
  them.

`compare` never reads it as a movement:

| Reference | Run | `outcome` | Exit |
|---|---|---|---|
| `pass` | `not_applicable` | `unchanged`, and the headline names the check that stopped applying | 0 |
| `fail` | `not_applicable` | `unchanged`, never `improved`, and the headline says it failed in the reference | 0 |
| `not_applicable` | `pass` | `unchanged`, and the headline names the check that started applying | 0 |
| `not_applicable` | `fail` | `regressed` | 1 |
| `not_applicable` | `not_applicable` | `unchanged` | 0 |

An `error` on either side is `errored`, as always. An aggregate that is
`not_applicable` on one side alone is `not_compared`. In Python the two facts
are `AssertionDelta.stopped_applying` and `started_applying`, and
`Comparison.rules_stopped_applying` and `rules_started_applying` list the rows.
`--json` carries them under the same names.

**A run written before 1.11** recorded an `EachStep` that applied to no step as
a `pass` with `steps_checked: 0`. It is read as `not_applicable`, and
`digline migrate` rewrites nothing of it. So a `PassRate` over the check can
change value with no change in the system, and the comparison says how many
cases the older figure had counted as passed.

`compare(run, baseline) -> Comparison` returns one `AssertionDelta` per verdict,
with outcome `regressed`, `improved`, `unchanged`, `new`, `missing`, `errored`
or `not_compared`, plus one `ConfigDelta` per configuration parameter on either side — `field`,
`outcome`, `before`, `after` — under `target_config_deltas` and
`judge_config_deltas`. A parameter withheld at a boundary, and every parameter
on a baseline that predates ADR 0005, reports `unknown`: neither is a change, so
a baseline promoted last month keeps comparing without being promoted again.
The rules apply in this order: presence on one side only, then error, then a
change of outcome (**regardless of the tolerance**), then the declared
tolerance, then the noise floor, where the check declares one — see
[the interval](#the-interval-and-the-noise-floor). The last two both produce
`unchanged`, and `within_noise` on the delta says which one spoke.

**`not_compared`** is the outcome of a delta whose two sides counted
different cases, where `denominator_moved` is true: a run-level score over a
moved count, in either direction, and a flip from `fail` to `pass` over one.
Before 1.6.0, such a delta read `regressed` or
`improved`, where its arithmetic pointed, and `Comparison.counts` counted it
under no word. Now `counts` counts it under `not_compared`, so the counts add
up to the deltas about the system (a calibration case's and a reviewed
answer's are left out of `counts`, as before), and `comparison.of("not_compared")` selects them, as
`of` selects any word. Which way the score moved is still in `delta`.
Nothing exits differently: `worse` reads `regressed` alone, as before, and a
canary over a moved denominator has still moved. A flip from `pass` to `fail`
is never `not_compared`: it fails against its own threshold and stays
`regressed`. A program that matches on `Outcome` meets a seventh word, and
`OUTPUT_VERSION` moved to 7 for it
([ADR 0012](adr/0012-the-reading.md) §3, as amended 2026-12-07).

**From 1.7.0 such a delta is compared on the cases both runs judged**, where
both documents record what that needs: each case's `label` and `group` on
`CaseResult`, and the identity of the check each aggregate counted as
`Verdict.over`, all three written from schema 26 on. For the five aggregates
digline ships, `compare` recounts each side on the cases it shares with the
other and judged, through each class's own formula, and puts the result on
the delta as `common`, a `Common(cases, score_now, score_before)`. That figure
decides `outcome` as any delta's score does: a flip on each side's threshold,
then the tolerance, then the sign. So a drop there reads `regressed` and
exits 1. A flip from `pass` to `fail` over the whole runs still reads
`regressed`, with `common` beside it. `causes`, a `Causes(added, removed,
errored_now, errored_before, …)`, says what moved the count, on every aggregate
whose count moved. From 1.11.0 it holds `not_applicable_now` and
`not_applicable_before` too, the cases the check did not apply to, and
`unapplied_now` and `unapplied_before`, those among them that an older figure
counted as passed. Where nothing was recounted, `uncounted` says why:
`unlabelled_reference` or `unlabelled_run` for a document written before 26,
and `own` for an aggregate of the suite's own, which is said and never
recomputed. The delta then reads `not_compared`, as in 1.6.
`AssertionDelta.incomparable` is true on those alone, and
`Comparison.incomparable` lists them. `OUTPUT_VERSION` moved to 8 for it, and
`compare --json` and `explain --json` carry `common`
([ADR 0078](adr/0078-the-aggregate-over-the-cases-both-runs-judged.md)).

### Boundaries

**Every limit in digline is compared at `FLOAT_PRECISION`, and every limit is
inclusive.** One rule, no exceptions — a value sitting exactly on a limit is on
the passing side of it, and the comparison reads the numbers as the document
stores them, never the residue underneath.

What that means at each limit:

- **the threshold**, per case, per aggregate, per group and per sample, is
  `score >= threshold`: a score exactly equal to the threshold **passes**;
- **the declared tolerance**, on a delta, is `abs(delta) <= tolerance`: a
  movement exactly equal to the tolerance is **`unchanged`** (and `same` under
  `diff`);
- **the noise floor**, where a check declares one, is `low <= score <= high`,
  with `low` and `high` the baseline's score minus and plus
  `width · √2 · sd / √K`, both `sd` and the two endpoints at storage precision
  (for an aggregate, its samples' `sample_min` and `sample_max`): a score
  exactly on either end is **within noise**, so `unchanged` with `within_noise`
  set;
- **a budget** is `measured <= cap`: a cost or a latency exactly at its ceiling
  is **within budget**, and scores exactly `0.5`;
- **`min_agreement`** is `agreement >= min_agreement`: samples that agree
  exactly as much as you asked for **agree**.

Because the rule reads the stored numbers, it is decidable from the document in
front of you. A delta of `0.047619` against a tolerance of `0.047619` is
`unchanged`, and stays `unchanged` whether or not either run has been through
the disk — the arithmetic underneath cannot answer differently from the six
decimals you can see.

The live example is one run of the public `brief` fixtures, pinned at
[`c9d86ff`](https://github.com/digline/brief/blob/c9d86ff22d68d3df458fa0da81348ec962d16aa7/fixtures/README.md):
the baseline's `precision`, re-evaluated at sample index 1, scores exactly
`0.600000` against a threshold of `0.600000` and passes.

`digline.core` exports the rule, so an assertion of your own compares the way
the built-in ones do:

```python
from digline.core import meets, within, at_precision, STORAGE_STEP

meets(0.7, 0.7)  # True  — a score meeting its threshold
within(0.047619, 0.047619)  # True  — a delta within its tolerance
at_precision(1 / 3)  # 0.333333
STORAGE_STEP  # 1e-06, one unit at storage precision
```

Why it is stated once rather than at each call site, and what it cost to adopt,
is [ADR 0009](adr/0009-boundary-semantics.md).

#### Writing an agreement

`min_agreement` accepts `"2/3"` and `0.666667` alike, and both now reach the
same verdict. **Write the string.** An agreement is a count of samples over a
count of samples; `"2/3"` says that, and `0.666667` is a rendering of it that a
reader has to decode. The string form is also the one that cannot be spelled
wrong: a float that no `k/n` can produce is refused, and with three samples
`0.666666` is one such value.

## Redaction

`Disclosure(score_metadata, run_metadata)` declares **in the suite's code** the
metadata keys that may cross a boundary beyond the default.

The two halves follow different rules on purpose: from `Score.metadata`, written
only by assertions, numbers and booleans pass on their own merit; from
`Run.metadata`, which an integration annotated from production, **nothing
passes**, numbers included. `0.01` written by `CostBudget` is a measurement;
`1499.00` copied from a request is a customer's data dressed up as one.

`redact(run, disclosure)` returns the run without its payload — `reason` and
suspension reasons disappear, the verdicts remain. It is a function on the value
and not a serializer option, so no future transport can forget about it.

`Disclosure(artifact_body=True)` lets the declared files travel; the default keeps
them, digest and all.
A declared file outside the perimeter is refused when the run is made; one under
`.digline` or `.git` is refused by the command that would let it cross. Neither is
dropped in silence.
There is deliberately **no** member for `base_url`: a
model id and a temperature are measurements and always travel, while an endpoint
host is topology and is always withheld, appearing in the document as
`"withheld": ["base_url"]` and in a comparison as `unknown` — one special field,
one existing rule, no switch to forget (ADR 0005 §2).

## The projection

When the end company keeps the store, the reference a software house commits
is a **projection** of it: the promoted run, redacted, with every name
replaced by a token ([ADR 0034](adr/0034-the-store-outside-and-the-reference-that-names-nothing.md)).
It is produced **inside the process that owns the name table**, which is not
digline's ([ADR 0036](adr/0036-the-name-table-and-the-process-that-owns-it.md)
§7), so this is the part of digline that process calls:

```python
from digline.core import Minter, TokenKind, project, run_to_json
from digline.host import promote, utc_now_iso


def mint(
    kind: TokenKind, text: str
) -> str: ...  # look (kind, text) up in the table; mint a token if it is absent


reference = promote(
    store, loaded, key, target=None, replacing=replacing, promoted_at=utc_now_iso()
)
document = run_to_json(project(reference, mint))
```

**`project(run, mint)`** returns a `Run` with `projected` and `redacted` both
set. It writes nothing, commits nothing, and does not know where the document
goes. It starts from the reference a promotion returns, never from a
comparison (ADR 0034 §2).

**`Minter`** is `Callable[[TokenKind, str], str]`: the token for a name,
minted if the table has none. digline never mints, stores or resolves a
token. A token is 22 characters of url-safe base64, 128 random bits from
`secrets` (ADR 0036 §5), and the minter is keyed by kind *and* text, so equal
text in two kinds gets two tokens.

**`TokenKind`** names what each token stands for: `case_id`, `group`,
`verdict_name`, `calibration_check`, `artifact_path`, `target_config_key`,
`target_config_value`, `judge_config_key`, `judge_config_value`,
`judge_identity`, `module_name`, the application modules a check could not
reach (`Run.modules_unchecked`, #712), and `metadata_key`, a foreign verdict's
own metadata keys (#711). The group inside `family[group=…]` is tokenised
apart from the family, so the name still parses. Numbers stay as they are:
ADR 0034 §4 has not decided them.

**Two provenances decide what else crosses**, both recorded in the document
since schema 22, because a projection receives a document and not a suite
(ADR 0034 §17):

- **A configuration key** crosses in clear where the configuration records it
  in `named` and it is in **`NAMED_CONFIG_KEYS`**, digline's closed vocabulary:
  `CONTRACT_FIELDS`, `OBSERVED_FIELDS`, `PERIMETER_FIELDS`,
  `ENDPOINT_PERIMETER_FIELDS`, `pricing` and `JUDGE_PROMPT_DIGESTS`. Every other
  key is a token, in `values` and in `withheld`, and every string value is a
  token either way. So
  `base_url` and `resolved_model` are named in clear as withheld, and a key a
  hand-written target chose is a token. The driver records `named`; a
  configuration that records none, written before schema 22, is all tokens.
- **A verdict's metadata** follows its `origin`. A builtin verdict's keys and
  values cross in clear. A foreign or unrecorded one's keys become
  `metadata_key` tokens and its values `{"withheld": true}`. The keys the
  driver writes, **`DRIVER_METADATA_KEYS`** (the `misnamed` and
  `unreconciled` markers and what sampling records), cross in clear with their
  values on every verdict, so `compare`, `misnamed()` and `unreconciled()`
  read a projected foreign verdict as they read a builtin one. A list value,
  such as `scores`, never reaches a projection at all: `redact()` keeps a
  metadata value only when it is a number or a boolean.

**An unrecorded provenance is never read as digline's.** `None` on either
field tokenises, and `_check_projected` refuses a projected document that
carries a configuration key in clear outside `named` and the vocabulary, or a
foreign verdict's own key in clear.

**The order is part of what it is.** `project` redacts first, with no
`Disclosure`, and only then replaces names. The perimeter fields — `base_url`,
`fingerprint`, and `resolved_model` wherever `base_url` names an endpoint —
are withheld while their keys are still text. The other order would carry them
across under tokens, and nothing on the projected document could see it.

**`ProjectionRefusedError`**, in `REFUSALS`, is raised for:

- a run that is already projected;
- a run that is not a promoted reference: recorded answers still on it, or
  no `promoted_at` where the document names its writer, a `digline_version`.
  **This reads what the document says**; a `Run` built by hand with a stamp
  and no answers passes. A document that names no writer was written before
  promotions were stamped, at schema 9 or earlier, and is projected with no
  `promoted_at`: its promotion time was not recorded
  ([ADR 0084](adr/0084-not-recorded-and-declared-empty.md) §1);
- an answer from `mint` without a token's form, one name given two tokens, or
  two names given one token, within one call. **The first is a check of form**:
  a minter that echoed a 22-character name back would pass it;
- an identity on the target side, which no kind covers;
- a verdict whose `assertion_id` is not a digest. The `Assertion` protocol
  lets `identity` be any string, and one written by hand as readable text
  would cross the projection in clear. The refusal says to derive it with
  `dataclass_identity`, which is what `AssertionBase` does.

### A page, not a commit: `project_served`

**`project_served(run, mint)`** projects a run for a page served at the data
owner's side, **promoted or not**
([ADR 0038](adr/0038-the-projection-of-a-run-nobody-promoted.md)). It is the
same projection, made the same way, without the two refusals that belong to
the committed file: a run nobody promoted is projected, and recorded answers
become withheld placeholders, so their count crosses. Promotion's refusals are
not applied either, because an errored, replayed or unreconciled run is what a
reviewer most needs to see.

```python
from digline.core import project, project_served

shown = project_served(store.read_run(ref), mint)  # a page
reference = project(store.read_baseline(tenant, suite), mint)  # a commit
```

- **`project` is `project_served` with those two refusals in front.** For a
  reference, both return the same document.
- **It refuses everything else `project` refuses**: a run already projected, a
  target-side identity, a readable `assertion_id`, and a minter that answers
  wrong.
- **What tells its document from a projected reference** is what the document
  says: a reference carries `promoted_at` and no answer. `read_baseline`
  refuses the other where a reference belongs, as `NotAReferenceError`.
- **Through one table, a served run and a projected reference pair case by
  case**, so `compare()` holds the two projections against each other and
  finds a regression. Two tables do not, and nothing detects it (below).

**`Run.projected` is verified, not believed**, like `redacted`. A run that
declares it is refused unless it is redacted, every name listed above is a
token, every artifact is withheld, the run carries no metadata, and no verdict
carries string metadata. The strings it leaves in clear, because digline
writes them, are checked for their form: a verdict's and a band's
`assertion_id` and `config_hash` are digests, `digline_version` a version,
`rejudged_from` a run key, `created_at`, `promoted_at` and `resumed_at`
times, and a case's `error_kind` one of `raised` and `shape`. The keys of a verdict's metadata are not checked:
they are in none of ADR 0034 §4's classes yet. **The refusal of run metadata
decides nothing about numbers.** Redaction with no `Disclosure` already removed
every entry, numbers included, so a projection never has any. ADR 0034 §4
still leaves numbers undecided everywhere else.

`rejudged_only` and `answers` are digline's words and cross in clear.

**`compare()` refuses a pair whose `projected` differs**, as
**`DifferentRegimesError`**, in `REFUSALS`, the way it refuses two tenants. A
projected document names its cases by token and the other side names them by
text, so no case would meet its counterpart. Every one would read as `new`
plus `missing`, which exits 0, and a regression against the projected
reference would read as *Nothing got worse*. **This does not close the same
failure between two projections minted from different tables.** Both declare
`projected`, and nothing in a document says which table minted it. That is an
open question of ADR 0036.

### The committed file: `run_to_json` and `run_from_json`

`project` returns a `Run`, and `resolve_tokens` takes one. Between them is the
file the software house commits. These two functions are the way across: the
one writes a projection to that file, the other reads the file back (#322).

- **`run_to_json(run)`** returns the document as text: sorted keys, floats at
  `FLOAT_PRECISION`, a trailing newline. Two equal runs give the same bytes, so
  a projection made twice through one table diffs clean in a pull request. A
  projection is already redacted, and it is written with the defaults. The two
  keyword arguments, `redacted` and `disclosure`, redact a run in clear on the
  way out, as `redact` does.
- **`run_from_json(text)`** returns the `Run` the document describes. The
  document is checked while the `Run` is built, so **`projected` is verified,
  not believed**: a document that declares it and leaves a name in clear is
  refused, with every other check listed above.
- **A document this version cannot read is refused** as
  `DocumentRefusedError`, in `REFUSALS`. That covers text that is not JSON, a
  `schema_version` other than this release's, and a document that is not a run.
  Its `declared_schema` is the schema the document declares, where that is why:
  lower than this release's asks for a migration, higher for a newer digline. It
  is `None` for every other reason, a document that declares no schema among
  them: the file is damaged, and nothing migrates it.

Parsing the file with code of your own skips those checks, which is why these
two functions are on this page. They are the same functions the store reads
and writes every run with.

## The resolver

The mirror of the projection. `project` is handed a minter and turns names
into tokens; **`resolve_tokens(run, lookup)`** is handed a lookup and turns
them back ([ADR 0036](adr/0036-the-name-table-and-the-process-that-owns-it.md)
§2, §3, §8). It is called by the process that owns the table. digline itself
never calls it, because it never holds the table.

```python
from digline.core import resolve_tokens, run_from_json

reference = run_from_json(committed_file.read_text(encoding="utf-8"))
readable = resolve_tokens(reference, table.lookup)  # table: the owner's
```

**`Lookup`** is `Callable[[str], NameRow | None]`: the row a token names, or
`None`. **`NameRow`** is structural: anything with a `token`, a `kind` and a
`text`, each a string, is one. digline builds no row, and the owner's row type
needs no import to satisfy it. The kind is a plain `str`, compared for
equality with the kind of the place the token sits in.

**What it returns** is a `Run` whose names are text again: `projected` is
false and `redacted` stays true, because the reasons were removed before the
names were and do not come back. With every row present, the result is the
reference as `redact(reference, NOTHING_EXTRA)` writes it. A test holds that.

**A token with no row stays where it is**, as the token: an erased case id is
read as its token, and an erased group leaves `family[group=<token>]`,
still parseable. Token by token, *erased*, *never minted here* and *the wrong
table* all read the same.

**Refused**, each in `REFUSALS`:

- **`NothingResolvedError`**: the document carries tokens and none has a
  row. That is the wrong table, because a token has no row in any other. A
  document with **no** token is read. A legitimate document whose every row
  was erased is refused too: that fails loud, which is the direction chosen.
- **`WrongKindError`**: a row minted under another kind than its place's.
  Which place carries which kind is the same map the projection writes by.
- **`WrongRowError`**: the lookup answered with the row of another token, or
  with something that is not a row.
- **`UnresolvedConfigError`**: a configuration key, string value or judge
  identity has no row. The other kinds stay in place when unresolved. A
  configuration cannot, because its checks read `provider` and `model` by
  their text, so half of one names no system.
- **`NotProjectedError`**: the run is not projected, so there is nothing to
  resolve.
- **`DuplicateNameError`**: two tokens of one kind resolve to the same text.
  The table gives one name two rows, and the run would read two things as
  one, such as two cases with one id. It is the mirror of the projection's
  refusal of one name given two tokens. Equal text in two kinds is two names,
  and is read.
- **`IncoherentRowsError`**: every row resolved, and the run they rebuild
  refuses what they say together. Examples are a judge identity that is not
  its `provider/model`, a perimeter key read back in clear, or an empty model.
  Without it, that was the rebuilt `Run`'s own bare `ValueError`, which no
  front end translates.

## A complete example

It really runs: `examples/quickstart/` holds `app.py` — the application under
test, with `reply(question_id)` and `render_prompt(question_id)` — and this file.
A test in `tests/test_examples.py` executes it on every build and checks that it
is identical to the one below, so the documentation cannot drift from the code.

```python
"""A complete, working suite.

Run it from this directory:

    digline run     --suite suite.py
    digline promote --suite suite.py --run latest --replacing none
    digline compare --suite suite.py --run latest
    digline report  --suite suite.py --run latest --locale it --out report.html
"""

from __future__ import annotations

import app  # the application under test, sitting next to this file
from digline.core import (
    Contains,
    CostBudget,
    JudgeReply,
    LatencyBudget,
    LlmRubric,
    Regex,
)
from digline.run import Case, Response, Suite


def judge(prompt: str) -> JudgeReply:
    """Stand-in for a real model call.

    digline composes `prompt` from the rubric, the question and the answer,
    and asks for two things back: a score in [0, 1] and a reason. Replace the
    body with your own call; the protocol is all that is required.

    Note it is a plain function. That is why a suite is Python and not YAML.
    """
    concise = len(prompt.split()) <= 90
    signed = "Northwind Support" in prompt
    score = 0.4 + 0.3 * signed + 0.3 * concise
    return JudgeReply(
        score=score,
        reason=f"signed={signed}, concise={concise}",
    )


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="support",
    assertions=[
        # Every assertion runs on every case, so each one states something that
        # must hold for all of them.
        Contains(needle="Northwind Support"),
        Regex(pattern=r"^[A-Z]"),
        LlmRubric(
            rubric="Does the reply answer the question in at most three sentences?",
            judge=judge,
            threshold=0.7,
            # Mandatory and without a default: a judge is not reproducible, and
            # an implicit tolerance over a noisy value is a green light nobody
            # decided to give.
            tolerance=0.05,
        ),
        CostBudget(max_usd=0.02, tolerance=0.05),
        LatencyBudget(max_ms=800.0, tolerance=0.10),
    ],
    cases=[
        Case(id="where-is-my-order"),
        Case(id="how-do-i-return"),
        Case(id="is-it-waterproof"),
        # Set aside with a stated reason, which the report shows. The driver
        # does not run it; the run still records that coverage is smaller.
        Case(id="refund-status", suspended="the refund API is down, ticket 412"),
    ],
)


def target(case: Case) -> Response:
    """Called once per case. It calls the application and reports what it cost."""
    result = app.reply(case.id)
    return Response(
        output=result.text,
        input=app.render_prompt(case.id),
        cost_usd=result.cost_usd,
        latency_ms=result.latency_ms,
    )
```

The cycle that follows is in the [README](../README.md).
