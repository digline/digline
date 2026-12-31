# Changelog

Each release tells its story here — what changed, what it means for a reader
upgrading, and what deliberately did not move. The reasoning lives in
[`docs/adr/`](docs/adr/); this says what to expect. For the one-line version,
read the [release titles](https://github.com/digline/digline/releases) — the
notes under them are this file, verbatim.

## 1.12.0 — 2026-12-31

digline **1.12.0**. **A minor, because calls that worked are refused**: a result
handed back through `done` with nothing that says what it was judged under, a
resume over cases digline cannot tell apart, and a run against a reference it
cannot read. No public name is removed or renamed. **`SCHEMA_VERSION` stays 27,
the journal's format 5 and `OUTPUT_VERSION` 9**, so there is nothing to migrate
and nothing changes for a program that reads `--json`. This tag publishes digline
alone, and the image. Every plugin's cap, `<2`, admits it.

### Fixed

- **`digline run --resume` could keep a pass a new run does not give** (#1281).
  The digest that says the cases are the same ones rounded numbers to six
  decimals and wrote a `date` or a `Decimal` as the name of its type. So a run
  killed after a case, that case's number moved from `0.5000001` to
  `0.4999999`, or its `Decimal` to any other, was resumed, and the verdict of
  the old case went into the run. Outside git, and in a tree that already had a
  change, nothing refused it; in a clean repository the commit did. The digest
  is now exact. It lives in the journal alone: no stored document, check
  identity or `config_hash` moves
  ([ADR 0017](docs/adr/0017-the-journal-and-the-resumed-run.md) §6.1). Since
  0.11.0.
- **`digline migrate` stopped at a document that nests its values too deep**, and
  left the ones after it where they were. It is now named among the refused, and
  the others move.
- **`execute(done=...)` could keep a pass a new run does not give** (#1281). It
  paired a kept result with a case by its id and with a check by its identity,
  and neither moves with a case's data, a threshold, `min_agreement` or a model.
  It now asks for the evidence of the run the results come from, below. Since
  0.11.0.
- **A resumed run lost what `--meta` had given it**, except the series. A run
  launched with `--meta prompt=v7`, killed, and finished by `--resume` was
  written without `prompt`. The journal now keeps the run's metadata and the
  resume writes it; a value named again on the resume is the one kept. A program
  that calls `measure()` has the same. Since 0.11.0.
- **A document that declares no `schema_version`, `{}` among them, was read as one
  at schema 0**, and the refusal said to run `digline migrate`, which refuses it
  too. It is now refused as damaged, `DocumentRefusedError.declared_schema` is
  `None`, and a listing counts it as unreadable and no longer as skipped for its
  schema.
- **`digline promote` said a case could not be judged where its checks did not
  apply**, and told its reader to fix the case. It now says that no check applied.
  What it refuses has not moved.
- **`digline run` spent against a reference it could not read.** A reference that
  is not JSON, declares no schema, or names another tenant or suite was found by
  `compare`, after the calls were paid for. `run`, `run --check` and `rejudge` now
  refuse before the first call, with exit `64`, name the file and say what to do.
- **`digline run --accepting-baseline-schema` named `digline migrate` as the next
  command for a reference newer than the digline that ran**, and `migrate` moves
  no document backwards. It now names `digline list`, which shows the run, and
  says that comparing it with that reference needs a newer digline.

### Added

- **`RunKeys.advice()`** says what to do about the runs `run_keys` skipped for
  their schema: migrate the store, or upgrade digline.
- **`Unfinished.created_at`** is said for a journal of another format too, one
  1.10 wrote among them. `Pending.created_at` carries it.
- **`JudgedUnder`** in `digline.core`: what a run's results were judged under, the
  facts a resume compares. `on_case` receives it as `CaseProgress.judged_under`, and
  `execute()` takes it back as `judged_under`
  ([ADR 0017](docs/adr/0017-the-journal-and-the-resumed-run.md) §4.1).
- **`migrate_suite()`** in `digline.store` brings a suite's runs and reference to
  the current schema from its tenant and its name, with `dry_run`. It imports no
  suite, so a program that hosts digline no longer starts `digline migrate` as a
  child process. The command calls it.
- **`MigrationReport.absent`** says that no document is stored for the tenant and
  the suite asked for, and `ok` is then false. `digline migrate` says it in a
  sentence, and still exits `0`.

### The image

- **The base moves to the `python:3.12-slim` of 2026-12-19**, and the image no
  longer updates packages on top of it. The eight Debian packages the 1.11.0
  image asked Debian's security repository for, `libc6`, `libc-bin`,
  `libssl3t64`, `openssl`, `openssl-provider-legacy`, `libzstd1`, `login.defs`
  and `passwd`, now come with the base, at the versions 1.11.0 asked for at least.

### Upgrading from 1.11

- **Nothing to migrate.** Stored runs and references stay as they are.
- **A run interrupted under 1.11 is finished with 1.11**, or started again.
- **`digline run` and `digline rejudge` stop before the first call if the
  reference is damaged or belongs to another suite.** The exit code is `64`. Put
  the file back as your repository has it. Only the person who promotes should
  decide to start without one.
- **If your program passes `done` to `execute()`, it must pass `judged_under`
  too.** digline gives you that value in `on_case`: save it next to each result
  and hand it back. Pass `artifacts` and `git_commit` in both runs. Results saved
  with an older digline must be judged again, once. Keep the value only where the
  cases may be kept: one part of it is computed from them.
- **A run cannot be resumed if a case holds an object digline cannot write
  down**, such as a function. The message names the case and the field. Put text,
  a number, a date or a dataclass there instead. If a check reads an attribute
  that is not a field of your dataclass, make it a field: a change there is not
  noticed.
- **Give `measure()` the same `artifacts` and `pinned` you gave `prepare()`**
  when you resume a run.
- **A document with no `schema_version` is now counted as unreadable**, and no
  longer as one to migrate.
- **`digline migrate` says *no document is stored for suite …* where it said
  *nothing stored for suite …*.** It still exits `0`.

### Seen working in a browser — not owed

- **None of the three walkthroughs was owed for 1.12.0, and none ran.** Since
  1.11.0 no file of `digline view` moved: not `cli/view.py`, not
  `cli/recorder_pages.py`, not one file of `report/`, and not `host/launch.py`.
  So nothing changed in the launch key, the hand-over or the promote form of
  `--allow-promote`, in the key, the forms, the lines under the buttons or the
  script that keeps them equal to the form of `--allow-record`, or in the launch
  form, the count, the ceiling, the state page at `/run` or the proposal's page
  of `--allow-run`. What a person can meet moved in what a refusal says:
  `promote`'s sentence for a run in which no check applied, and a launch from the
  page against a reference digline cannot read, which is refused before it calls
  anything.

## 1.11.0 — 2026-12-21

digline **1.11.0**. **`SCHEMA_VERSION` moves from 26 to 27 and the journal's
format from 4 to 5**, the schema train of
[ADR 0085](docs/adr/0085-schema-train-27.md). Run `digline migrate` on every
stored run and reference: it writes the version and nothing else, so a migrated
run reads as it did. Until it has run, digline refuses an older document and
names the command. A run interrupted under 1.10 is finished by 1.10 or started
again: a journal is a work file and nothing migrates it.

**`OUTPUT_VERSION` moves from 8 to 9**, for the outcome below. No key is
renamed or removed; what changes is what some of them hold, listed in
[`docs/api.md`](docs/api.md) under *What `--json` promises*.

### Security

- **digline wrote through a link planted beside a file it replaces**
  (advisory [GHSA-x4wm-c7hq-9f42](https://github.com/digline/digline/security/advisories/GHSA-x4wm-c7hq-9f42)). Several writers
  replaced a file by writing a temporary file beside it, named after the
  writing process's id, and renaming it into place, and the temporary was
  opened in a way that follows a symbolic link. Whoever could place a link at
  that name made digline overwrite the file the link names with digline's own
  content. The correction is *Sturdier writes and reads*, under *Fixed*.
  Affected from **1.1.0**; low.

### Added

- **A check can say it does not apply to a case: `not_applicable`.** It read
  everything and found nothing its rule is about, so it neither passed nor
  failed. It has no score and a mandatory reason. An aggregate leaves the case
  out and says how many, `compare` never reads it as a movement and names the
  checks that stopped or started applying, and a run in which nothing applied
  exits 2. A check of your own says it with `self._not_applicable(reason)`
  ([ADR 0092](docs/adr/0092-not-applicable-a-third-outcome.md)).
- **A run says who reported each configuration, and whether an application's was
  reviewed.** `reported` on the target's and the judge's configuration tells a
  declaration that was empty from a plain function that has none to make, and
  from a suite with no judge. Where an `HttpTarget` reads the configuration from
  the answer, `reviewed` holds the keys `expect_config` declared, and `digline
  log` and the report say *reported by the application, not reviewed* where it
  declared none. No figure, comparison or exit code moves. A run written before
  1.11 recorded neither, and nothing says *not reviewed* of it
  ([ADR 0084](docs/adr/0084-not-recorded-and-declared-empty.md) §3, §4).
- **`digline rejudge --from-suite NAME` judges the answers another suite
  recorded.** Two suites over the same cases and the same target pay the target
  once. digline compares the configuration and the files both sides recorded,
  refuses a difference, and says what it could not check. The run says which
  suite its answers came from, and so do `compare`, `explain`, `log`, `where`,
  the report and the pages
  ([rejudge](docs/rejudge.md), [ADR 0083](docs/adr/0083-rejudging-another-suites-recorded-answers.md)).
- **A target can say that it reads captured answers back**:
  `replays_captured(fn)` around a function, or `answers = "captured"` on a
  class. The run records it, can be promoted, and `run`, `compare`, `explain`
  and the report say that it measures the checks and the judge, not the system.
  A suite no case of which asks a target says the same, with nothing to declare
  ([ADR 0089](docs/adr/0089-a-target-that-declares-it-replays-captured-answers.md)).
- **`measured_the_system(run)`** in `digline.core`, for a tool that reads runs:
  whether this one asked the system, and what says that it did not
  ([api](docs/api.md#whether-a-run-measured-the-system)).
- **A run records how long it took and how long its judges took**, by phase on
  the run and on each case, whatever the suite records. A reference keeps them.
  `compare` prints both sides, so *the system got slower* and *the judge got
  slower* are two lines; `explain` and the report have the sections, and
  `--json` carries `duration` and `judge_time`. No exit code reads a time
  ([api](docs/api.md#how-long-a-run-took-duration-and-judge_time),
  [ADR 0088](docs/adr/0088-the-judges-time-and-a-runs-duration.md)).
- **A resumed run says that it was resumed**: `resumed_at` holds when each leg
  after the first began, and a leg that was killed before it could write its time
  makes the run's *at least*.
- **`LearnsConfig`**: a target of your own that learns its `config` from the
  application's answers says so, and which keys it held them to.
- **A proposal's numbers, changed and measured from the page.** Under
  `digline view --allow-run`, the *Proposal* page writes a check's threshold,
  tolerance and limits into `suite.proposed.toml`, and nothing else in it, and
  measures the checks you choose with the suite's target and judge. The run is
  a partial measurement that says so, `partial.proposal`, and `promote` and
  `compare` refuse it
  ([ADR 0081](docs/adr/0081-launch-and-a-proposals-numbers-changed-from-the-page.md),
  Part B).

### Changed

- **A series' sum, and its ceiling, count a run that did not finish** (#1208),
  on the cases its journal holds, the judges' calls among them. A run stopped by
  `--max-cost` was in no sum, so a series could pass its ceiling with nothing
  saying so. **A series that did not reach its ceiling under 1.10 may reach it
  now.** A resume that names no series stays in the one its run started in. In
  `--json`, `usd` holds the new sum, and `unfinished_counted` and
  `unfinished_unread` say what is in it and what is not. A journal written by
  1.10 names no series: it is in no sum, and every sentence says so.
- **`compare` exits 64 where it gave a verdict, in two cases.** A round of
  `rejudge --reviewed`, which measures the judge and not the suite; and two runs
  one of which asked the system while the other judged answers given before it.
  The message says which, and sends to `digline explain`. **If your CI compares
  a suite that moved from a target to reviewed answers alone, or back, promote a
  run of the new kind.** `digline-mcp` and `pytest-digline` carry the same
  refusal.
- **`explain` on a round of `rejudge --reviewed` exits 0 where the judge agrees
  with the person.** It exited 2 whenever the suite had another case. It is 1
  where the judge contradicts a person and 2 where it could not judge. A round
  written before 1.11 does not record that it is one: `explain` exits on it as
  it did, and `compare` refuses it all the same, against a reference that asked
  the system, because none of its cases did.
- **`rejudged_from` may name a run of another suite**, where
  `rejudged_from_suite` is beside it. A program that looks for the key in the
  document's own suite finds nothing, or another run: read the two together
  ([api](docs/api.md#a-run-re-judged-from-another-suites-answers)).
- **`digline.run.rejudge` refuses a run of another suite** unless it is told
  with `from_suite`. It wrote a key its reader looked for in the wrong suite.
- **`EachStep` says it where its rule applied to no step**, which was a `pass`
  with `steps_checked: 0`. `must_apply=True` still makes it a failure. The
  signature, the identity and the `config_hash` do not move, so a suite keeps
  its reference. A run already written is read the same way, and `digline
  migrate` rewrites nothing of it.
- **A `PassRate`, or any aggregate, over an `EachStep` can change value with no
  change in the system.** Ten cases, eight of which never reached the rule and
  one of which broke it, read 0.9 and read 0.5 now: one of two. The comparison
  with an older reference is made on the cases both runs judged, and says how
  many the older figure had counted as passed. **If you set the threshold on
  the older figure, set it again**: it was set on cases the rule did not
  measure. Run the suite, read the new figure and the cases it counts, and
  declare the threshold on those.
- **A suite whose every check is an `EachStep` that applied to nothing exits
  2**, where it exited 0. It measured nothing. If every case is meant to reach
  the rule, `must_apply=True` says so and fails.

- **`digline log` says *no judge*** of a suite that holds no judged check, where
  it said *declared no configuration*. `absence` in `--json` is
  `no_instrument` there.

### Fixed

- **A resumed run bills the judge calls of every leg** (#1208). Its judges' line
  held the last leg's calls and said it was a lower bound. `--max-cost` on a
  resume now counts them too: it read the earlier legs' target calls alone, so a
  resumed run could go further past its ceiling than one case. A run goes past
  its ceiling by less than one case's calls, the target's and the judges', as it
  did with no resume.
- **`digline run` no longer offers a `--resume` it would refuse.** Beside a
  journal in another format it printed *Finish it with `digline run … --resume`*;
  it now says which digline can finish it.
- **A run resumed with no call left to make keeps the configuration its
  application reported.** Killed after the last answer, it recorded an empty
  one, and `compare` read the model as unknown.
- **A journal in an older format says who can finish it.** `digline run
  --resume` refused one with *Upgrade digline to finish this run*, which is
  right for a newer journal and wrong for an older one. It now names the
  digline that wrote it.
- **Sturdier writes and reads.** Every file digline replaces whole, a
  proposal's numbers from `digline view`, a cases file `digline import` writes,
  the recorder's switch and its counts, is now written one way, through a fresh
  file of its own beside it, and never through anything already standing there.
  A proposal measured from the page is read once, so its checks and the digest
  recorded come from the same bytes. A journal leg that does not begin with its
  header, holds a line that is not an object, or gives a start that is not a
  time, is refused as malformed, with the exit code of the other refusals,
  where it used to end in a traceback or reach the run. A leg that ends on an
  error keeps that error when its time cannot be written. And a proposal's
  number the page refuses says *nothing was written* once.
- **A link where digline keeps a file of its own is refused by name.** The
  store's `.gitignore` and `.gitattributes`, a suite's register, and the file
  `digline report --out` names are written as files: a link standing at one of
  those names, dangling or not, now stops the command with a sentence that
  names it, and nothing is written. Replace it with the file, or remove it.

### Upgrading from 1.10

- **Run `digline migrate`** on every stored run and reference before anything
  else reads them: 1.11 refuses a document of schema 26 and names the command.
  A digline 1.10 refuses one of schema 27, so every reader of a store moves at
  once, CI included.
- **Finish or abandon an interrupted run first.** A journal written by 1.10 is
  finished by 1.10; 1.11 refuses it and says so.
- **A series may reach its ceiling earlier**: its sum now counts the runs that
  did not finish.
- **`compare` exits 64** on a round of `rejudge --reviewed`, and on two runs
  one of which asked the system while the other judged answers given before
  it. A CI that moved a suite from a target to reviewed answers alone, or back,
  promotes a run of the new kind.
- **An aggregate over an `EachStep` can read a different figure**, counted on
  the cases the rule reached. A threshold set on the older figure is set again
  on the new one.
- **A suite whose every check applied to nothing exits 2**, where it exited 0.
- **pytest-digline 0.7.0 shows a check that does not apply as `PASSED`** beside
  this core. Its next release, after this one is on PyPI, skips the row with
  the check's reason; until then read `not_applicable` in the run, not the row.
- **`--json`**: `OUTPUT_VERSION` is 9. No key is renamed or removed; `status`
  may hold `not_applicable`, which has no score.
- **digline no longer writes through a link.** Where a link stands at a file
  digline writes, it used to write to the file the link points to. Now the
  store's `.gitignore` and `.gitattributes` (laid out by `digline run` and the
  other commands that write to the store), a suite's register (`digline
  register`) and the file `digline report --out` names are refused by name,
  and nothing is written. The cases file of `digline record import`,
  `recorder.toml` (`digline record on` and `off`) and the recorder's own files
  replace the link with a file. Where a link stood on purpose, put the file it
  points to in its place.

### For a program that hosts digline

- **`Status` has a fourth word, `not_applicable`**, with `score` `None` and a
  `reason`. Code that sorts a verdict into pass or fail meets a third outcome
  that is neither; `CheckType` gains `each_step`, and `AbsenceKind`
  `no_instrument`.
- **`digline.core.compare` raises `UnpairableRunError`** on the two pairs above.
  `across_kinds=True` is for a promotion, which reads no verdict from the run
  it replaces.
- **`digline.run.rejudge` refuses a source run of another suite** unless
  `from_suite` says so.
- **`measured_the_system(run)`** says whether a run asked the system, and
  `unpairable` / `refuse_unpairable` whether two runs can be compared.
- **Two protocols, asked for and never required**: `LearnsConfig`, for a target
  whose configuration arrives in the application's answers, and `TimesLeg`, for
  a journal of one's own that records how long a leg took. A journal without it
  is still one; a run resumed from it says *at least*.
- **New fields, each with a default**: on `Run` (`duration`, `answers`,
  `rejudged_from_suite`, `rejudged_only`), `Partial.proposal`,
  `SystemConfig.reported` and `reviewed`, `Verdict.recorded_pass`,
  `Score.not_applicable_at`, and the facts the report builds from them.
  `JOURNAL_VERSION` is 5 and `SCHEMA_VERSION` 27.

### Seen working in a browser

- **`digline view --allow-run`: owed, and run on the release branch** before
  the tag, on `7788b4bc6e7e2eb148ab409ff47cfdcacc68952d`, whose code this
  entry's commits do not change. By Alessandro Prandini, on 2026-12-21, in
  Chrome, its version not recorded: the page started with `--allow-run`, then
  steps 3 to 6 of its walkthrough in `RELEASING.md`, each as the walkthrough
  describes it. Step 4's wrong count was refused, and nothing was written.
  **Step 8, the proposal's numbers, ran in a browser the same day**, by
  Alessandro Prandini, in Chrome, its version not recorded, on the code of
  `main` at `07581be6af2bb0e326856fbec858ff96c33978c9`, whose tree is
  `7788b4bc6e7e2eb148ab409ff47cfdcacc68952d`'s, and went as the walkthrough
  describes it. The second press that must be refused was made from a second
  tab open on the same page rather than with the back button, and was
  refused. Steps 1, 2, 7, 8 and 9 were made the same day by a session without
  a browser, with `curl`, on `4073b516429f5f12559a8c79fc3bda624656176b` and
  again on `7788b4bc6e7e2eb148ab409ff47cfdcacc68952d`, and each answered as
  the steps say. The same session checked with `curl` what step 6 cannot show
  in a store whose only whole run is its baseline: beside a whole run that is
  not the baseline and a partial measurement, the runs page offers *Keep as
  reference* for the first and not for the second.
- **`--allow-promote`: not owed.** The launch key, the hand-over and the promote
  form did not change since 1.10.1. What moved is the store's refusal, which
  now says a partial measurement was *of a proposal's checks*, and the
  comparison a promotion reads; the `--allow-run` walkthrough meets both, at
  steps 7 and 8.
- **`--allow-record`: not owed.** The key, the forms, the lines under the
  buttons and the script that keeps them equal to the form did not change: no
  script or style moved, and `cli/recorder_pages.py` gained a sentence on *Where
  you are* and the proposal's forms, which are `--allow-run`'s.

## digline-mcp 0.14.1 — 2026-12-21

A patch: one tool's description, no tool, parameter or key moved. The floor
stays `digline>=1.10.0,<2`: the new sentence asks the agent to read the sum,
and is true beside every core the range admits. Published by the tag
`digline-mcp-v0.14.1`, with pytest-digline 0.8.0.

- **`run` tells an agent to read whether a series' sum holds the runs that did
  not finish**, where it said that they were in no sum. From digline 1.11 they
  are (#1208).

## pytest-digline 0.8.0 — 2026-12-21

A minor: a row's outcome changes, and the floor rises to the core that
writes the outcome, `digline>=1.11.0,<2`. Published by the tag
`digline-mcp-v0.14.1`, with digline-mcp 0.14.1.

- **A check that does not apply to a case is a skipped row**, with the
  verdict's own reason under `-rs`, and so is an aggregate over a check that
  applied to no case. It is not a pass: the check found nothing its rule is
  about. Under `must_apply=True` the check fails, and its row with it. A
  session in which nothing applied skips every row and ends `1`. The 0.7.0 on
  PyPI shows such a row as `PASSED`, beside any core that writes the outcome:
  take this release with digline 1.11.0
  ([ADR 0092](docs/adr/0092-not-applicable-a-third-outcome.md) §10).

## 1.10.1 — 2026-12-18

digline **1.10.1**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*:** there are only additions and corrections. `EachStep` and `Step`
are new public names, and `compare --json` gains keys. No public name is
removed or renamed, no Python signature changes, and no command, option or exit
code does. `SCHEMA_VERSION` stays 26, `JOURNAL_VERSION` 4 and `OUTPUT_VERSION`
8, so a suite, a script and a stored document that worked with 1.10.0 work
unchanged. This tag publishes digline alone, and the image. Every plugin's
floor, `digline>=1.5.0,<2` and digline-mcp's `digline>=1.10.0,<2`, admits
1.10.1.

- **`EachStep`: a rule held at each step, against a state.** A check on an
  agent's steps could ask whether one call came before another, and not
  whether what it established still held: an authorisation granted, then
  expired, then used. `EachStep(name, state, when, rule)` computes the state
  from the steps before each step, and holds the rule at the steps it applies
  to. The state is computed from the recorded steps, so `digline rejudge`
  computes it again. Where the rule applies to no step the check passes and
  its metadata says `steps_checked: 0`; with `must_apply=True` it fails. It
  is written in Python, and `Step` is the type its functions are given.
- **`compare` says when a rule stopped applying.** An `EachStep` that applied
  in the reference and applies to no step in the run stays green, and the
  comparison names it, with `rules_stopped_applying` in `--json` and
  `stopped_applying` on each row of `--json full`. No exit code moves. Both
  are added keys, so `OUTPUT_VERSION` stays 8, and `SCHEMA_VERSION` stays 26
  ([ADR 0091](docs/adr/0091-a-rule-held-at-each-step-against-a-state.md)).
- **How to show that a judge reads the state and not the action** is a section
  of [`docs/steps.md`](docs/steps.md): two cases that differ in one thing,
  with opposite verdicts expected.

### The image

- **Package updates of the base image.** `login.defs` and `passwd` are at
  least at 1:4.17.5-0+deb13u1, from Debian 13's security repository, without
  moving the base digest: `python:3.12-slim` had no newer one on 2026-12-18.
- **Every package updated over the base is asked for by a minimum version** and
  not by an exact one, so a newer base or a newer package does not break the
  build. The weekly dependency audit says when the base meets them by itself
  and they can be dropped.

### Documentation

- **`FalseWorse` is on [`docs/api.md`](docs/api.md)**, with what each field says
  and when it is absent: `AssertionDelta.false_worse` was named there and what
  it holds was not.
- **So is what `contradicted(run)` returns**, a `Contradiction` per check that
  contradicts a person's verdict on a reviewed answer, with the case it is
  about. It is read from the run, with no reference.
- **The page says the `output_version` digline writes, `8`.** It still said `5`,
  and the history of the versions stopped there: 6, 7 and 8 are in it now, and
  a test holds both to the code.

### Seen working in a browser — not owed

- **None of the three walkthroughs was owed for 1.10.1, and none ran.** Since
  1.10.0 no added or removed line under `src/` touches a form, a button, an
  input, a script, a cookie, the launch key or one of the three flags, and no
  file of `digline view` moved. So nothing changed in the launch key, the
  hand-over or the promote form of `--allow-promote`, in the key, the forms,
  the lines under the buttons or the script that keeps them equal to the form
  of `--allow-record`, or in the launch form, the count, the ceiling, the state
  page at `/run` or the promote form's refusal of a partial measurement of
  `--allow-run`. What a person meets moved in words: the comparison page and
  the report say when a rule stopped applying.

## 1.10.0 — 2026-12-18

digline **1.10.0**. **A minor, by the enumeration in `RELEASING.md`, *Choosing
the version*:** an exit code changed. `digline record status --suite` on a
suite that declares no capture source answers with `0`, where 1.9.0 refused it
with `64`. Everything else is added or repaired: public names, the keys
`docs/api.md` lists in `compare --json`, `explain --json`, `log --json`,
`where --json` and `record status --json`, two keys in a register line, and
sentences that say more. No public name is removed or renamed, no Python
signature loses or renames a parameter or gains a required one, and each field
added to a class already public has a default. `SCHEMA_VERSION` stays 26,
`JOURNAL_VERSION` 4 and `OUTPUT_VERSION` 8. This tag also publishes
digline-bedrock 0.12.0, below. Every plugin's floor, `digline>=1.5.0,<2` and
digline-mcp's `digline>=1.9.0,<2`, admits 1.10.0.

- **The Java recorder's tests run on openai-java 5.** They moved from 4.119.0
  to 5.4.0, where a response's required fields come back as `Optional`, so
  the tests unwrap `choices()`, a choice's `message()` and `delta()`, and a
  chunk's `model()`. The files an application copies did not change: the
  OpenAI hook is an OkHttp interceptor and imports no `com.openai` type, and
  both majors call through OkHttp 4, so an application on openai-java 4
  copies the same files. The tests no longer run on 4
  ([`docs/record-java.md`](docs/record-java.md)).
- **Five readings for a program that reads a store**, in `docs/api.md`,
  none of which moves a version
  ([ADR 0087](docs/adr/0087-what-a-program-reading-a-store-may-rely-on.md)):
  - `suite.case_kinds()` returns a `CaseKinds`, the declared cases in four
    sets, subject, canaries, calibration cases and reviewed answers, with
    `counts()` and `declared`. It sits beside `Declared`, not inside it.
  - `digline.host.baseline_key(store, tenant, suite)` is the key of the run
    the reference was promoted from, read from the reference alone. `None`
    is no reference; a reference that cannot be read raises.
  - `digline.host.read_toml_declaration(path)` returns a `TomlDeclaration`,
    a `suite.toml`'s tenant, environment, name and cases by kind, with no
    plugin imported and no target or judge built. `not_read` names what only
    loading the suite says.
  - `digline.host.read_cases(path)`, which a `suite.py` already used, is
    documented for a host tool: the cases in a file, the answer a person
    reviewed included, with no suite imported and no provider looked up.
  - The plugin contract is written down: the entry point group
    `digline.providers`, what a `Provider` offers, `resolve`, and
    `digline.targets.installed()`, which names the installed providers
    without importing one.
- **`docs/api.md` names `RunCheck`, `RunCheckEstimate` and `RunStopped` as
  `digline.wire`'s**, which is where they are exported from, beside
  `run_check_json` and `run_stopped_json`. The page named them without a
  package.
- **Each sampled check says how often it raises a false alarm**
  ([ADR 0090](docs/adr/0090-what-a-checks-noise-floor-says-about-its-own-false-alarms.md)).
  `compare`, `explain`, the report and `digline view` state, for each check
  with a noise floor, the rate at which it is reported worse when nothing
  changed and the smallest drop it reports, and for the run the expected
  count. The spread of the samples is given for the reference and for the
  run. Where the whole run was noisier than its reference, one sentence says
  so, and that the rates understate; it needs at least five cases, and its
  absence does not prove the noise is the same. A check that was not judged
  the same number of times in both is left out of that sentence, and counted.
  Nothing is stated on a reviewed answer or a calibration case, which measure
  the judge. Added keys, listed in `docs/api.md`.
- **The reasons of an exit 1 in `--json`:** `exit_one_causes` on `compare`,
  `explain` and `log`'s register lines, `run_exit_one_causes` and
  `compared_exit_one_causes` on `where`. `digline.core.causes_of_one(head)`
  is the function, and `exit_code()` reads it. Added keys, so
  `OUTPUT_VERSION` stays 8.
- **A register line records the judge's contradictions**, as
  `reviewed_passed_no` and `reviewed_failed_yes` in `outcome`, so it carries
  every cause of an exit 1. `register_version` stays 1: an older digline
  reads the line and misses the two keys.

### Fixed

- **An exit 1 is never shown without its reason.** Several readings looked
  only at whether a check got worse, so a 1 caused by a canary that moved or
  by a judge that contradicted a person was printed alone, or beside a
  sentence that denied it ([ADR 0012](docs/adr/0012-the-reading.md) §2, as
  amended 2026-12-17). The exit codes do not move. Now:
  - The sentence of `compare` no longer says *Nothing got worse* where only
    checks that measure the judge went from pass to fail, and after a canary
    that moved it says the measure is not reliable.
  - The report's answer still reads *No* for a canary that moved without
    dropping, as ADR 0016 §5 rules. It is no longer shown as fine, and the reason is in the same box. The
    counts under it say they are the system's checks, and the judge's
    contradictions have a count of their own.
  - `digline view`'s run list, the state of a suite, `digline where` and
    `digline log` say the reason beside the code. `where` no longer titles
    *Worse than the reference* a run in which no check got worse.
- **A command that calls no model reads no credential, tested for the three
  provider plugins.** `tests/test_loading_reads_no_credential.py` runs
  `run --check`, `where`, `reference` and every reading tool of `digline-mcp`
  in a process of its own, for a `suite.toml` and a `suite.py`, and fails if
  a key variable is read or the AWS credentials file opened. The fix it found
  is `digline-bedrock`'s, below. `docs/api.md` says what a target built at
  the module's top level costs (#1176).
- **Two sentences no longer said of a re-judge beside the reference.**
  `compare` and `explain` said *"The cases changed since the reference"* of
  a run that declares `rejudged_from`, whose cases are its source's: the
  cases it lacks are said where the source is read. And where a check could
  not be paired, the sentence named `digline promote --run` for the re-judge
  itself, which `promote` refuses. It now names a run of the suite, made the
  reference. Text only: the exit code does not move, and the counts stay in
  `compare --json`. `compare` refusing a round of `rejudge --reviewed` rides
  the schema train (ADR 0085, noted 2026-12-16).
- **`record status --suite` refused a suite that declares no capture
  source**, exiting 64 and printing nothing else. It answers now: the suite's
  counts are read, and its import is not, since it has no draft. `--json`
  says `imported` and `since_last_import` `null` and, in the added key
  `import_not_read`, why: `no_capture`, or `not_named` for a suite not
  named. `OUTPUT_VERSION` stays 8. `digline view`'s recorder page and
  `suite_state` give the same reason.
- **`record status` printed *writes to:* under an invalid switch file**,
  which keeps the recorder from writing. It no longer does; the state and the
  refusal are printed as before.
- **A re-judge named declared cases absent that it could not carry.** A run
  of `rejudge --reviewed` holds its source's reviewed answers alone, and
  `compare` and `explain` named every other declared case as not in it. A
  re-judge carries what its source carried, so it names no case absent now.
  A partial measurement was already read against the cases it chose, and a
  test holds it.
- **`docs/record.md` said that *from gate runs* counts the calls a `digline
  run` made.** It counts every call of the application written under the same
  root and tenant while a run is in progress, as ADR 0058 §4 rules. The page
  says so now, and `docs/api.md` lists the keys of `record status --json`.
  The behaviour did not change.
- **`compare`, `explain` and `view` said "Every case could be judged." over a
  run that lacked a case the suite declares**, which was false: that case was
  not judged. They now say how many such cases there are and name them, and
  the sentence is not said beside them. `compare --json` lists them in the
  added key `absent_cases`, and `explain --json` as a fact of kind `absent`
  with `absent_cases`; `OUTPUT_VERSION` stays 8. The exit code does not move,
  and `promote` still refuses such a run. `absent_cases(run, declared)` in
  `digline.core` reads them.
- **The per-sample line's time says how many answers it is read from**,
  where that is fewer than the recorded answers it counts: a time left out
  because it was negative was counted in *over N recorded answers* beside a
  time that did not take it in. Where no time is left, the line says that the
  times recorded were not times.
- **`diff`'s per-sample line leaves out a time that is negative**, as each
  case's time already did: a run whose stored answers held one gave a mean
  that took it in.
- **`record status` leaves out a count that is negative** in a process's
  counts file, as it left out one that was not an integer: it was printed as
  it stood.
- **`docs/api.md` said that a declared case the run does not carry "counts,
  and counts as not judged"**, which reads as a run exiting `2` for it. It
  does not: `2` says no case that counts was judged, so a run that judged its
  other subject cases keeps its code, and `promote` is what refuses such a run,
  with `CasesChangedError`. The page says so now. The behaviour did not
  change.

- **`read_cases` returned no cases where it could not look the file up.** A
  link to a file that is not there read as *no cases*, and on Python 3.14 so
  did a file in a directory the process may not read, where 3.12 raised
  `PermissionError`. Both are a `UsageError` now, on every version, and only a
  missing file is an empty list. A path that is not a regular file is refused
  without being opened, so a named pipe no longer waits for a writer. The same
  reading loads a suite's `cases`.
- **A cases file nested too deep, or with an integer too long to read, is a
  `UsageError`** and not a `RecursionError` or a bare `ValueError`. And the
  refusal of a file that is not JSON or not UTF-8 no longer keeps the decoder's
  exception, which holds the whole file.
- **`docs/api.md` says which fields of a case `read_cases` checks**, and that
  the type of the others is not checked. It said that an entry that is not a
  case is refused. The behaviour did not change.
- **`docs/api.md` says what a declaration left in clear beside a projected run
  shows**: the ids of its cases, as absent ones. `digline-mcp` projects both,
  and a test holds it.

### Seen working in a browser — not owed

- **None of the three walkthroughs was owed for 1.10.0, and none ran.** Since
  1.9.0 only the words of the pages changed: no added or removed line touches
  a form, a button, an input, a script or a cookie. So nothing changed in the
  launch key, the hand-over or the promote form of `--allow-promote`, in the
  key, the forms, the lines under the buttons or the script that keeps them
  equal to the form of `--allow-record`, or in the launch form, the count, the
  ceiling, the state page at `/run` or the promote form's refusal of a partial
  measurement of `--allow-run`. Between `v1.9.0` and `d60b5a45`, the code of
  the pages moves in `cli/view.py`, `cli/recorder_pages.py`, `report/pages.py`,
  `report/render.py` and `report/text.py`, and `store/promotion.py` and
  `host/launch.py` do not move. What a person meets moved in words: the reason
  beside an exit code of 1, on the runs page, the state page and `where`'s; why
  the recorder page did not read a suite's import; and, on the comparison page
  and the report, how often each sampled check raises a false alarm.

## digline-mcp 0.14.0 — 2026-12-18

A minor: `explain` answers with two keys more, and the floor rises to a new
minor of the core, `digline>=1.10.0,<2`. No tool is added or removed, and no
parameter moves. Published by the tag `digline-mcp-v0.14.0`.

- **`explain` carries `exit_one_causes`**, why its `exit_code` is 1, and the
  descriptions of `compare` and `explain` tell an agent to report that reason,
  not *what got worse*. The floor rises to the core release that has it,
  1.10.0.
- **`explain` carries `expected_false_worse`**, how many checks a run with
  nothing changed is expected to report as worse, as `digline explain --json`
  does, and `null` where there is no reference to compare with
  ([ADR 0090](docs/adr/0090-what-a-checks-noise-floor-says-about-its-own-false-alarms.md)).
- **The server refuses to start beside a core older than that**, naming the
  digline to install, where the floor was installed around.

## digline-bedrock 0.12.0 — 2026-12-18

Published by `v1.10.0`, beside digline 1.10.0. A minor: a suite whose region is
written only in the AWS credentials file loaded with 0.11.0, and is refused
now, with exit 64.

### Security

- **Loading a Bedrock suite no longer opens the AWS credentials file.** The
  region was read through boto3's session, and botocore builds its whole
  configuration to read a profile's region, which opens
  `~/.aws/credentials` and parses it for its profile names: every command
  that loads a Bedrock suite opened that file, `run --check`, `where`,
  `reference` and the reading tools of `digline-mcp` among them, with every
  key in it. Measured at botocore 1.44.23, for a `suite.toml` and a
  `suite.py`, with the region in `AWS_DEFAULT_REGION` and with it in the
  profile. The region is now read on a session whose credentials file is
  pointed at nothing. No advisory: the file was read into the process and
  not written or sent anywhere. Affected: 0.11.0 and every earlier version
  (#1176).

### Changed

- **A region written only in `~/.aws/credentials` is no longer read.** It is
  read from `region=`, `AWS_DEFAULT_REGION`, or the profile in the config
  file, `~/.aws/config` or `AWS_CONFIG_FILE`. Where none gives one, the
  sentence that refuses the suite says so, as before, and now ends *"A region
  written in the shared credentials file is not read: write it in the config
  file"*. A profile written only in the credentials file is refused with the
  same sentence where no variable names the region. `digline run --check` still
  says it before any call.

## 1.9.0 — 2026-12-15

digline **1.9.0**. **A minor, by the enumeration in `RELEASING.md`, *Choosing
the version*:** an exit code changed. `digline run --check --json` prints the
plan with `0`, where 1.8.0 refused it with `64`. Everything else is added or
repaired: public names, the fields of `Diffed`, `RunKey`, `RunKeys`,
`Unfinished`, `RunCheck`, `RunCheckEstimate` and `RunStopped`, the key
`case_latency` in `run --json` and `explain --json`, and two documents of
their own, the plan and the stop. No public name is removed or renamed, and
no Python signature loses or renames a parameter or gains a required one:
`run_json` gains `run=`, optional. `SCHEMA_VERSION` stays 26,
`JOURNAL_VERSION` 4 and `OUTPUT_VERSION` 8. This tag also publishes
digline-anthropic 0.11.1, below. Every plugin's floor, `digline>=1.5.0,<2`
and digline-mcp's `digline>=1.7.0,<2`, admits 1.9.0.

- **Each case's time, on the surfaces that read a run.** A run whose suite
  sets `record_responses` already kept the target's `latency_ms` with every
  answer, and nothing showed it per case. Now:
  - `digline report`, on the comparison and on the run's own page, and the
    run's page under `digline view`, carry a section *Time per case, the
    target's*: for each case the median and the worst of its answers'
    times, and how many answers there were. The table of recorded answers
    gains a column with each answer's time.
  - `digline explain` says the same lines in a section of its own.
  - `--json`: `run --json`, `rejudge --json` and `explain --json` gain
    `case_latency`, a list of `{case_id, target}` in the run's order, where
    `target` is `{samples, median_ms, max_ms}` or `null` for a case whose
    answers carry no time. Added keys: `OUTPUT_VERSION` stays 8, and the
    stored document does not change, so the schema stays 26. On `run` the key
    is absent under projection, because a time rides the recorded answers and
    a projection carries none.

  **Where no answer was recorded, the section says so and says how to record
  one**: a suite without `record_responses`, a reference, and a redacted
  document carry no answers, so no time. It is never a zero and never an
  empty cell. **The judge's time is not recorded**, and every section says
  so in one line: no document carries it, and none of this pretends to.
- **`docs/metrics.md` says how to measure a system that may abstain**, with
  what digline has: coverage as `PassRate` over a check that passes where the
  system decided, the error among the decided cases as one minus `Accuracy`
  over a check that is `error` where it abstained, and the time per case
  from the entry above. Three limits are written beside it: an abstention
  and a real error are one count, one aggregate reads one check, and with
  several samples a case is what its samples folded to.
- **Three readings for a program that reads a store**, each named and
  documented in `docs/api.md`. A program that read a store using only that
  page stopped at all three.
  - **The declaration**: `Declared` and `project_declared`, which
    `digline.core` already exported and the page did not describe, with an
    example that holds a declaration in clear against runs a projection
    served, through one `one_table`.
  - **`digline.host.diffed(left, right, *, keys, locale)`** returns a
    `Diffed`, what `digline diff` prints of two runs, a partial measurement
    beside a run of the suite included, and raises what the command refuses
    with. The command now prints that reading and nothing else.
    `SUMMARY_LIMIT` moved from the command line to `digline.host` with it.
  - **`digline.host.unfinished_runs(store, tenant, suite)`** returns an
    `Unfinished` per run that was started and never written: its key, when it
    started, how many cases are journalled, and the process that opened its
    newest leg with what this process can tell of it (`running`, `ended`,
    `elsewhere`, `unknown`). The note `digline run` prints reads the same
    answer.

  No key of any `--json` moved, and `SCHEMA_VERSION`, `OUTPUT_VERSION` and
  `JOURNAL_VERSION` stay where they were.
- **What a program reading a store may rely on**, decided in [ADR
  0087](docs/adr/0087-what-a-program-reading-a-store-may-rely-on.md):
  - a journal's `pid` and `host` stay in it for as long as `JOURNAL_VERSION`
    does not move, the reading of the process is of the moment and at best,
    and its words may grow in a minor, an unknown one read as `unknown`;
  - `Diffed`'s promise is on its fields, and the text of `lines()`, `header`,
    `sentence` and `summary` may change in a minor;
  - `Declared` may gain a set in a minor.

  `docs/api.md` also names `series_spent`, `series_ceiling`, `Series`,
  `SeriesCeiling`, `Headline.unjudged_causes`, `Comparison.deltas` and the
  five fields of `AssertionDelta` a program keys on. It no longer says
  `Series.unfinished` counts what `unfinished_runs` returns: it counts every
  journal, one whose run is already written included.
- **`digline run --check --json` prints the plan** instead of being refused
  with 64: the counts, the ceiling, and the estimate with the run it was read
  from, or why there is none. Exit 0, nothing called, nothing written.
- **`digline run --json` says why a run stopped before it was written**,
  where it printed nothing: `reason` is `max_cost`, `series_ceiling`,
  `interrupted` or `refused`, `journal` is the key of the journal it left,
  and the exit code and the stderr sentence are as before. Two documents of
  their own where none was printed: `OUTPUT_VERSION` stays 8.
- **The two ceilings say how far they can be passed.** `docs/api.md` and
  `docs/declarative.md` say that `--max-cost` stops after the case that
  crossed it, so a run can spend more by at most one case, and that a case's
  cost is not known before it is made. `docs/api.md` says that a `SIGTERM`
  prints no stop document: `digline run` installs no handler for it.
- **Two more readings for a program that reads a store**, in `docs/api.md`,
  each with what it does not say:
  - **`digline.host.run_keys(store, tenant, suite)`** returns a `RunKeys`:
    a suite's stored runs by key and day, in `suite_runs`'s order and with
    the scan's exclusions, without building a run. `suite_runs` read and
    projected every document for the same keys.
  - **`digline.host.record_status(root, *, tenant, loaded)`** returns what
    `digline record status` reads: each tenant's recordings, the calls not
    recorded counted by reason, and with a suite, the recordings since its
    last import. The command now calls it.

  The promise is on the fields, under ADR 0087. No version moves.

### Fixed

- **A series no longer counts a run that was written as unfinished.**
  `Series.unfinished`, the `unfinished_runs` key of `series` in `where --json`
  and `explain --json`, and the sentence *"N runs of this suite did not
  finish"* counted every journal of the suite, a journal whose run file was
  already written included, which a process killed between the two leaves.
  They now count the runs `digline.host.unfinished_runs` returns, read
  through it, which is what the key was documented to count, so
  `OUTPUT_VERSION` stays 8. ([ADR
  0087](docs/adr/0087-what-a-program-reading-a-store-may-rely-on.md), ruled
  2026-12-14)
- **A resumed run no longer says every judge call was seen.** The journal
  records each case's target bill and not its judges', so a run stopped and
  finished with `--resume` billed the judge for its last leg only, and its
  judge line said `every_call_seen: true`. Measured: three judge calls for
  0.03 USD, written as one call for 0.01 USD (#1208). The line now says
  `every_call_seen: false` where an earlier leg's case shows a judge
  answered, and *not recorded* where none does. `digline run` says why after
  the bill, and the report's header gives a line with unseen calls as *at
  least* the figure, where it printed the figure as the whole (a line with
  a call that raised included). No version moves. The whole bill is a
  passenger of schema train 27 ([ADR
  0085](docs/adr/0085-schema-train-27.md) §3).
- **A judge line whose completeness was not recorded is a lower bound in the
  report.** A line with calls on it and no record of whether they were all
  of them printed its figure as the whole cost in the report's header. One
  case is a resumed run whose reused cases show no judge answering. It now
  reads *at least X USD: whether every call was seen was not recorded*, as
  the terminal says *completeness not recorded* beside the calls. No version
  moves.
- **A run could be lost when other runs of its tenant ran at once.** Every
  run of a tenant keeps its marker in one directory, `runs/.gate/`, and a run
  that ended removed that directory when it was left empty. A run making its
  marker there at the same moment failed, with `OSError: [Errno 22] Invalid
  argument` on its `.partial` on macOS, or `FileExistsError` from its
  `mkdir`, and stopped with 64 before its first call. Nothing was spent, and
  its journal was left for `--resume`. Measured on macOS, APFS, ten `digline
  run`s at once on one store, each its own suite: 3 runs of 1900 lost, and 0
  of 1900 with this change. The directory now stays, empty or not; an empty
  one is no run to every reader. The store's layout and no version move.
- **A run whose calls were made is stored even when its gate marker cannot
  be removed.** The run's document was written after the marker was
  removed, so a removal that failed with anything but a missing file, a
  directory made read-only among them, raised before the write: the calls
  were paid for and the run was not stored. The document is now written and
  the journal completed first, and the failure is still raised, over a run
  already kept. The marker left behind is what a killed run leaves, and it
  is stale two minutes after its last touch. This holds for `digline run`,
  a run launched from `digline view --allow-run` and the `run` tool of
  `digline-mcp`, which all pass through `measure()`. No version moves.
- **`compare` no longer stops on an internal error over a reference file
  digline did not write.** The per-sample line could read such a file in a
  way that ended the command with exit 70, after the comparison had been
  printed. The reference is now read from its bill alone, as digline's own
  references are, and `compare` exits with its verdict's code. Terminal text
  only: no verdict, `--json` key or version moves.
- **A target time that is not a finite, non-negative number is read as not
  recorded.** A target whose `latency_ms` was negative, NaN or infinite made
  `run --json` end with exit 70 after its calls were paid for, and `explain`
  and `report` end the same way on the run it wrote, among them a run 1.8.0
  wrote and read. The time of each case now leaves such a time out, and a
  case whose every time was left out reads *not recorded*, on every surface
  that shows it. A NaN or infinite time is no longer written into the run's
  document, where it made the file one that no reader accepts: the field is
  absent, which every schema reads as not recorded. No verdict, key or
  version moves.
  **A run file an earlier version already wrote with such a time stays
  unreadable**, by this version as by the one that wrote it: `explain`,
  `report` and `compare` refuse it with exit 64, naming `latency_ms`, and
  `digline migrate` reports it as current and leaves it as it is. To read it
  again, remove from the file each `latency_ms` field whose value is `NaN`,
  `Infinity` or `-Infinity`; that answer's time then reads as not recorded,
  and nothing else in the run changes. Or remove the run with `digline
  delete --run KEY`.
- **A journal's process id is only ever asked about as one process.**
  `digline.host.unfinished_runs`, and `digline run` with it, stopped with exit
  70 on a journal whose process id was too large for the system to take, and
  a process id of 0 or below was read as a running process, the system being
  asked about a process group. Both now read *unknown*, and the system is
  never asked about such an id. A journal is a file anyone who can write the
  store can write. No version moves.

### Seen working in a browser — not owed

- **None of the three walkthroughs was owed for 1.9.0, and none ran.**
  Nothing in the launch key, the hand-over or the promote form of
  `--allow-promote`, in the key, the forms, the lines under the buttons or
  the script that keeps them equal to the form of `--allow-record`, or in the
  launch form, the count, the ceiling, the state page at `/run` or the
  promote form's refusal of a partial measurement of `--allow-run`, changed
  since 1.8.0. Between `v1.8.0` and `73995fdf`, `src/` moves in 28 files;
  `cli/view.py`, `store/promotion.py` and `report/pages.py` are not among
  them, and no added or removed line names a form, a button, an input, a
  cookie, the hand-over or the flags of the three. The lines that say
  *launch* are imports: `host/launch.py` gains `run_check_of` and
  `stopped_of`, which `digline run --check --json` and a stopped `digline
  run` call, and the page does not. What a person meets moved in one section
  and one column: the run's page carries *Time per case, the target's*, and
  its table of recorded answers gains the time.

## digline-mcp 0.13.0 — 2026-12-15

A minor: `run` answers with a key more, and the floor rises to a new minor
of the core, `digline>=1.9.0,<2`. No tool is added or removed, and no
parameter moves. Published by the tag `digline-mcp-v0.13.0`.

- **`run` answers with `case_latency`**, each case's target time from the
  answers the run recorded, as `digline run --json` does, so the two front
  ends keep one key set. Under `project` the key is absent: a time rides the
  recorded answers, and a projection carries none. The floor rises to the
  core release that carries `run_json(run=)`, 1.9.0.
- **The alarm at start names that core**: `NEEDS_CORE` reads the argument
  `run` of `run_json`, which an older core does not take, and refuses to
  start against one, saying the core to install.

## digline-anthropic 0.11.1 — 2026-12-15

Published by `v1.9.0`, beside digline 1.9.0: a price added, so a patch.

- **Claude Sonnet 4.6 is priced**, as `claude-sonnet-4-6`: $3 / $15 per
  million tokens, with cache reads at $0.30 and 5-minute writes at $3.75.
  Read on 2026-12-15 from platform.claude.com/docs/en/about-claude/pricing;
  no other row was read again. Before, a target or a judge on Sonnet 4.6 was
  refused at `preflight` until the suite passed a `pricing=`, which still
  overrides this list. digline-bedrock has priced the same model since 0.9.1.

## 1.8.0 — 2026-12-14

digline **1.8.0**. **A minor, by the enumeration in `RELEASING.md`, *Choosing
the version*:** an exit code changed. `rejudge` refuses with `64` a partial
measurement that 1.7.0 and 1.7.1 re-judged with `0`. Everything else is
added: a command, an option, public names, a key in `where --json` and the
words of a state. No public name is removed or renamed, and no Python
signature loses or renames a parameter or gains a required one.
`SCHEMA_VERSION` stays 26, `JOURNAL_VERSION` 4 and `OUTPUT_VERSION` 8. This
tag also publishes digline-bedrock 0.11.0, below. Every plugin's floor,
`digline>=1.5.0,<2` and digline-mcp's `digline>=1.7.0,<2`, admits 1.8.0.

A correction to 1.7.0, a command, an option and public names, a comparison
page, a run list and `where` that say more, and two readings that said more
than a document recorded. No `--json` key of an existing document moves, one
is added to `where`'s, and neither `SCHEMA_VERSION`, `OUTPUT_VERSION` nor a
line `compare` or `digline list` prints moves.

### Fixed

- **`rejudge` refuses a partial measurement.** A run of `run --case` that
  named every case the suite does not set aside, or of `run --samples` at the
  suite's own count, recorded every answer a re-judge reads, and in 1.7.0 and
  1.7.1 a re-judge of it judged them as a run of the suite. The run it wrote
  carried no `partial`, so `compare` accepted it with exit `0` where it
  refuses the run the answers came from with exit `64`. `rejudge` now refuses
  it with exit `64`, before the first judge is paid, and names the run as a
  partial measurement. A partial measurement that covered less was already
  refused, by the case or the count it lacked. `rejudge --reviewed` reads no
  recorded answer and did not move. ([ADR
  0076](docs/adr/0076-a-partial-measurement.md) §3)

### Added

- **`digline run --check`** plans the run and stops before the first call
  (#1174). It prints the plan and the cost estimate in the lines `run` prints,
  calls no target, judge or provider, and writes nothing: no run document, no
  journal, nothing in the store. It takes `--case`, `--samples`,
  `--min-agreement`, `--series`, `--max-cost` and `--max-cost-series`. It
  exits 0 where the run would start, a missing estimate included, and a run
  refused before its first call is refused the same way, with the same
  sentence and exit 64. With no stored run to estimate from it says that the
  calls are known and the cost is not, and why. The target's and the judges'
  own `preflight` are not asked: they are the plugin's code. `--json` beside
  it is refused, because no output form says a plan without a run.
  `digline.run.refuse_cost_ceiling` is the refusal of a ceiling nothing can
  stay under, which `execute()` and `--check` both ask.
- **`digline reference`** asks whether the reference in force still stands for
  the suite in force, from its document alone (#1175). In a fresh clone or on
  a CI runner the run a reference was promoted from is not in the store, and
  `promote --check` exits 64 there. This reads no run, calls no target and
  writes nothing. It holds the reference's configuration hash, its cases and
  its pinned files against the suite as it is now, and asks every other
  condition a promotion asks of a document, with the exclusions and the
  accepted contradictions the reference recorded. A condition that does not
  hold is said with the promotion's own refusal and the next step. What a
  document cannot answer is said as `not asked`: the cases' text, whether the
  target answers as it did, the target's configuration, and on a projection
  its cases and its pins. Exit 0 where every condition asked holds, 1 where
  one does not, 64 where there is no reference or it cannot be read. `--json`
  is a new command's document, so `OUTPUT_VERSION` stays 8: its top key is
  `every_asked_holds`, not `holds`, because `not_asked` is never empty. The
  conditions are asked of the digline that runs the command, so a later
  release that adds one can make an old reference exit 1, and that release's
  entry will say so. New public names: `digline.host.check_reference` and
  `target_for`, `digline.wire.ReferenceCheck` and `reference_check_json`,
  `digline.store.promotion.reference_conditions`, `ConditionAsked`,
  `accepted_pairs`, `pins_moved_said` and `pins_lost_said`, and
  `digline.core.pins`. ([ADR
  0086](docs/adr/0086-checking-a-reference-without-its-run.md))
- **`digline.host.compared`**, with `Compared`: the exit code `digline
  compare` gives a run against the reference, how many checks got worse, and
  the sentence it prints first, by the functions that command calls. It was
  `where`'s own reading, and the comparison page now reads it too.

### Changed

- **The comparison page says the exit code, and what decides it.** Under
  *Did it get worse?*, in the file `digline report` writes and on the page
  `digline view` serves: *Exit code 1: what digline compare and digline
  report return for this pair.*, then what decides it. A check under *What
  got worse* now says whether it passes or fails now, read from the verdict
  the run recorded: a score of 1.0 that fell to 0.7 against a threshold of
  0.7 got worse and still passes. The section *Uncertain verdicts* stays
  where it was, on this page and on the run's own, and opens by saying that
  its verdicts move no exit code and change no verdict. A check in both
  refers each to the other, and the uncertain entry says that the fall, not
  the uncertainty, is what exits `1`. `render_html` takes the code as
  `exit_code`, keyword-only and optional: without it the document is what it
  was. `check_line` did not move, so neither did `compare`'s output nor
  `pytest-digline`'s.
- **The run list says each run against the reference.** With a suite that
  declares no aggregate, a run that got worse and the reference read the
  same on `digline view`'s list. A column *Against the reference* now says
  what `digline compare` would answer, *exits 1 · 1 got worse*, *exits 0* or
  *exits 2*, with `compare`'s sentence as the cell's title, by the reading
  `compare` and `where` make. The reference's row says *reference*, a partial
  measurement a dash, and a re-judge the code `compare` gives it. A
  comparison that is refused says *not comparable* on its row alone, and the
  list stays. Computed at each opening and written nowhere: on 200 runs of
  50 cases, measured on one machine, the list opened in 0.33 s where it had
  opened in 0.26 s. `runs_page` takes it as `against`, keyword-only and
  optional, and `Against` is new. `digline list` did not move.
- **`digline where` names a committed reference with no run under it.** In
  a fresh clone, or on a CI runner, `baselines/` is there and `runs/`, which
  git ignores, is not, and `where --suite` said *Nothing recorded yet … this
  suite has never run* and sent the reader to `digline record on`. With a
  reference of the suite committed and no recording, it now says *A
  reference, and no run here*, names the reference by its key and the time
  it was promoted where its document records one, and gives two roads:
  `digline reference`, which says whether it still stands for the suite in
  force, and `digline run`, then `digline compare`, which measures. The
  command it shows is `digline reference`. `digline view`'s page says the
  same, from the same reading. **For a program reading `where --json` or
  the MCP tool `where`:** a clone that holds the reference and no run
  reported the state `nothing_recorded`, and now reports `reference_only`,
  with a key `reference` that holds `key` and `promoted_at` and is absent in
  every other state. No other key moves, and `OUTPUT_VERSION` stays 8, as it
  did for the states added before. Without `--suite` nothing changed. It
  still exits 0, as every reading of `where` does (#1175).
- **A reference written before promotions were stamped can be projected.**
  `promoted_at` and `digline_version` arrived together, at schema 10, so a
  reference written before carries neither. `project` refused it as *not
  promoted*, and `read_baseline` refused its projection with
  `NotAReferenceError`. Both now read an empty `promoted_at` in a document
  that names no writer as a promotion whose time was not recorded, and the
  projection carries none: no date is written in. Six of the example
  references are such documents. A document that names its writer and
  carries no stamp is still refused by both, and the sentence no longer says
  *not promoted*: it says that the writer stamps every promotion. ([ADR
  0084](docs/adr/0084-not-recorded-and-declared-empty.md) §1)
- **`digline log` no longer says *declared no configuration* of a document
  that names no writer.** An empty configuration there was written by the
  migration of a schema-7 run, or by a release before digline recorded its
  own version, and it now reads *not recorded: the document does not name
  its writer*, and `not_recorded` as `absence` in `log --json`. A document
  that names its writer reads as before. Some of those documents, at schema
  8 and 9, did declare nothing; the reading says less than is true of them,
  never more. ([ADR 0084](docs/adr/0084-not-recorded-and-declared-empty.md)
  §3.2)

### Seen working in a browser — not owed

- **None of the three walkthroughs was owed for 1.8.0, and none ran.**
  Nothing in the launch key, the hand-over or the promote form of
  `--allow-promote`, in the key, the forms, the lines under the buttons or
  the script that keeps them equal to the form of `--allow-record`, or in the
  launch form, the count, the ceiling, the state page at `/run` or the
  promote form's refusal of a partial measurement of `--allow-run`, changed
  since 1.7.1. Between `v1.7.1` and `efe71517`, `src/` moves in 24 files, and
  no added or removed line names a form, a button, an input, a cookie, the
  hand-over or the flags of the three: the one line that says *launch* is a
  comment in `run/replay.py` on a partial measurement's mark. What a person
  meets moved in words and in one column. The comparison page says its exit
  code and refers *What got worse* and *Uncertain verdicts* to each other.
  The run list gains *Against the reference*, a cell added before the
  actions cell, whose promote form did not change. The state page says *A
  reference, and no run here*, with a command.

## digline-bedrock 0.11.0 — 2026-12-14

Published by `v1.8.0`, beside digline 1.8.0: public names added, so a minor.

### Security

- **A command that calls no model no longer resolves the AWS credentials.**
  The target and each judge built their `bedrock-runtime` client while the
  suite was loaded, and building one resolves the credentials, so every
  command that loads a Bedrock suite and calls nothing resolved them too: the
  read-only tools of `digline-mcp`, and `digline run --check` against 0.10.0.
  Where the credential chain reaches the instance's or the container's
  metadata endpoint, that is a network request no tool had asked for, against
  `SECURITY.md`'s *No network call digline makes on its own*. The client is
  now built on first use, below. No advisory: the check that found it found
  no exposure. Affected: 0.1.0 to 0.10.0.

### Changed

- **The client is built on first use, not in the constructor** (#1176).
  Building a `bedrock-runtime` client resolves the AWS credentials, measured
  at botocore 1.44.19, so a command that loaded a Bedrock suite and called
  nothing resolved them: a read-only tool of `digline-mcp`, such as
  `get_baseline`, among them. The region is still resolved at construction,
  without a client: from `region=`, from the configuration of boto3's
  session, `AWS_DEFAULT_REGION` or the profile, or off a client handed in,
  and a missing one is still refused there. The client is then built in that
  region by the first call, or by the target's and each judge's `preflight`,
  which a run asks before its first call. `configured_region` and
  `BedrockChat.build` are new; `BedrockChat.client` is now a property that
  builds the client the first time it is read.
- **The module docstring of `client.py` said what botocore does not.** It
  said that building a client touches no network because credentials are
  resolved on the first call. At botocore 1.44.19 they are resolved when the
  client is built. The no-region sentence no longer names the instance
  metadata, which botocore reads for a defaults mode and never for the region.

What does not move here: a `suite.toml` still constructs its target while the
suite is loaded, in the core's loader. With the client built on first use,
that construction resolves the region and nothing else.

## 1.7.1 — 2026-12-11

digline **1.7.1**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*:** what a page and a command say, what the source distribution
carries, and the image. No public name is added, removed or renamed, no
option, exit code or `--json` key moves, `SCHEMA_VERSION` stays 26 and
`OUTPUT_VERSION` stays 8. This tag publishes digline alone: no plugin's
version moved, and every plugin's floor, `digline>=1.5.0,<2` and
digline-mcp's `digline>=1.7.0,<2`, admits 1.7.1. digline-mcp's description
moved since 0.12.0, which is metadata, and reaches PyPI with its next
release.

What a first reading of `digline view` and the commands around it tripped on.

- **A partial measurement read alone says why.** Its page said *No reference
  to compare against* even with a reference promoted. It says *Not compared
  with the reference*: the measurement is partial, `compare` refuses it, and
  the suite run whole is what compares. The page also says the partial's
  configuration is its own, and why. On the run list its link reads *Read
  alone*, not *Compare*.
- **What `diff` reads a partial measurement beside**, said where it is read:
  the partial line of every reading, the `next:` line of `run` and the legend
  of `list` name another partial measurement at the same samples and floor.
  `diff`'s refusal of two runs under different rules ends with the command
  that makes them comparable, with `SUITE` for the suite's file, and for a
  partial measurement the command that takes its pair.
- **Recordings and Review on a suite with no capture source** answer a page
  that says what would be needed, where they answered 400 with the import's
  refusal.
- **No commit is not no repository.** A run that records no commit reads
  *no commit recorded* on the page, not *no git repository*, which was false
  in a repository with no commit yet, and *no commit* in `list`, not `-`.
- **`--samples` without a floor** is refused with the format and what a floor
  is: `--min-agreement 2/3` at three samples.
- **The comparison's tally is in words** (*got worse*, *not compared*, …), not
  the outcome identifiers, which stay in `--json`.
- **`diff` counts identical checks as *unchanged***, apart from those *within
  tolerance*; `diff --json`'s `within_tolerance` still counts both. The
  sentence on how an aggregate is read beside a partial measurement appears
  only where the runs carry one.
- **The cost line names a side that records no calls**: *not recorded*, and
  why, where it read *unknown*.
- **`run` ends on the page.** Its `next:` lines end with `digline view`, on
  every run that names a next step, and the README's quickstart and the
  Guide's first chapter end by opening it. The lines before it are as they
  were.
- **The register block follows the verdict** on the comparison page, where it
  stood under the bar, and opens by saying it is optional, with a link to
  [`register.md`](docs/register.md#from-the-page). ADR 0082 carries a dated
  note.
- **Case ids are links** to the case's history on the comparison, a run read
  alone, a diff and the suite's page. The document `digline report` writes
  marks them and links none.
- **[`docs/view.md`](docs/view.md) is written for the person at the page**:
  what each screen shows, the run list as it is, with an aggregate's column
  only where the suite declares one, and the reasons and records at the end.

Where an upgrade finds its notes.

- **The source distribution carries this file.** `digline`'s sdist held the
  sources, the tests and the docs, and not `CHANGELOG.md`: whoever upgraded
  from the package found no migration notes in it.
- **digline-mcp's description says where its notes are**: under the
  `digline-mcp` headings of this file, on the site or at the package's own tag,
  and not at the tag of the core it admits, which can predate its entry.

### The image

- **glibc is pinned from the security repository.** `libc6` and `libc-bin`
  at 2.41-12+deb13u6, from Debian 13's `trixie-security` (DSA-6693-1),
  without moving the base digest, as 1.5.3 pinned four packages. The image
  1.7.0 published carried 2.41-12+deb13u5, which sixteen open code scanning
  alerts of the image scan named on both platforms: eight CVEs, one of them
  high, a privilege escalation in programs that run setuid. The pins come
  out when the base carries this version.
- **No file in the image keeps a setuid or setgid bit.** The image 1.7.0
  published carried eleven, from the base and `git`: `su`, `passwd`, `chsh`,
  `chfn`, `gpasswd`, `newgrp`, `mount` and `umount` setuid root, and
  `chage`, `expiry` and `unix_chkpwd` setgid `shadow`. digline never gains a
  privilege, so the bits were surface for the next CVE of that kind and
  nothing else. The programs stay, without the bit, and the smoke test that
  runs before every push of the image fails on one left. A derived image that
  installs as root says `USER root`, which needs none of them.

### Seen working in a browser — not owed

- **None of the three walkthroughs was owed for 1.7.1, and none ran.**
  Nothing in the launch key, the hand-over or the promote form of
  `--allow-promote`, in the key, the forms, the lines under the buttons or
  the script that keeps them equal to the form of `--allow-record`, or in the
  launch form, the count, the ceiling, the state page at `/run` or the
  promote form's refusal of a partial measurement of `--allow-run`, changed
  since 1.7.0. Between `v1.7.0` and `64beacab`, `src/` moves in ten files,
  and no added or removed line names a form, a button, an input, a cookie,
  the launch key, the hand-over or the launch pages. What a person meets
  moved in words and links: a partial measurement's row links *Read alone*,
  case ids link to their history, and Recordings and Review on a suite with
  no capture source answer a page with no form where they answered `400`.
  The plan page's line on a partial measurement changed its wording, and
  `RELEASING.md` quotes it as 1.7.1 prints it.

## 1.7.0 — 2026-12-11

digline **1.7.0**. **`SCHEMA_VERSION` moves from 25 to 26 and the journal's
format from 3 to 4**, the schema train of [ADR 0080](docs/adr/0080-schema-train-26.md). Run
`digline migrate` on every stored run and reference: it removes each
per-case `"tolerance": 0`, which before 26 did not say whether a tolerance was
declared, and writes nothing else, so a migrated run reads as it did. A run
interrupted under 1.6 is finished by 1.6 or started again: a journal is a work
file and nothing migrates it. **`OUTPUT_VERSION` moves from 7 to 8**:
`outcome` on an aggregate's delta can now read `regressed`, `improved` or
`unchanged` where 7 read `not_compared` (below).

### Added

- **`digline suggest` reads what you rejected**, from `suite.rejected.toml`
  beside your suite, and proposes no check you rejected there with the same
  parameters; each check of a proposal now carries a `params_digest`
  comment to name it by ([ADR 0079](docs/adr/0079-what-the-person-rejected-from-a-proposal.md)).
- **The report's tally names the cases asked no check**, as *"cases asked
  no check"*, beside the cases not judged and the cases set aside, and only
  when there is one: a run with none reads as before. `RunTally` carries the
  count as `asked_nothing`, which defaults to `0`.
- **`explain` names the sample that disagreed even where another sample
  errored.** A folded verdict records which samples could not be judged, as
  `errored_at` in the run document, written only where one did
  ([ADR 0080](docs/adr/0080-schema-train-26.md) §3); `Score.errored_at`
  carries it. A run written before 1.7.0 says, as before, that which sample
  disagreed is not recorded.
- **A partial measurement: `digline run --case ID --samples N`.** A few cases,
  each at a sample count chosen at launch, without paying for the whole
  suite; `Suite.partial(cases=…, samples=…, min_agreement=…)` is the same
  derivation in Python, and the MCP server's `run` takes `cases`, `samples`
  and `min_agreement`. An id the suite does not declare, a suspended case, a
  floor the count cannot reach (then `--min-agreement` is mandatory), an
  `at_least` with another n and a canary under two samples are refused by
  name before the first call, at exit `64`, and never rescaled. The run
  document, `run --json` and each row of `list`'s JSON carry `partial: {cases,
  samples, suite_samples, suite_config_hash}`. `promote` refuses it, `view
  --allow-promote` included; `register` refuses it in `compare`'s sentence
  ([ADR 0082](docs/adr/0082-the-register-from-the-page-the-command-not-the-write.md) §3); `compare` refuses it and names `diff`, which
  pairs two at one sample count and one taken at the suite's count with a run
  of the suite, on the cases both judged; `where` and the estimate step over
  it; `list` marks it `%`, `log` excludes it from the spread as `partial`, and
  `report`, `explain` and `view` read it alone under a first line that says
  what it is. `run --resume` finishes a killed one as the same measurement
  ([ADR 0076](docs/adr/0076-a-partial-measurement.md)). From a program,
  `Run.partial` is a `Partial` from `digline.core`, `compare`'s refusal is
  `digline.host.refuse_partial`, and a promotion's is
  `digline.store.PartialMeasurementError`, all three on
  [the API page](docs/api.md#a-partial-measurement-run-case-and-samples).
- **Named timings inside a sample.** A target reports the milliseconds of a
  part of its sample under `Response.metadata["timings"]`, such as the one
  call that decides; the names a suite declares in `Suite.timings` are
  summarised on the run as `{samples, median_ms, max_ms}`, kept by the
  reference, and printed by `compare`, `diff`, `report` and `explain`, with
  `timings` on `compare --json` and `explain --json`. They move no exit code:
  `LatencyBudget(timing="decision")` is the floor, and a budget declared
  without `timing` keeps its identity. A name the suite does not declare stays
  on the recorded answer and is said once by `run`. A replay hands back the
  timings that were recorded
  ([ADR 0077](docs/adr/0077-named-timings-inside-a-sample.md)).
- **A partial measurement launched from the page: `digline view
  --allow-run --max-cost USD`.** A form under the runs offers the cases the
  suite declares and does not hold suspended, the samples and the floor; the
  first press plans and calls nothing, and says the plan of calls, the
  estimate, *an estimate, not a ceiling*, and the server's ceiling; the run
  starts only when the count of calls to the target typed back is the plan's,
  checked by `digline.host.count_refusal`, the function the MCP server's
  `acknowledge_calls` now asks too. One run at a time, in a thread of the
  server's, under its `--max-cost`, which a form cannot set; `/run` says the
  state, then the run alone and a `diff` against the newest partial
  measurement at the same samples, or the ceiling's sentence and the command
  that finishes it. No verdict and no exit code, and never the whole suite.
  The flag is refused without `--suite` and without `--max-cost`, `/run` is a
  404 without it and a 403 without the session, the start line names it, and
  the Claude Code plugin's hook asks before it. The runs page and a case's
  page mark a partial measurement `%`, and a case it did not choose reads
  *not chosen*. `digline run` and the page plan and make a run through one
  function, `digline.host.plan_run` and `run_planned`
  ([ADR 0081](docs/adr/0081-launch-and-a-proposals-numbers-changed-from-the-page.md)
  Part A).
- **The comparison page shows the `digline register` command**, one per
  disposition and none chosen, beside the bar of `digline view`'s comparison
  against the reference. The page writes no disposition and has no route for
  one: you run the command where you commit, and the reason goes in the
  commit's message
  ([ADR 0082](docs/adr/0082-the-register-from-the-page-the-command-not-the-write.md)).
- **A `one_of` check records its type**, `"check_type": "one_of"`, like every
  other check of digline's; held out of 1.6, because a reader at schema 25
  refused the whole run for a word it did not know.
- **[`docs/steps.md`](docs/steps.md), *Checks on the path an agent took*.**
  The support-agent example's refund that has to wait for an approval, asked
  of `Before`, `Never` under the example's `WhilePending`, `Subsequence`,
  `ToolsCalled`, `MaxSteps` and `ToolCalledWith` in turn. Each comes with the
  sentence it prints when the rule is broken, what the checks do not do, and
  what a sample that takes another path does to the verdict. Linked from
  `docs/agents.md`.

### Changed

- **`--run latest` is the newest run that measured the suite.** A re-judge
  and a partial measurement are stepped over, and the newest of each is named
  on stderr, *"a newer re-judge exists: KEY"*. Before, `latest` after a
  `rejudge` read the re-judge, and `compare --run latest` compared it with the
  reference; a re-judge is now read by the key `rejudge` prints
  ([ADR 0076](docs/adr/0076-a-partial-measurement.md) §3).
- **An aggregate whose count moved is compared on the cases both runs
  judged** ([ADR 0078](docs/adr/0078-the-aggregate-over-the-cases-both-runs-judged.md)).
  For precision, recall, accuracy, f1 and the pass rate, where a suite grew
  or a case could not be judged, `compare` recounts the aggregate on the
  cases both runs counted and judged, and that figure decides the outcome: a
  drop there reads `regressed` and **exits 1**, where 1.6 read
  `not_compared` and exited 0. A flip from pass to fail over the whole runs
  still exits 1. The line says both figures, *"On the 32 cases both runs
  judged: 0.937500 → 0.875000 (whole runs: 0.968750 over 32 → 0.886364 over
  44)"*, and what moved the count, *"2 added, 0 removed, 1 not judged in this
  run, 0 not judged in the reference"*. To do it, a run records each case's
  `label` and `group` and each aggregate's `over`; a reference written before
  1.7.0 records none, and its line says so and exits as before. An aggregate
  of your own is said and not recomputed. `compare --json` and `explain
  --json` carry the figure as `common`.
- **After `digline migrate`, a per-case tolerance of `0` written before
  1.7.0 reads as no tolerance.** Before schema 26 the document wrote `0`
  for a check that declared none and for one that declared `0`, and the
  migration removes it, so an uncertain verdict of a check that did declare
  `0` is held to the default margin of 0.05 when that run is read, as 1.6
  held it. A run made by 1.7.0 records `0` where `0` was declared.
- **`digline view`'s promote button reads *Keep as reference*** (in
  Italian, *Tieni come riferimento*), where it read *Make baseline*. It does
  what it did, under `--allow-promote` only, and `digline promote` keeps its
  name.

### Fixed

- **A tolerance declared `0` is no longer read as no tolerance** (#1062). A
  check that declares none now writes no `tolerance`, and one that declares
  `0` writes it, so an uncertain verdict is held to the default margin of
  0.05 only where no tolerance was declared, and to `0` where `0` was. A
  judge's tolerance is mandatory, so a judge declaring `0.0` is now held to
  `0`. The `--json` output still writes `0` where none was declared, and no
  suite's `config_hash` moves.
- **`diff` says that a pass against a fail was compared with no interval.**
  The row of a check one run passes and the other fails now adds that no
  interval was compared with it and that digline has no floor for a change of
  outcome ([docs/diff.md](docs/diff.md)). Where the head speaks of intervals,
  it now counts these changes of outcome too, so its clauses add up to the
  "favours" figure it opened with.
- **`promote` no longer says a case asked no check *could not be judged*.**
  Since 1.6.1 those words name a case where a check was there and could not
  answer. A run whose every case was asked no check is still refused, and the
  refusal now says no case had a check and names each case *(asked no
  check)*.
- **In this repository, a local build of the Java example no longer turns a
  test red.** The test that holds the two services to one shared prompt took
  the copy a build puts under `target/` for a second prompt; it now leaves
  the directories a build writes out.

### Seen working in a browser — all three walkthroughs, run

- **The walkthrough for `digline view --allow-run` ran before the tag, by
  Alessandro**, on 2026-12-11, between 07:43 UTC, when this release pull
  request's head `dcc3deb8` carried the walkthrough's steps, and 08:05 UTC,
  when the brief that cut this release said so; the exact time was not kept.
  In Google Chrome, one browser engine, its version not recorded, with digline
  imported from that head's checkout and not from `site-packages`. Steps 1 to
  8 went as the walkthrough in `RELEASING.md` describes them. The three
  refusals held: a wrong count of calls (step 4), the partial measurement
  promoted (step 7) and another browser (step 8) were each refused, nothing
  was written in the runs directory, and `git diff` of the baselines showed
  nothing.
- **The walkthroughs for `digline view --allow-promote` and `digline view
  --allow-record` ran before the tag, by Alessandro**, on 2026-12-11, in
  Google Chrome, its version not recorded, with digline imported from the
  checkout of this pull request's head `faf8dd71`; the exact time was not
  kept. They were owed: the launch key is now minted for `--allow-run` too,
  the refusal of a request with no cookie names its route, and the promote
  button reads *Keep as reference*. `--allow-promote`'s steps 0 to 6 ran on
  the quickstart with `--allow-record` beside it, so the store that promoted
  also switched the recorder, and the restart was refused on both routes.
  `--allow-record`'s steps 1 to 6 ran on a store recorded through the proxy
  from a local stand-in, and its steps 7 to 13 on a copy of that store taken
  before any write. No step called a model. Every step went as the
  walkthroughs in `RELEASING.md` describe them, and the seven that must fail
  were refused and wrote nothing: another browser promoting, the recorder
  switched with no cookie, the restart, the address opened twice, the two
  refusals of `--allow-record`'s step 5, another browser at its step 6, and
  another browser at the review.

## 1.6.1 — 2026-12-07

digline **1.6.1**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*:** it carries one fix and nothing else, which takes an exit code
back to what 1.5.3 gave on the same run. No public name is added, removed or
renamed, no option or `--json` key moves, `SCHEMA_VERSION` stays 25 and
`OUTPUT_VERSION` stays 7. This tag publishes digline alone: no plugin moved,
and every plugin's floor, `digline>=1.5.0,<2`, admits 1.6.1.

A correction to 1.6.0. No public name, option, `--json` key,
`SCHEMA_VERSION` or `OUTPUT_VERSION` moves.

### Fixed

- **A case asked no check is judged again, and `compare` exits `0` on it.**
  A check that reads its value from a key of `expect` is not asked of a case
  that does not declare the key, and a case whose every check is of that
  kind holds no verdict. 1.6.0 counted that case as one that could not be
  judged: `compare`, `report` and `explain` exited `2`, even against the
  run's own reference, and said *"1 of 2 cases judged, 1 could not be"*,
  where 1.5.3 exited `0` and said every case could be judged. Such a case is
  judged again, with an empty outcome, and the report's tally counts it as a
  case with no check under it, never as a pass. *Could not be judged* stays
  a case where a check was there and could not answer, and a run whose every
  case was asked no check still judged nothing and exits `2`. `digline run`
  and `promote` did not move. ([ADR
  0049](docs/adr/0049-a-run-that-judged-nothing-does-not-pass.md) §3, as
  amended and corrected 2026-12-07)

### Seen working in a browser — not owed

- **Neither walkthrough was owed for 1.6.1, and neither ran.** Nothing in
  the launch key, the hand-over or the promote form of `digline view
  --allow-promote`, and nothing in the key, the forms, the lines under the
  buttons or the script that keeps them equal to the form of `digline view
  --allow-record`, changed since 1.6.0. Between `v1.6.0` and `ed9c4d28`,
  `src/` moves in three files, `core/gate.py`, `core/declared.py` and a
  comment in `wire/contract.py`, and no added or removed line names a form,
  a button, a cookie, the launch key or the hand-over.

## 1.6.0 — 2026-12-07

digline **1.6.0**. **A minor, by the enumeration in `RELEASING.md`,
*Choosing the version*:** an exit code changes and `OUTPUT_VERSION` moves,
beside new public names and a new argument. No public name is removed or
renamed, and `SCHEMA_VERSION` stays 25, so nothing needs migrating. This tag
publishes digline alone: since each plugin's own tag only its tests and a
comment moved, and every plugin's floor, `digline>=1.5.0,<2`, admits 1.6.0.

Read off the same first use outside the project as 1.5.3, and off #829.
Each line below changes what a command says, which run it reads, what a
judge is asked, or, for #829, which code `digline run` exits with and what
`--json` holds. No public name is removed or renamed, and no option, `--json`
key or `SCHEMA_VERSION` moves. **`OUTPUT_VERSION` moves to 7**, for three
values that change meaning and one word, below, and `digline run` exits `2`
on a run whose every case holds an `error`. `digline` gains `PassRate` and
`Case`, read lazily, and `digline.core` gains `case_judged`; the type
`Outcome` gains the word `not_compared`, and `RecordedOutcome` an optional
field of that name. `digline.report` gains a public
function, `suspended_words`, `explain_text` a keyword argument, `stated`, and
a module, `digline.report.per_sample`. `digline.targets` gains
`RUBRIC_LANGUAGE_LINE`, and `JudgeBase` the class attribute
`default_language_line`. `digline.core` gains a check, `OneOf`, and a type,
`ExpectValue`, and `Case.expect` and `EvaluatorInputs.expect` widen from
text to text or a list of texts.

### Added

- **`one_of`: the answer is one of a list of labels.** `OneOf(choices=(…))`
  passes when the output is exactly one of them; `choices_from="labels"`
  reads each case's own list from `expect`, and `field="data.label"` reads
  a text out of a structured output by its dotted path, a path the output
  does not hold being an `error`. Exact, unless `case_sensitive=False`. In
  `suite.toml` as `type = "one_of"`. `pytest-digline` and the MCP server
  load a suite through the loader the command line uses, so neither needed
  a change; a test runs one through `pytest-digline`. Its verdicts record
  no `check_type` for now, so digline 1.5 reads a run that uses it: the word
  enters the vocabulary at the next change of schema. ([ADR
  0069](docs/adr/0069-an-expectation-per-case.md) §2, as amended and noted
  2026-12-06)
- **A case's `expect` may hold a list of texts.** A JSON or TOML array, read
  by `one_of`. An empty list, an empty text in it and a text listed twice
  are refused, naming the case. A check that reads one text meets a list as
  an `error`, never as a pass on its first text. A list's `expect_digest` is
  of its texts sorted, and a text's is unchanged.
- **`from digline import PassRate, Case`.** The two names a first suite
  writes, reached from the package itself; they are `digline.core.PassRate`
  and `digline.run.Case`, and the old imports still work. Read when first
  asked for, so `import digline.core` still loads the core alone. (#829)
- **`case_judged(case)`, in `digline.core`: one definition of a judged
  case.** A case is judged when it holds a verdict and none of its verdicts
  is `error`; a suspended case and an answer awaiting a person's verdict are
  not. `nothing_judged` and `unjudged_cases` both read it, and the view's row
  counts with `unjudged_cases`. ([ADR
  0049](docs/adr/0049-a-run-that-judged-nothing-does-not-pass.md) §3, as
  amended 2026-12-07; #829)
- **The metrics page shows a classifier with more than two classes**, read
  per class with `Accuracy(by_group=True)`, and says plainly that no
  aggregate records a confusion matrix between classes: which class a case
  went to in place of which is in its own verdict, not in an aggregate.

### Changed

- **`digline run` with the judge down on every case now exits as the
  headline says: `2`.** A check that passed beside a judge that raised left
  every case holding a `pass` and an `error`. `run` read the `pass` as
  *judged* and exited `0`, while `compare`, `report` and `explain` said *0 of
  4 cases judged* and exited `2`. One definition now answers both, so `run`
  says *None of the cases this suite measures was judged*, exits `2`, names
  no next command, and still writes the run; `promote` refuses it as before.
  A run with some cases judged still exits `0` from `run` and `2` from the
  commands that read it, as ruled on 2026-10-22. `head.nothing_judged` on
  `compare --json` is `true` on such a run, which is one of the reasons
  `OUTPUT_VERSION` moves to 7. ([ADR
  0049](docs/adr/0049-a-run-that-judged-nothing-does-not-pass.md) §3, as
  amended 2026-12-07; #829)
- **A delta whose denominator moved reads `not_compared`.** A run-level
  score over a moved count of cases, and a flip from `fail` to `pass` over
  one, read `regressed` or `improved` where the arithmetic pointed, beside
  `denominator_moved: true`, and were counted under no word. Their outcome
  is now `not_compared`, `counts` counts them under it on `compare --json`
  and in the report's tally, and `explain --json` gives their check facts
  that `kind`. `denominator_moved` stays. No exit code moves and no sentence
  is reworded. A program that matches on the outcome meets a seventh word:
  **`OUTPUT_VERSION` is 7.** The register's line gains
  `outcome.not_compared`, an added key under `REGISTER_VERSION` 1. ([ADR
  0012](docs/adr/0012-the-reading.md) §3, as amended 2026-12-07)
- **`compare` names the checks that improved**, under its first sentence, as
  it names the ones that got worse. The sentence counted *1 check improved*
  and the list below it named only regressions, so the improvement had to be
  looked for in `explain` or the report. They come last, after what could not
  be compared or judged, and count toward the twenty lines the terminal
  shows. `explain` already named them under *What moved*, and `compare --json
  full` already carried them among its `deltas`: neither moves.
- **`explain` says why a suspended case was set aside.** The terminal reading
  said the stated reason was not carried here, and the person who wrote it had
  to open the suite. It now closes the line with the reason the suite states,
  read off the run as the judge's words are; `explain --json` and the MCP
  `explain` carry none, and a redacted run keeps the old sentence. ([ADR
  0012](docs/adr/0012-the-reading.md) §4, as amended 2026-12-06)
- **`run`'s cost estimate reads the same series, and never a replay.** It read
  the suite's newest run, of whatever series and once a replay, which calls no
  target and was read as 0 USD. Where the run names a series, the run read is
  the newest of that series if the suite has one, else the suite's newest; a
  run that declares `rejudged_from` is never read, and a suite whose runs are
  all replays has no figure, with the sentence saying why. The line names the
  configuration of the run it read, always: *estimated from run `<key>`, of
  series nightly, configuration `<hash>`: …*. ([ADR
  0064](docs/adr/0064-a-runs-cost-estimated-before-and-capped-during.md) §1,
  and [ADR 0073](docs/adr/0073-the-cost-of-a-series-of-runs.md), as amended
  2026-12-06)
- **`compare` and `diff` say what a sample cost and took.** `compare` closes
  with this run's cost and time per sample, mean and median, from its recorded
  answers where it kept them, and the reference's mean cost from its bill. The
  line says in clear that the reference has only the mean, with no median and
  no time, because promotion keeps no recorded answer. What moved is read
  bill against bill. `diff` gives each run's means and medians, and what moved
  from the first to the second. Terminal text: no `--json` key carries it.
- **A check that failed in every sample keeps each sample's reason.** Where
  the samples failed for different reasons, the run, the report and `explain`
  said only *mean of 3 samples (0.000000, 0.000000, 0.000000)*. The reason now
  closes with what each sample said, as it already did where the samples
  disagreed, and `explain` lists the case under *What the judge said, where it
  failed every sample*, whether or not the run recorded answers. The reason
  stays where it is born, and the schema does not move.
- **A judge with no `language` writes its reason in the rubric's language.**
  With nothing to go by, a judge wrote its reasons in one language in one
  sample and another in the next. A judge that grades against a rubric now
  closes its instruction with *Write the reason in the language the rubric is
  written in; the score and the JSON shape are unchanged.* That is a new
  instruction, so **`score_prompt_digest` moves once**: the first `compare`
  under 1.6 against a reference judged before it says *judge changed*, as it
  does for a declared `language`, and promoted, the next one does not. A
  declared `language` replaces the line. The claim-counting judge has no
  rubric and is asked as before, so `claim_prompt_digest` does not move. ([ADR
  0068](docs/adr/0068-a-judge-set-up-in-the-suite-toml.md) §1, as amended
  2026-12-06)

### Examples

None of the lines above moves for these, and none of these moves digline.

- **`examples/support-agent`: an agent, its steps and its email.** A real
  model behind a plain loop with five tools, `lookup_order`, `check_policy`,
  `request_approval`, `issue_refund` and `send_email`, which are fake and
  deterministic and say so; digline answers no tool call. Four cases: a refund
  allowed, one over the approval limit, one past the window, one for more than
  was paid. The steps are held by `Before`, by `Never` asked where an approval
  came back pending, by two `Subsequence`s that let the lookups come in either
  order, by `ToolsCalled` on the path each case declares and by `MaxSteps`;
  the email by an `LlmRubric` in `Repeated`, with the noise measured over two
  live runs. The baseline is a live run on `claude-haiku-4-5`, 0.136 USD, and
  CI replays the model's recorded turns, keyed on each whole request, so a
  changed tool, prompt, case or judge question is refused rather than answered
  from the recording. The recording holds the question 1.6's judge asks, so
  on 1.5 the replay refuses the rubric.
- **[`docs/agents.md`](docs/agents.md), *digline for agents*.** The example
  told as three claims: the trajectory can change, the checks say what must
  hold, and the noise says when a difference is luck. Linked from the guide.

### Seen working in a browser — not owed

- **Neither walkthrough was owed for 1.6.0, and neither ran.** Nothing in
  the launch key, the hand-over or the promote form of `digline view
  --allow-promote`, and nothing in the key, the forms, the lines under the
  buttons or the script that keeps them equal to the form of `digline view
  --allow-record`, changed since 1.5.3. Between `v1.5.3` and `01256211`,
  measured on 2026-12-07, `src/` moves in 25 files, and no added or removed
  line names a form, a button, a cookie, the launch key or the hand-over.
  What `digline view` shows moves in one place: the count on the chip beside
  a refused promotion (`report/pages.py`) is now `unjudged_cases`, the one
  definition the headline counts with.

## 1.5.3 — 2026-12-06

digline **1.5.3**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*:** sentences that say more, and an image whose Debian packages
carry their security fixes. No public name is added, removed or renamed, no
option or exit code changes, `SCHEMA_VERSION` stays 25 and `OUTPUT_VERSION`
stays 6. This tag publishes digline alone.

**The surface, measured against `v1.5.2`** on `main` at `38a3e423`: the
derived JSON contract (`tools/contract_diff.py`) prints nothing, and its
control, `v1.4.0..v1.5.0`, prints 62 lines. In `src/` eight files moved, in
`cli/`, `host/`, `report/` and `wire/`, and none in `core/` or `store/`. The
functions added without a leading underscore, `failure_bound`,
`unfailed_lines`, `unjudged_clause`, `unjudged_counts`, `where_title` and
`where_replay`, are in no `__all__`. Nothing under `packages/` moved.

Read off a hand-written, multi-turn agent with a suite of its own: what its
author met on the way, said where it was met. Each line below changes what a
command says, and none changes an exit code, an option, a public name, a
`--json` key, `SCHEMA_VERSION` or `OUTPUT_VERSION`.

- **`explain` names the whole `report` command** where it cuts an answer.
  It printed `digline report --run <key>`, which `report` refuses without a
  suite and a locale. The line now names `--suite`, the key, `--locale` and
  `--out`, and the root or tenant the reading was given, as `run`'s next line
  names `report`.
- **`where` says nothing of an import on a suite never imported.** *Nothing
  to do* read *the last import read the recordings up to no import yet*, in
  both languages. Without an import the sentence names the cases and the
  newest run's exit code and stops.
- **Runs at another schema are counted, not called missing.** `run`'s cost
  estimate said *this suite has no stored run* and `where` said *this suite
  has never run* over a suite whose every run was at the schema before. The
  estimate now says how many runs, at which schema, and that `digline migrate`
  makes them readable. `where` stays in `never_run`, with its own title and
  sentence, and its command is `digline migrate`. Its `--json` carries the
  same `state`, with that sentence in `next.say` and that command in
  `next.command`.
- **`where` says when the newest run is a replay.** After a `rejudge`, the
  replay is the newest run, and `where` could read *nothing to do* while the
  newest run that asked the target got worse. The sentence now says the run
  is a replay of which run, and what the newest run that measured exits,
  compared with the reference where one stands. The state is still read from
  the replay, as `--run latest` reads it (ADR 0015 §8).
- **`compare --run latest` names a run made under another configuration.**
  One line on standard error, in the locale asked for, gives `latest`'s
  configuration hash and the suite's in force. The comparison and its exit
  code do not move. A key typed out is not warned about.
- **The cost estimate says which series and configuration it read.** It still
  reads the suite's newest run (ADR 0064 §1). It now says that run's series,
  and where this run asks for another, both series. Where the two
  configurations differ, it gives both hashes.
- **A denominator moved by the judge says so.** Where two run-level figures
  counted a different number of cases only because the judge could not
  judge a different number on each side, the line after *are not a movement
  of one another* says that the difference is those cases, with the two
  counts. It is said in `compare`, `explain` and the report. Without it, the
  line read as a suite that had grown.
- **What passing every sample does not rule out.** In the report, in both
  languages, and in `promote --check`, before its closing line. Where every
  measured case passed every check in every sample, *N of N samples passed*
  comes with the per-sample failure rate that does not exclude at 95 %. The
  cases that did come in a line of their own, grouped by their sample count.
  The bound is the exact one for no failure seen, `1 - 0.05^(1/N)`. The rule
  of three, `3/N`, approximates it, and is above it for every `N`.
- **`promote -h` says that `--exclude` is refused on a run with run-level
  checks.** `docs/guide.md` and `docs/api.md` already said it, and the help
  did not.
- **Documentation.**
  - `docs/rejudge.md`: a structured answer or a conversation is held in the
    run file as JSON text inside `output`, beside its `kind`.
  - `docs/metrics.md`:
    - a different threshold per group takes a suite per group;
    - a classifier with more than two classes is read with `PassRate` and
      `by_group=True`, with an example and no confusion matrix.
  - `docs/explain.md` quotes the new form of the cut line.

### The image

- **Four Debian packages are pinned from the security repository.**
  `libssl3t64`, `openssl` and `openssl-provider-legacy` at
  3.5.10-1~deb13u1, and `libzstd1` at 1.5.7+dfsg-1+deb13u1, from Debian 13's
  `trixie-security`, without moving the base digest. The image 1.5.2
  published carried the versions before them, which forty open code scanning
  alerts of the image scan named on linux/arm64. The pins come out when the
  base carries these versions.

### Seen working in a browser — not owed

- **Neither walkthrough was owed for 1.5.3, and neither ran.** Nothing in
  the launch key, the hand-over or the promote form of `digline view
  --allow-promote`, and nothing in the key, the forms, the lines under the
  buttons or the script that keeps them equal to the form of `digline view
  --allow-record`, changed since 1.5.2. Between `v1.5.2` and `38a3e423`,
  measured on 2026-12-06, `src/` moves in eight files. What `digline view`
  shows moves in text alone: the heading and the sentences of the *where*
  and state pages (`cli/recorder_pages.py`), and the report's block on what
  passing every sample does not rule out (`report/render.py`). No line of
  the diff touches a form, a button, a cookie, the launch key or the
  hand-over.

## 1.5.2 — 2026-12-05

digline **1.5.2**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*:** notes that say more, a refusal of a count nobody can produce,
and the release itself pinned and attested. No public name is added, removed
or renamed, no option or exit code changes, `SCHEMA_VERSION` stays 25 and
`OUTPUT_VERSION` stays 6. This tag publishes digline alone.

**The surface, measured against `v1.5.1`** on `main` at `98ebb11a`: the
derived JSON contract (`tools/contract_diff.py`) prints nothing, and its
control, `v1.4.0..v1.5.0`, prints 62 lines. In `src/` two files moved,
`core/ratio.py` and `run/suite.py`; the functions added are private, and the
one constant, `COUNT_DIGITS` in `digline.core.ratio`, is in no `__all__`.
The one input this release refuses that 1.5.1 accepted is an `at_least`
count written with more than six digits, below.

- The shape notice now tells you which checks need a class `KIND` and which
  need `judged=True` or `judged=False` on the instance. For a `Repeated`
  check it names the outer check and points to the declaration on the inner one.
- Under `--names project`, the note about a tolerance that covers every
  movement names a per-case check by the token its served verdict carries,
  as the shape notice does. It named a per-case check whose name holds
  `[group=…]` by the rule for an aggregate, so the two notes named one check
  by two different tokens. An aggregate is named as before. (#1106)
- The note about a check that judges no case names it the same way under
  `--names project`: by the token its served verdict carries, never by the
  rule for an aggregate.
- `docs/mcp.md` and `docs/pytest.md` say that the shape notice also names a
  wrapper that should expose `judged=True` or `judged=False`.
- The GitHub release of this version carries `v<version>.intoto.jsonl`, a
  SLSA provenance of the files the tag put on PyPI, beside the signatures it
  already carried. `RELEASING.md`, *Provenance on the GitHub release*, says how
  to verify it with `slsa-verifier`.
- The official image upgrades its `pip` from a file that names the sha256 of
  the wheel, so the build refuses any other file under that version.
- When a tag is published, the checks that install what it built take every
  third-party dependency at the version and hashes `uv.lock` holds, under
  `pip install --require-hashes`, and no longer the newest the index serves.
  The newest are still installed on every pull request. `RELEASING.md`,
  *Every install in `publish.yml` is pinned to its bytes*.
- `at_least` refuses a count written with more than six digits in either
  number. One with more than 4300 digits raised Python's own `ValueError`
  instead of digline's refusal.

### Seen working in a browser — not owed

- **Neither walkthrough was owed for 1.5.2, and neither ran.** Nothing in
  the launch key, the hand-over or the promote form of `digline view
  --allow-promote`, and nothing in the key, the forms or the lines under the
  buttons of `digline view --allow-record`, changed since 1.5.0, the last
  release that ran both. Between `v1.5.1` and `400db600`, the tree this
  release is cut from, `src/` moves in two files, `core/ratio.py` and
  `run/suite.py`, measured on 2026-12-05; neither builds a page of `digline
  view`.

## 1.5.1 — 2026-12-04

digline **1.5.1**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*:** two security repairs, nothing added. No public name is added,
removed or renamed, no option or exit code changes, `SCHEMA_VERSION` stays 25
and `OUTPUT_VERSION` stays 6. This tag publishes digline alone: digline-mcp's
repair, below it, is released as 0.11.1 on a tag of its own.

**The surface, measured against `v1.5.0`** on `main` at `51503b6b`: the
derived JSON contract (`tools/contract_diff.py`) prints nothing, and its
control, `v1.4.0..v1.5.0`, prints 62 lines. In `src/` two files moved,
`host/layout.py` and `wire/promotion.py`, and the one function added is
private.

Both repairs were found by the release delta-pass over 1.5.0's own new
surface, before the announcement round.

- **Security:** **`promote --check --json` writes a hostile name escaped.**
  It was the one document of `digline.wire` built without `neutralised()`. A
  case id, a check name or an exclusion holding a right-to-left override
  (U+202E) came back raw out of a JSON parser, and one holding a tag character
  (U+E0041) made output a JSON parser refuses. It is now escaped as every
  other `--json` document is.
- **Security:** **a shared file is refused under a root spelled in another
  case.** A path in `digline.toml`'s `shared` that named a root's directory in
  another case, `Inst/B/notes.md` beside the root `inst/b`, passed the rule
  that a shared file belongs to no root on a filesystem that folds case, as
  macOS's and Windows's do by default: the check compared the text alone. It
  asks the filesystem now, for that rule and for a root declared inside
  another. ([ADR 0070](docs/adr/0070-the-perimeter-and-the-root.md) §2)

### Seen working in a browser — not owed

- **Neither walkthrough was owed for 1.5.1, and neither ran.** Nothing in
  the launch key, the hand-over or the promote form of `digline view
  --allow-promote`, and nothing in the key, the forms or the lines under the
  buttons of `digline view --allow-record`, changed since 1.5.0, the last
  release that ran both. Between `v1.5.0` and `17077979`, the tree this
  release is cut from, `src/` moves in two files, `host/layout.py` and
  `wire/promotion.py`, measured on 2026-12-04; the second builds `promote
  --check --json`, which neither page calls.

## digline-mcp 0.12.0 — 2026-12-11

A minor: `run` takes three parameters more, and the floor rises to a new
minor of the core, `digline>=1.7.0,<2`. No tool is added or removed.
Published by the tag `digline-mcp-v0.12.0`.

- **`run` takes `cases`, `samples` and `min_agreement`**: a partial
  measurement, as `digline run --case ID --samples N`, derived from the
  suite by `Suite.partial` and refused by name before the count is asked.
  The count `acknowledge_calls` must equal is the partial measurement's, and
  `run`'s answer carries `partial`, its cases named by tokens under `--names
  project`. `min_agreement` without `cases` or `samples` is refused.
  ([ADR 0076](docs/adr/0076-a-partial-measurement.md))
- **`compare` refuses a partial measurement**, on the run and on the
  baseline, in the command line's sentence, which names `diff`.
  ([ADR 0076](docs/adr/0076-a-partial-measurement.md) §3, §5)
- **`acknowledge_calls` is checked by `digline.host.count_refusal`**, moved
  into the core from this server, which `digline view --allow-run` asks too.
  The sentences are the ones this server said before.
  ([ADR 0081](docs/adr/0081-launch-and-a-proposals-numbers-changed-from-the-page.md) §4)

## digline-mcp 0.11.1 — 2026-12-04

A patch: the repair of an advisory and a log line, no tool, parameter or key
moved. The floor stays `digline>=1.5.0,<2`: the repair needs no change in
the core, and works beside any digline it admits. Published by the tag
`digline-mcp-v0.11.1`.

Found by the release delta-pass over 1.5.0's own new surface, before the
announcement round.

- **Security:** **a case id no longer crosses under `--names project` in
  `where`** (advisory [GHSA-333p-3wrq-vcc9](https://github.com/digline/digline/security/advisories/GHSA-333p-3wrq-vcc9)).
  1.5.0 added `cases_added` and `cases_removed` to `where`, and the
  sentence in `next.say` that lists them, and under `project` they named the
  cases in clear: the name table was asked to mint nothing. They are the
  cases' tokens now, and the sentence is composed from them.
  ([ADR 0054](docs/adr/0054-the-names-a-server-lets-out.md) §7, §8)
- **The server's log shows a control character in a suite's file name**
  rather than obeying it, in the note on a slow import and in the one on a
  directory git does not ignore.

## 1.5.0 — 2026-12-04

digline **1.5.0**, a minor: new arguments, options and public names, and no
public name removed or renamed. A judge can be asked for its reason in a
language (`JudgeBase(language=…)`, a fifth key of a judge's table in a
`suite.toml`), and the digest of an instruction that declares one moves. A
case can say what it expects of a check, by name (ADR 0069). A
`digline.toml` says where digline lives in a repository and which files a
root shares (ADR 0070). A command that does not call the target says when
the suite was slow to import (ADR 0071). A reference that does not pass its
own checks is said at promotion and on every comparison, and `promote
--exclude` takes a case the suite still declares (ADR 0072). A series of runs
is named, read and capped (ADR 0073), and reviewed answers carry over a
setup change as questions (ADR 0074). `where` gains the states and keys
below, and `--json` the keys below, all added under `OUTPUT_VERSION` 6.
`SCHEMA_VERSION` stays 25, so nothing needs migrating. A store of your own
implements what the `ResultStore` protocol gains, below. This tag
publishes digline alone. digline-anthropic, digline-openai, digline-bedrock,
digline-mcp and pytest-digline, below, are released each on its own tag
after this one, with their floors at `digline>=1.5.0,<2`.

- **Reviewed answers carry over a setup change, as questions.** `digline
  record import --carry` writes, for every answer the cases file holds as
  reviewed under an earlier setup, the setup in force's newest answer to the
  same question, awaiting a verdict, with `metadata.carried_from` and the
  earlier answer's held-out membership. No verdict is carried: the judge
  judges the new answer first and a person reviews it blind, and the review
  page shows it alone. The earlier reviewed answer stays in the file as it
  was. A question the setup in force never answered is named and not
  carried, and standard error says how many were carried, how many have no
  answer and how many were already reviewed under the setup in force. A
  file with no reviewed answer under an earlier setup is refused, exit 64.
  Only answers the setup in force gave are imported, as before.
  ([ADR 0074](docs/adr/0074-reviewed-answers-after-a-setup-changed.md))

- **A series of runs has a ceiling.** `digline run --series NAME` names the
  series a run belongs to, written in `Run.metadata` as `--meta series=NAME`
  writes it. `--max-cost-series USD` adds up what the series' finished runs
  spent before the first call: at or above `USD` the run is refused, exit
  64, with what was spent, the ceiling and what is left, and nothing is
  called; otherwise what is left is the run's own `--max-cost`, or the
  `--max-cost` given where that is lower, said either way, and a stop during
  the run is ADR 0064's, exit 2. A run that did not finish wrote no document
  and is in no sum, and the sentence says so. MCP's `run` takes `series` and
  `max_cost_series`, read before the count it asks for. A run without the
  options is unchanged.
  ([ADR 0073](docs/adr/0073-the-cost-of-a-series-of-runs.md))

- **`where`, `explain` and the suite's page say what a series has spent.**
  For the series the run they read names, its finished runs, their spend
  added up, and how many runs of the suite did not finish and so are in no
  sum, in English or Italian. `where --json`, `explain --json` and the MCP
  server's `where` and `explain` carry it as `series`, `{name, runs, usd,
  every_cost_known, unfinished_runs}` or `null`, an added key under
  `OUTPUT_VERSION` 6; under `--names project` it is `null`.
  ([ADR 0073](docs/adr/0073-the-cost-of-a-series-of-runs.md) §3)

- **A reference that does not pass its own checks is said, at promotion and
  on every comparison.** `compare` reads movement, so a case that failed in
  the reference and fails again reads as unchanged, and *Nothing got worse.*
  with exit 0. `promote`, `promote --check` and `digline view` beside its
  promote button now name the cases and run-level checks the reference does
  not pass; `--check --json` carries them as `failing`. On every comparison
  the headline says *"The reference itself does not pass N cases and M
  run-level checks: …"*, naming the cases, and which of the cases added since
  the reference this run fails. `explain`, the report in either language and
  the state page say it too. `--json` and the MCP server's `compare` carry
  `reference_failing_cases`, `reference_failing_checks` and `added_failing`,
  and the names under `full`, as added keys under `OUTPUT_VERSION` 6. A
  warning, never a refusal: no exit code moves.
  ([ADR 0072](docs/adr/0072-promoting-a-case-that-does-not-pass.md))

- **`promote --exclude` takes a case the suite still declares.** Where the
  case measures the system, one a person disagrees with the judge about, it
  stays declared, run and measured, and leaves that reference only, recorded
  by name, person and time as any exclusion. `compare`, `explain` and the
  report name it as measured in the run and not in the reference, never
  among the cases added, and `compare --json full` carries
  `excluded_measured`. A reviewed answer, a canary or a calibration case the
  suite still declares is still refused, by name. A run with run-level
  checks still excludes nothing. `SCHEMA_VERSION` does not move.
  ([ADR 0072](docs/adr/0072-promoting-a-case-that-does-not-pass.md) §3)

- **A command that does not call the target says when the suite was slow
  to import.** Every command that reads a `suite.py` imports it, and
  whatever its top level builds, every command builds: `list`, `compare`
  and `explain` too. Where the import, or that of the module `--target`
  names, took more than five seconds, a command other than `run` says so on
  standard error, with the module, the duration and the page that shows how
  to build the target at its first call. It is measured as a duration, and
  never enters a `--json` or a report. Found on a hand-written multi-turn
  agent in Python with a suite of its own, whose suite built an index at
  import. ([ADR 0071](docs/adr/0071-the-commands-that-do-not-measure-and-the-target.md))

- **`digline.toml` says where digline lives in a repository.** At the
  repository's top and committed, it declares each root, a directory that
  holds a `.digline/`, as `[[root]]` with a `path`. Every command finds it by
  climbing from where it was started to the first directory holding `.git`,
  and reads only the launch directory outside a repository. Without
  `--root`, a command uses the declared root it was started in, or the only
  one the file declares; started outside several, it exits 64 and names
  each. `digline where` answers once per root instead, and in `--json` with
  a document of its own, `where_roots`, added under `OUTPUT_VERSION` 6.
  `--root` given wins, and says so on standard error where the file declares
  other roots. A repository without the file behaves as before, the root
  being the working directory. The MCP server's `--root` stays required, and
  it reads no file to choose a root. Found on a hand-written multi-turn agent
  in Python with a suite of its own, whose instances each kept a store two
  levels below a top that showed none.
  ([ADR 0070](docs/adr/0070-the-perimeter-and-the-root.md),
  [the page](docs/repository.md))

- **A root can record files it shares with other roots.** `shared = [...]`
  in a root's entry names files outside it, in the repository and under no
  declared root, and each is refused by name where it is not. A suite of that
  root may declare one as an artifact or pin it, in either format, and the
  run records it under `repo:/<path from the top>`, a key that never climbs
  with `..`, so promotion takes it and `compare` and `diff` name it when it
  changes. The rule of ADR 0042 is otherwise unchanged: any other file
  outside the root is refused before it is read. A path does not say what a
  file holds, so a shared file that carries one instance's data is filed
  under every instance that names it; the page says so. `SCHEMA_VERSION`
  does not move, and no `config_hash` does.

- **A check can read what each case expects of it, by name.** A case
  declares `expect`, a mapping of names to text kept apart from `vars`, and
  `Contains(needle_from="must")`, `NotContains(needle_from=…)`,
  `Affix(affix_from=…)` and `LlmRubric(rubric_from=…)` read their value from
  it: one check, a needle per case. In a `suite.toml` it is
  `needle_from = "must"` on the check and `"expect": {"must": "…"}` in the
  cases file. A case that declares no value is not asked the check, and the
  line before the run says so; an aggregate over the check counts it as
  *N not asked*, never as suspended. A calibration case or a reviewed answer
  that would meet such a check without the key is refused by name. The
  key's name is part of the check's identity and `config_hash`, the values
  are part of neither, and no identity of a check declared without a `_from`
  moves. The verdict records a digest of the value it read, which never
  crosses a redaction or a projection, and `compare` and `diff` say *the
  case's expectation changed* where the two digests differ, with
  `expectation_changed`, `expectations_changed` and `expectations_unread` in
  `--json`, keys added under `OUTPUT_VERSION` 6. `SCHEMA_VERSION` does not
  move. Found on a hand-written multi-turn agent in Python with a suite of
  its own, whose every case expected something different.
  ([ADR 0069](docs/adr/0069-an-expectation-per-case.md))

- **The estimate before a run is scaled on cases times samples.** It read
  the newest stored run per case and scaled it to the cases this run calls,
  so a suite measured at one sample a case and run at three printed the
  same figure, a third of what the run went on to spend. The samples a
  case asked for are read off that run's bill, its target calls over its
  cases, and the sentence names both products where either side sampled:
  *its 0.2400 USD over 3 cases × 2 samples scaled to 3 × 6*. A bill whose
  calls do not divide by its cases, or a run that called no target, says
  no sample count, and the sentence says the figure is not scaled to this
  run's samples. Found on a Java application with a judged suite.

- **A band of width zero no longer covers its own threshold.** A check
  whose samples all scored the same, on the threshold, read as *on the
  line*, decided by the draw: three samples of 1 against a threshold of 1.
  No draw could have said otherwise, so it is not counted there.

- **After a run with no reference, `next` names `report` before
  `promote`.** A promotion keeps the run as what every later run is held to,
  and the one line printed was the promotion: the first reference of a
  hand-written multi-turn agent in Python was promoted before anybody had
  read it. Now two lines, in the order to type them:

  ```text
  digline: next: digline report --suite suite.py --run latest --locale en --out report.html  # read it before you promote
  digline: next: digline promote --suite suite.py --run latest --replacing none  # keeps this run as the reference
  ```

  A run `promote` would refuse is still followed by `explain` alone.

- **The report says what the run cost, in its header.** A row beside the
  code version, the target's line and the judge's in USD: *Cost of this run:
  target 0.01357 USD · judge 0.002 USD*. The bill was printed by `run` on
  the terminal of whoever ran it and nowhere a reader of the report would
  meet it. A line reads *unknown* where the run recorded no bill, or where a
  call on it was not priced, because a partial sum would read as the cost.

- **A sampled verdict whose samples all said the same says that.** Where
  every sample judged and gave one reason, the verdict's reason is that
  reason, not *mean of 3 samples (1.000000, 1.000000, 1.000000)* with the
  reason after it or nowhere. The mean stays on the score and the samples
  beside it. Samples that said different things, or one that could not
  judge, keep the sentence they had. A comparison is unaffected: a reason
  is no part of a check's identity or of what `compare` decides on. Found
  on a hand-written multi-turn agent in Python, whose every sampled reason
  read as a mean.

- **`where` has a state for a suite with runs and no reference, *No
  reference yet*.** It read *Nothing to do* on a suite whose runs were held
  to nothing. The next step is to read the runs, pick the one at the
  median and promote it, and the command shown is `digline list`. *Nothing
  to do* now needs a reference. Thirteen states, where there were twelve.
- **`where` names the cases that moved, and which way**, in *The newest run
  was made with other cases* and *N answers from a new setup*: those the
  suite declares and the newest run lacks, and those the run holds and the
  suite no longer declares. It gave a count. `--json`, and the MCP server's
  `where`, carry them as `cases_added` and `cases_removed` in those two
  states, an addition under `OUTPUT_VERSION` 6.

- **`compare` says what improved, beside what got worse.** The headline
  counts the checks that improved, *2 checks improved.*, after the
  regressions, and in Italian too; silent at zero. Two regressions read the
  same over a run that improved two checks and one that moved none. The
  report and `--json`'s `sentence` carry the same headline.
- **Two runs made at different commits say so.** `compare`'s headline:
  *The two runs were made at different commits (a1b2c3d4e5f6 → 0f9e8d7c6b5a).*,
  the reference's first; `diff`'s header: *… (a1b2c3d4e5f6 vs 0f9e8d7c6b5a)*,
  in argument order, as every pair in a diff is. Twelve characters of each
  commit, with its dirty mark. Nothing where either run recorded no commit.

- **`promote` says what it compared.** Under *baseline set to*, one line:
  *compared: the run's checks and judge with the suite's in force, by their
  configuration hash, and they match; the target's configuration is the
  one the run recorded, not read again*. A promotion read as a check of the
  whole system, and the target's configuration is not one of the things
  it holds the run against.

- **A tolerance written as a fraction of cases is said when the count
  moves.** `tolerance="2/21"` on an aggregate reads as two cases of
  twenty-one, and it is a share: over 27 counted cases it allows 2.57. Where
  the run counts another number than the fraction's denominator, `compare`
  says so on standard error: *accuracy: tolerance 2/21 over 27 counted
  cases. Written as a fraction of 21 cases, it allows 2.57 of these 27, not
  2.* It moves no exit code. The aggregate keeps the fraction as written, in
  `tolerance_written`, outside its identity and the configuration hash.
  Found on a Java application with a judged suite.

- **`compare`'s line about the agreement floor names the checks and the
  sides.** *the agreement floor is not recorded* left a reader asking which
  check, and on which run. It now reads *the agreement floor of rubric,
  tone is recorded in neither this run nor the reference, so it cannot be
  compared*: the floor is the suite's `min_agreement`, one value over every
  sampled check, and no run document records it, so it is never one side.

- **A suite that grew no longer reads its aggregates as a movement.** An
  aggregate counted over more cases than the reference, because cases were
  added, was compared as a rise or a fall: a reference of 26 cases against a
  run of 38 read *2 checks got worse* and exited 1, on a hand-written agent
  with a suite of its own. Two scores over different case sets are not a
  movement (ADR 0012 §3, amended), so they are now *not compared*: *Measured
  over 38 cases here and 26 in the reference, so 1.000000 and 0.842105 are
  not a movement of one another.* They count in no outcome and move no exit
  code, until a reference that holds the new cases is promoted. A flip from
  `pass` to `fail` is still a regression.

- **`digline promote --check` says what a promotion would do, and writes
  nothing.** The run, the reference it would replace, how many cases and
  checks the reference would hold, and the configuration hash in force beside
  the run's; or the refusal `promote` would give first, by its class's name
  and with its sentence. Exit 0 where it would write, 1 where it would refuse,
  64 where the question could not be asked (no such run). Every condition is
  asked, the moved reference included, because `--replacing` is typed. The
  target is loaded as `promote` loads it: the configuration hash in force is
  over its declared price. On the command line only: ADR 0011 §1 does not
  admit it as an MCP tool.
- **`promote --check --json`**, a document of its own under `output_version`
  6: `tenant`, `suite`, `run`, `replacing`, `cases`, `checks`, `config_hash`,
  `run_config_hash`, `excluding`, `accepting_pins`,
  `accepting_contradictions`, `would_write` and `refusal` (`null`, or `name`
  and `message`). Added keys, so `output_version` does not move. All but
  `would_write` are the keys of a `promote --json` to come; `promote` itself
  has no `--json` today, and `--json` without `--check` is refused.
- **Breaking for a store of your own:** the `ResultStore` protocol gains
  `check_promotion`, `promote_baseline`'s arguments less `promoted_at`, which
  raises what the promotion would raise first and returns the reference it
  would write, writing nothing. `digline.host.check_promotion`,
  `PromotionCheck` and `PROMOTION_REFUSALS` are new, and `docs/api.md`
  documents them under *Asking first*.

- **`PassRate`, an aggregate that needs no label.** `PassRate(over=…,
  threshold=…, tolerance=…)` is the share of counted cases in which the
  named check passed; `pass_rate` in `suite.toml`. A case the check could
  not judge is counted as not passed, and the reason says so: *"1 could not
  be judged and counts as not passed"*. Suspended cases, canaries,
  calibration cases and reviewed answers are left out, as for `Accuracy`.
  The count is written as `considered`, so a reference counted over another
  number of cases is not a movement. `by_group`, the tolerance and fractions
  work as on the other aggregates. The report says the counted errors in
  English and Italian. Until now a pass rate was written as every case
  labelled `positive` with `Accuracy`; `docs/api.md` replaces that recipe.
  For a rate over every check of a case, name as `over` a check of your own
  that combines them (digline ships none), or declare one `PassRate` per
  check.

- **`explain` shows the answer under the judge's words.** Under *What the
  judge said, where its samples disagreed*, the terminal reading shows the
  answer the target gave in the sample that disagreed, where the run recorded
  it (`record_responses`), cut at 600 characters with *"… (N chars more; the
  whole answer: digline report --run KEY)"*. Where a case recorded one answer
  it is that one; where each sample's score lines up with its answer, the
  answers on the minority side, every one where the two sides are even;
  where a sample could not judge, the scores no longer line up and every
  answer is shown, numbered, under *"which sample disagreed is not
  recorded"*. Where the run recorded answers, a new heading, *What the judge
  said, where it failed every sample*, gives each case a judged check failed
  in every sample, with the reason and the first answer. Where no answer was
  recorded, one line says so. A structured answer is shown as the compact
  JSON the run holds. No fact carries the answer: `explain --json`, the MCP
  `explain` and the report do not (ADR 0012 §4, as amended 2026-12-01).
  Found in a Java application with a judged suite.

- **A judge can be asked for its reason in a language.** `language` is a
  fifth key of a judge's table in a `suite.toml`, and `JudgeBase` takes
  `language=`: a name of one line, letters, spaces and hyphens, at most 40
  characters, refused by name otherwise. Declared, the judge's instruction
  closes with one line, *"Write the reason in Italian; the score and the
  JSON shape are unchanged."*, exported as `LANGUAGE_LINE`; its digest in
  `judge_config` moves and `language` is recorded beside `temperature`, so
  the first `compare` against a reference judged without it says the judge
  changed, once. Undeclared, the instruction and its digest are as before.
  The language is never guessed from the rubric (ADR 0068 §1, as amended
  2026-12-01). The plugins' judges pass it from their next releases, below.
  Found in a Java application with a judged suite.

- **`where` compares the newest run with the reference.** Where a reference
  stands and the newest run exits 0, `where` reads the exit code `digline
  compare` would return for it, by the same functions, and writes it
  nowhere. Not 0 is a new state, *Worse than the reference*: *"the newest
  run, compared with the reference, exits 1: N check(s) worse"*, with
  `digline compare --run latest`, shown and never run; 0 stays *Nothing to
  do*. Both carry `compared_exit_code` in `--json` and over MCP, a key added
  under `OUTPUT_VERSION` 6. The target as it is now is not compared with the
  one the newest run measured (ADR 0066 §1, as noted 2026-12-01). Where a
  reference stands, `where` now reads it, so a reference that needs
  `digline migrate` gets the refusal `digline compare` gives, where `where`
  said *Nothing to do*.
- **`where` without `--suite` lists the suites that have run** on a tenant
  with no recording, where it said *Nothing recorded yet*: *Runs, and no
  recording*, each suite with its runs, its newest exit code and, where a
  reference stands, the comparison with it, read without the suite's file;
  `suites` in `--json`. *Nothing recorded yet* holds only for a tenant with
  no recording and no run. `digline view` without `--suite` says the same.

### Seen working in a browser — both walkthroughs, run

- **The walkthroughs for `digline view --allow-promote` and `digline view
  --allow-record` ran before the tag, by Alessandro**, between 2026-12-03
  18:04 UTC, when `main` reached `aa12e8ef`, and 2026-12-04 07:19 UTC, when
  the brief that cut this release said so; the exact time was not kept. In
  Google Chrome 158.0.8127.89 on macOS (arm64), one browser engine, on
  `main` at `aa12e8ef`, the tree this release's two pull requests start
  from, and whose `src/` they do not change. `--allow-promote`'s steps 0 to 6,
  and `--allow-record`'s 1 to 13, the review's two presses among them, the
  blind verdict and step 13, the revision after it. Every step went as its
  walkthrough in `RELEASING.md` describes it.

## digline-anthropic 0.11.0 — 2026-12-04

A minor: the judges take a new argument, and the floor rises to a new minor
of the core, `digline>=1.5.0,<2`. Published by the tag
`digline-bedrock-v0.10.0`, with digline-bedrock 0.10.0, whose range of this
package it moves.

- **The judges send no prefill to a model that refuses one.** They put `{`
  in the model's mouth by default, and every current model but Claude Haiku
  4.5 answers that with a 400, *does not support assistant message
  prefill*: every judging call failed, on a hand-written multi-turn agent in
  Python judged with a current model. The default is now the brace where
  the model takes a prefill and none where it does not, by a table beside
  the prices, `NO_PREFILL`. The table was read from Anthropic's API
  reference on 2026-11-30, and no request has checked it. A prefill passed
  by hand is sent as asked. The judges' recorded configuration does not
  name the prefill, so a comparison does not report the judge as changed.
- **That 400 is said as its remedy.** Where a target or a judge was built
  with a prefill and the model refuses it, the call raises
  `PrefillRefusedError`, naming the model and the class: *build it with
  prefill=None*. Every other error passes as it came.
- **The judges take `language=`**, passed to `JudgeBase`, which asks for
  the reason in that language and records it (ADR 0068 §1, as amended
  2026-12-01). It needs digline 1.5.0, and the floor rises to
  `digline>=1.5.0,<2` at the cut.

## digline-openai 0.9.0 — 2026-12-04

A minor: the judges take a new argument, and the floor rises to a new minor
of the core, `digline>=1.5.0,<2`. Published by the tag
`digline-openai-v0.9.0`.

- **The judges take `language=`**, passed to `JudgeBase`, which asks for
  the reason in that language and records it (ADR 0068 §1, as amended
  2026-12-01). It needs digline 1.5.0, and the floor rises to
  `digline>=1.5.0,<2` at the cut.

## digline-bedrock 0.10.0 — 2026-12-04

A minor: the judges take a new argument, and the floor rises to a new minor
of the core, `digline>=1.5.0,<2`. It requires `digline-anthropic>=0.11.0,<0.12`,
released with it on the tag `digline-bedrock-v0.10.0`: 0.9.1's `<0.11` would
have refused digline-anthropic 0.11.0 beside it.

- **The judges take `language=`**, passed to `JudgeBase`, which asks for
  the reason in that language and records it (ADR 0068 §1, as amended
  2026-12-01). It needs digline 1.5.0, and the floor rises to
  `digline>=1.5.0,<2` at the cut.

## digline-mcp 0.11.0 — 2026-12-04

A minor: `run` takes two parameters more, and the floor rises to a new minor
of the core, `digline>=1.5.0,<2`. No tool is added or removed. Published by
the tag `digline-mcp-v0.11.0`.

- **A slow suite is said once per process.** Every tool loads the suite
  again, so the first tool that does not call the target and loads a suite
  slower than five seconds to import says so in the server's log on standard
  error, once, and never in a tool's answer. `run` says nothing. It needs
  the core release after 1.4.0, and the floor rises to it at the cut.
  ([ADR 0071](docs/adr/0071-the-commands-that-do-not-measure-and-the-target.md))
- **`run` takes `series` and `max_cost_series`**, read before the count it
  asks for: a series already spent is refused there, and otherwise the
  probe's refusal says what the series has spent and what it leaves, and
  the run stops once it has measured more. `where` and `explain` carry
  `series`, in clear, and `null` under `--names project`.
  ([ADR 0073](docs/adr/0073-the-cost-of-a-series-of-runs.md))

## pytest-digline 0.7.0 — 2026-12-04

A minor: a new behaviour where a `digline.toml` is found, and the floor
rises to a new minor of the core, `digline>=1.5.0,<2`. Where no
`digline.toml` is found nothing changes. Published by the tag
`pytest-digline-v0.7.0`.

- **A session that only compares says when the suite was slow to import**,
  on standard error, as the CLI does, where the import took more than five
  seconds. A session with `--digline-run` calls the target and says nothing.
  ([ADR 0071](docs/adr/0071-the-commands-that-do-not-measure-and-the-target.md))
- **The root is chosen as the CLI chooses it.** Where a `digline.toml` sits
  at the repository's top, the plugin finds it by climbing from where pytest
  was started, to the first directory holding `.git`, and uses the root that
  directory is inside, or the file's one root. `--digline-root` wins, and
  says so on standard error where the file declares other roots. Several
  roots and pytest started inside none stop the session with exit 4, naming
  each root. Without the file, the root is pytest's rootdir, as before. A
  run of a root that shares a file records it as the CLI does, under
  `repo:/<path>`. It needs the core release after 1.4.0, and the floor rises
  to it at the cut. ([ADR 0070](docs/adr/0070-the-perimeter-and-the-root.md))

## 1.4.0 — 2026-11-30

digline **1.4.0**, a minor, because its stored document moves to schema 25
and its `--json` output to `OUTPUT_VERSION` 6 (ADR 0067), and a schema that
has moved belongs to no release until one carries it. What moves them is the
judge calibrated against a person, ADR 0067 whole, in the five parts below:
the person's verdict given blind and revised after, a held-out set, the
judge read against the person check by check, a round on the reviewed
answers alone, stability with a contradiction accepted by name, and
`at_least`. Beside them, a judge set up as a table in a `suite.toml` (ADR
0068), and the repairs below. No public name is removed or renamed. Run
`digline migrate` on a store written by 1.3. The first comparison of a
judged suite after the upgrade says the judge changed, once: the judge now
writes its reason before its score, and its instruction's digest moved with
the words. This tag publishes digline alone. pytest-digline and
digline-anthropic, below, are released each on its own tag after this one.

- **Schema 25: a reviewed answer awaiting a verdict, about the whole answer,
  revised, held out** (ADR 0067 §1, §2, §4, the first of its five pull
  requests).
  - `digline record import --choose ID` writes an answer **awaiting the
    person's verdict**, with no `good`: a run judges it, the target is not
    called, and its verdict is in no gate and no aggregate. The run says how
    many await one. A run whose only cases await a verdict judged nothing and
    exits 2, with a sentence that says so; a judge that errors on an awaiting
    answer is no cause of 2, and is said (*"N awaiting answers were not
    judged"*).
  - The person then judges **blind**, on the review page of `digline view
    --allow-record`, which reads the recordings and the cases file and nothing
    of any run. A press, or `digline record import --good|--bad ID --by NAME`,
    fills the awaiting answer's verdict in place; every other case's bytes stay
    as they were.
  - `[suite] review_rule`, and `Suite(review_rule=...)`, says what a yes
    means; the page shows it above the buttons, or says the suite gives none.
    Outside `config_hash`.
  - `--whole` writes a verdict about **the whole answer**: every judged check
    runs on it, a yes expects each to pass, and a no names the checks it
    expects to fail with `--failing CHECK`, every other expected to pass. On a
    reviewed answer, `check` and `good` are optional in the cases file, and
    `failing` is new; a `good = false` about the whole answer without it is
    refused.
  - `digline record revise --case ID --good|--bad --by NAME`, with
    `--failing` for the whole answer, writes the verdict **after review**
    beside the blind one, `revised`, which the gate then holds; the page's
    second press does the same. A revision that says what the verdict says is
    refused.
  - `--held-out` writes the answers chosen as held out; held in is the
    default. The agreement that reads it comes with ADR 0067's second pull
    request.
  - The run's `reviewed` record carries the verdict the gate holds, `revised`,
    `held_out`, and for the whole answer the identities it ran and expected to
    fail, with the blind ones beside a revision. The step from 24 writes
    nothing: a record before 25 is a blind verdict, held in, about its check.
    Run `digline migrate` on a store written by 1.3; an older digline refuses
    a schema-25 document. New public names: `Revised` and `judged_names` in
    `digline.run`; `awaiting_cases`, `all_awaiting` and `awaiting_unjudged` in
    `digline.core`; `revise` and `revise_file` in `digline.host`.
    `ReviewedAnswer` takes `failing`, `revised` and `held_out`, each optional,
    and its `check` and `good` may be `None`.
- **`OUTPUT_VERSION` 6.** On the run document's `reviewed`, `check` is `null`
  for an answer reviewed as a whole and `good` for one awaiting a verdict, and
  `revised` and `held_out` are new. A key that was a string or a boolean and
  may now be `null` is a bump by the contract's own rule
  (`src/digline/wire/contract.py`, beside `_BASE`). `compare --json` adds
  `awaiting` and `awaiting_unjudged`, and `explain` two tally facts of the same
  names. Every other key reads as it did under 5.
- **The judge read against the person, check by check** (ADR 0067 §1 (c),
  (e), §2, §5, its second pull request).
  - `explain` and the run's report read the reviewed answers' verdicts
    against the person's, per judged check, blind and after review, with
    the answers revised between the two and those that could not be judged.
    The held-in and held-out figures are never summed.
  - The line that says whether the suite can gate reads the held-out
    verdicts alone. Where none is held out, it says so. A held-out answer is
    counted and never named, unless `explain --show-held-out` asks (below).
    An unstable verdict is in neither figure (below).
  - `criteria` on a composite judged check, `criteria = ["a", "b"]` in a
    `suite.toml` or `Suite(criteria={"composite": ["a", "b"]})`, names its
    criteria. The reading then names each reviewed answer about the whole
    answer on which the composite is not their conjunction. A name that is
    not a judged check, a check listed as its own criterion and a check under
    two composites are each refused by name. Outside `config_hash` and every
    identity.
  - `explain`'s terminal reading quotes the suite's `review_rule` under the
    agreement. `--json` and the MCP `explain` do not.
  - Under `OUTPUT_VERSION` 6, `explain --json` gains a tally kind,
    `agreement`, with its `agreement` object, added keys only. New public
    names: `reviewed_agreement`, `AgreementReading`, `CheckAgreement`,
    `AgreementTally`, `Composite` and `CompositeMismatch` in `digline.core`;
    `Suite.criteria` and `Suite.composites()`; `rule_words` in
    `digline.report`.
- **A new round on the reviewed answers alone, and two rubrics compared**
  (ADR 0067 §1 (d), its third pull request).
  - `digline rejudge --reviewed --run KEY` judges the run's reviewed answers
    again, and nothing else, under the suite as declared now. No target is
    called and no recorded answer is needed: a reviewed answer carries its
    own. The run it writes declares `rejudged_from` and is not promotable,
    as every re-judge (ADR 0015 §7). A reviewed answer the run holds and the
    suite no longer declares is refused by name, and a run with none is
    refused.
  - At its end it says what changed against the run it was made from,
    pairing the two by check name and case, because a corrected rubric is a
    new identity: each check said changed or unchanged, each held-in reviewed
    answer whose verdict changed named with its check and whether toward the
    person or away, the held-out ones counted. A check whose type changed is
    not paired, and says so. `explain` of the round reads the run it was made
    from and says the same, or that the store no longer holds it; the report
    has a section of its own, in en and it.
  - Schema 25 takes a second passenger: each verdict records `check_type`,
    the word its check's type is declared with in a `suite.toml`, read
    through `Repeated`. Absent on every verdict before 25, and on a check
    digline has no word for; the comparison then does not pair it and says
    the source's type is not recorded. Outside `config_hash` and every
    identity. The step from 24 writes nothing for it.
  - Under `OUTPUT_VERSION` 6, `explain --json` gains a tally kind, `rubrics`,
    with its `rubrics` object, added keys only. New public names:
    `rubric_comparison`, `RubricComparison`, `PairedCheck`, `UnpairedCheck`,
    `Unpaired`, `VerdictChange`, `check_type`, `TYPE_OF_CLASS`, `CheckType`,
    `CHECK_TYPES` and `Verdict.check_type` in `digline.core`;
    `rejudge_reviewed`, `reviewed_round` and `reviewed_left_out` in
    `digline.run`; `rubric_lines` in `digline.report`.
- **Stability, and a contradiction accepted by name** (ADR 0067 §3, §6,
  §1 (e), its fourth pull request).
  - A reviewed answer's verdict is **unstable** where the judge could not
    hold it: its samples were not all on one side of the threshold, or one
    could not judge; its judgements under `--judge-samples` fall on the two
    sides; or the suite's other stored runs that hold the answer, judged by a
    check of the same identity, gave it another verdict. The agreement
    reading counts an unstable verdict in neither figure and names it apart,
    with why, and says across how many runs it read. Stability across runs
    is measured from two. `explain` and the report read the suite's runs
    from the store, as they read a re-judge's source. The gate is unchanged,
    and no exit code moves.
  - `digline promote --accept-contradiction CASE --by NAME` accepts the
    judge's contradiction of the person on that reviewed answer, only where
    the verdict is unstable. A stable contradiction is refused by name:
    *correct the rubric or revise the verdict*. So are a case the run does
    not carry, one no judge contradicted the person on, and an acceptance
    with nobody's name on it. That is condition 14 of ADR 0002 §8,
    `AcceptanceRefusedError`.
  - The reference records each acceptance, `accepted_contradictions`, a
    third passenger of schema 25: the case, the check, the direction, how
    many judgements of every run read went against the person, who and when.
    The step from 24 writes nothing for it. `compare` says it while the
    reference stands, in the terminal, the report, `--json` and `digline
    view`: *1 contradiction accepted at promotion: refund-tone, `tone`, passed
    where the person said no, 2 of 3 judgements, by NAME, 2026-11-14*. It
    does not carry over: a later run's contradiction is refused at its own
    promotion until accepted again.
  - `digline explain --show-held-out` names the held-out answers the
    agreement reading otherwise counts: each disagreement with the judge's
    reason, each unstable verdict and each composite disagreement, under a
    line that says that, read before the rubric is frozen, they are no longer
    held out. Without it they are counted, and the reading says where they
    are shown. The report's section *What the judge said of the reviewed
    answers* counts the held-out answers and sends the reader to `explain`.
    The gate's own sentence still names every contradiction, held out or
    not.
  - Under `OUTPUT_VERSION` 6, `explain --json` gains, on the `agreement`
    object, `runs_read`, `unstable`, `unstable_held_out`,
    `held_out_disagreed` and `held_out_disagreements` (named only under
    `--show-held-out`), and `unstable` on each check and `held_out` on each
    composite entry; `compare --json` and the run document carry
    `accepted_contradictions`. Added keys only. New public names:
    `reviewed_stability`, `Stability`, `Instability`, `Judgements`,
    `Unsteady`, `Disagreement`, `AcceptedContradiction` and
    `Run.accepted_contradictions` in `digline.core`;
    `AcceptanceRefusedError`, `refusal_for_acceptances` and
    `accepted_at_promotion` in `digline.store`; `accepting_contradictions`
    on `promote` and `promote_baseline`.
- **At least k of n, a held-out answer moved among the held-in ones, and the
  runs a stability reading did not read** (ADR 0067 §7, §1 (e), §3, its
  fifth pull request, by the ruling of 2026-11-23).
  - `at_least = "k/n"` on a judged check, `llm_rubric`, `faithfulness` or a
    `repeated`, and `at_least="k/n"` on `LlmRubric`, `Faithfulness` and
    `Repeated`: the check passes where at least k of its n judgements each
    reached its threshold. The verdict's score is the share in favour and its
    threshold k/n, so `compare`'s tolerance and the *uncertain* fact read the
    count. The mean is kept in metadata as `mean_score`, with `at_least`,
    `at_least_of` and `judgement_threshold`, and the run report shows it
    beside the count, *3 judgements, 2 in favour · mean 0.633333*. n must be
    the suite's `samples` times the repeats; any other n is refused at load,
    naming both. Written `"k/n"` only, k at least 1 and n at least 2. No
    default. `config_hash` moves only for a suite that declares it, and no
    check's identity moves.
  - `digline record revise --held-in ID --by NAME` moves a held-out answer
    among the held-in ones, recorded as a revision is: `held_in` with the
    name and the time, and `held_out` leaves the case. From the next run its
    verdicts count in the held-in figures. An answer already held in is
    refused, and nothing is written. New public names: `HeldIn` in
    `digline.run`, `held_in` on `ReviewedAnswer`, and `hold_in` in
    `digline.host`.
  - The stability reading says the suite's stored runs it passed over for a
    schema this version does not read, *1 run not read: schema unknown to
    this version*, and `explain --json` carries `runs_unread` on the
    `agreement` object, an added key under `OUTPUT_VERSION` 6.
- **A missing provider says which environment was searched.** *"no provider
  named … is installed"* now ends on *"digline is running from the
  environment at <sys.prefix>, and a plugin installed in another one is not
  seen from here"*: a digline installed with `uv tool install` has an
  environment of its own, and a plugin added to the project's `.venv` is not
  in it. The near miss, *"Did you mean …"*, does not say it. The README's
  Quickstart says how to add a plugin to the tool, `--with digline-bedrock`,
  or to run the project's `.venv/bin/digline`. Found in a Java application
  with a judged suite.
- **The checks that were not compared are listed one to a line**, each after
  a dash, in `fact.unpaired.many`, in English and Italian: three pairs in one
  line were a paragraph nobody could scan. One pair stays inside its sentence.
  `compare` prints the headline a line at a time, the report keeps the breaks,
  and `compare --json`'s `sentence` carries them as `\n`. A line break inside
  a value the sentence quotes, a case id or a check's name, is now written
  `\x0a` in the sentence itself, as `compare` already showed it, so that the
  only breaks in it are digline's; `--json` and the report carried it raw.
  Found in a Java application with a judged suite.
- **The docs say two things the same use asked.** `docs/api.md`: a judge
  called from the library judges once, and repetition is `Repeated` or
  `Suite.samples`. `docs/record.md`: the other calls an application makes
  inside a turn take a suite of their own or land in `_unassigned`.
- **The judge writes its reason before its score.** `SCORE_SYSTEM` asks for
  `{"reason": "<one short sentence>", "score": …}` and `CLAIM_SYSTEM` for
  `{"reason": …, "supported": …, "total": …}`, in that order and in one
  object, so the score is given against a sentence already written rather
  than explained after it. The reason is asked short. The parser reads the
  keys by name, so a reply in the old order is read as before; the
  abstention, `{"abstain": true, "reason": …}`, does not change. The words
  moved, so `score_prompt_digest` and `claim_prompt_digest` moved with them:
  **the first `compare` against a reference judged under 1.3.0 says the
  judge changed**, and judged scores may move with it. That is our
  instruction to the judge, not your system or your model: read the
  movement, and once the new run is promoted the next comparison is quiet.

- **A `suite.toml` sets its judge up as a table** (ADR 0068 §1, §2).
  `judge = { model = "openai/gpt-5-mini", max_tokens = 2048, temperature =
  0.2 }` builds the judge a `suite.py` builds with the same arguments: the
  table's values win over the plugin's defaults, a key left out keeps the
  default, and the run records them in `judge_config` beside the prompt
  digest, so a cap raised in the file is a judge that changed at the next
  `compare`. `pricing`, in `judge_pricing`'s shape, prices a model the
  plugin's list does not have, and the judge's price check before the first
  call lets it through. Refused at load, each by its key: any key but
  `model`, `max_tokens`, `temperature` and `pricing`; a table with no
  `model`; a `max_tokens` that is not a whole number of at least 1; a
  `temperature` outside 0 to 2; a `pricing` missing a mandatory rate; and
  `judge_pricing` beside a table. digline-anthropic's judges still refuse
  every `temperature`, now at load with the table's entry named. The string
  form is unchanged. No schema moves, and no `config_hash` or assertion
  identity: a check fingerprints its judge by type, not by its settings.
- **The docs say that a run judges every case of its suite.** The cases of
  an experiment to keep apart go in a suite of their own
  (`docs/declarative.md`, `docs/record.md`; ADR 0010 §5).

### Seen working in a browser — both walkthroughs, run

- **The walkthroughs for `digline view --allow-promote` and `digline view
  --allow-record` ran on 2026-11-30, before the tag, by Alessandro**, in
  Google Chrome 158.0.8127.88 on macOS (arm64), one browser engine, on
  `main` at `375abc30`, which this release's pull request branches from and
  whose `src/` it does not change. `--allow-promote`'s steps 0 to 6, and
  `--allow-record`'s 1 to 13, the review's two presses among them: the
  blind verdict, and step 13, the revision after it (ADR 0067 §1 (b), §2,
  §4), a form a person meets first in a browser. Every step went as its
  walkthrough in `RELEASING.md` describes it.

## pytest-digline 0.6.2 — 2026-11-30

- **The summary prints the headline a line at a time**, as `digline compare`
  does, so the checks that were not compared read one to a line. pytest-digline
  0.6.1, as published, prints those breaks as `\x0a` beside a digline that
  lists them.
- **Its page on PyPI quotes `compare`'s sentence as digline 1.3.0 and later
  print it**, *"The suite's checks are unchanged from the reference."*, where
  0.6.1's page quoted 1.2.0's.

## digline-anthropic 0.10.2 — 2026-11-30

- **Claude Sonnet 5.5's cache reads are priced at $0.10 per million tokens**,
  0.05x its input rate, where this list had $0.20. Read on 2026-11-19 from
  platform.claude.com/docs/en/about-claude/pricing; the row's other figures
  read the same, and no other row was read again. The old figure priced those
  reads above what they cost, which fails a `CostBudget` loudly rather than
  passing one in silence. `pricing=` still overrides this list. digline-bedrock
  0.9.1 halved the same reads on Bedrock.

## digline-bedrock 0.9.1 — 2026-11-19

A patch, released alone on `digline-bedrock-v0.9.1`, with the same
requirements as 0.9.0.

- **Claude Sonnet 4.6 is priced**, as `anthropic.claude-sonnet-4-6`, its
  `us.` and `eu.` profiles and `global.`, in the five seeded regions. Read
  on 2026-11-19 from Bedrock's pricing page: $3.30 / $16.50 per million
  tokens on the bare id and a geographic profile, with cache reads at $0.33
  and 5-minute writes at $4.125, and $3 / $15, $0.30 and $3.75 on `global.`.
  Before, a suite on Sonnet 4.6 was refused at `preflight` until it passed a
  `pricing=`, which still overrides this list. Found in a Java application
  with a judged suite.
- **Claude Sonnet 5.5's cache reads are halved**, to $0.11 per million tokens
  on its `us.` and `eu.` profiles and $0.10 on `global.`, in the five seeded
  regions. Read on 2026-11-19 from the same page, which says *"Starting
  October 7, 2026, cache read pricing for Claude Sonnet 5.5 is reduced by 50%
  from the prior rate."* The rest of its row read the same. Before, this list
  priced those reads at $0.22 and $0.20, above what they cost, which fails a
  `CostBudget` loudly rather than passing one in silence. The other rows were
  not read again.

## 1.3.0 — 2026-11-16

digline **1.3.0**, a minor, because its stored document moves to schema 24
(ADR 0065), and a schema change that needs `migrate` moves the minor
(RELEASING.md, *Choosing the version*). Beside it, the repairs found in a
first use outside the project, on a Java application with a judged suite:
`--max-cost` and a cost estimate, the judge's preflight and the judgements a
case gets, a company proxy for `digline record proxy`, the state of a suite
and a review one answer at a time in `digline view` (ADR 0066), and the rest
below. No public name is removed or renamed. One command refuses what it
accepted: `digline promote` exits 64 on a run made with other cases than the
suite declares, which 1.2.0 promoted. The first comparison after the upgrade
says the judge changed, once: the judge's instruction is now part of its
recorded configuration, and a reference judged under 1.2.0 holds none.
This tag publishes digline alone. digline-anthropic 0.10.0,
digline-bedrock 0.9.0, digline-mcp 0.10.0 and digline-openai 0.8.0, below,
are released each on its own tag after this one, and digline-mcp 0.10.0
requires this release.

- **Schema 24: a case left out of a reference by name, and the cases a run was
  made with** (ADR 0065). A case removed from the suite after a run stayed in
  the run with its verdicts, and `promote` refused the run on them with no way
  to leave the case out. `digline promote --exclude CASE --by NAME` now writes
  the reference without that case and records it, with the person and the time
  of the promotion, as `excluded_at_promotion`; the run file is not touched.
  It refuses, each by name, an exclusion with no `--by`, a case the run does
  not carry, a case the suite still declares, and any case of a run with
  run-level checks. A thirteenth promotion condition, `CasesChangedError`,
  reads the run's case ids against the suite's beside `config_hash`, never
  inside it, after condition 10 and before 3, 5 and 12: a case the suite
  dropped is named with `--exclude`, a case it added with *run the suite
  again*. `compare` says two new facts, *the cases changed since the
  reference* with the added and the removed named, and *excluded at promotion*,
  neither moving an exit code, and `explain`'s terminal reading says both
  after its counts, as text; `--json` adds `cases_added`, `cases_removed`
  and `cases_excluded`, and under `full` the names, `cases_changed` and
  `excluded_at_promotion`, which the run document also carries. `digline
  where` has a twelfth state, `cases_changed`, before `judge_disagrees`, and
  `digline view` says the exclusions under its list of runs. The step from 23
  writes nothing: absent is a reference promoted whole. Run `digline migrate`
  on a store written by 1.2; an older digline refuses a schema-24 document. A
  minor: a new option, two new refusals and new public names (`Exclusion`,
  `CasesChanged` and `cases_changed` in `digline.core`; `CasesChangedError`,
  `ExclusionRefusedError`, `refusal_for_exclusions` and `kept_at_promotion` in
  `digline.store`), with `promote` and `ResultStore.promote_baseline` taking
  two optional parameters;
  an implementation of `ResultStore` outside digline accepts them to keep
  satisfying the protocol. Found in a Java application with a judged suite.
- **`digline view` says the state of a suite, whole** (ADR 0066 §1). A new
  page, `/suite/<tenant>/<suite>/`, the first entry of the menu and linked
  from the run list: the cases the suite declares and the checks each is
  asked, the answers a person reviewed, good and bad, the checks no case is
  asked, the newest run, the reference in force with the cases excluded at
  its promotion, the recordings waiting, and the next step. Each is what a
  command already says, read by the function it calls: `where`, `record
  status --suite`, and the counts `suggest --assist` sends, which now come
  from one function, `reviewed_counts`, beside `checks_asked` in
  `digline.run.suite`. The page reads and takes no POST. A new route and
  none changed; no schema, no `--json` moves. New public names:
  `reviewed_counts` and `ReviewedCounts` in `digline.run.suite`;
  `suite_state`, `SuiteState` and `CaseChecks` in `digline.host`. From an
  application with a judged suite, where nothing showed the suite whole.
- **`digline view` reviews recorded answers one at a time** (ADR 0066 §2,
  §3). `/review/<tenant>/<suite>/<id>`: the question and its context, the
  answer whole, an episode's steps with each call's arguments and result,
  and under `--allow-record` two buttons, `--good` and `--bad`, neither
  chosen. Each press writes one answer through the import's own path, the
  command under each button; the `303` leads to the next answer not yet
  reviewed, which reads back from the file what was written. An answer
  already reviewed is shown as such; *next* writes nothing. The name is
  typed once per session and kept in the server's memory, never in a file,
  a cookie or an address (ADR 0061 §2, noted). Without the flag the pages
  read, and a POST is the 404 of an unknown path. New routes, none changed;
  `ImportAnswer.elected_by` and `review_order` in `digline.host.importing`.
  From an application with a judged suite, where 27 answers were reviewed
  in a file prepared apart and passed through 27 flags typed by hand.
  The state of the suite and the review link each other, and
  `docs/view.md` says what a press writes and what it does not: no button
  for every answer, nothing chosen in advance, nothing on the MCP server.
- **`compare` says *"The suite's checks are unchanged from the
  reference."*** where it said *"The suite is unchanged from the
  reference."*, and `explain`'s reading says the same; in Italian, *"I
  controlli della suite sono invariati rispetto al riferimento."*. Beside
  *The cases changed since the reference*, the old sentence read as a
  contradiction: it was always about the checks, never about the cases. A
  script that matches the old sentence no longer finds it. From an
  application with a judged suite.
- **The Java recorder's `DiglineAws` survives a reload.** A framework that
  loads the application's classes again while the AWS SDK stays loaded, as
  Quarkus's dev mode does, failed the class's initialisation: the SDK refuses
  an execution attribute's name it has already seen, and the name was fixed.
  Each load of the class now takes a name of its own, and
  `docs/record-java.md` says dev mode's reload is covered. Found in a Java
  application with a judged suite.
- **A check that judges no case is said.** Where every case of a suite is
  suspended, or is a calibration case or a reviewed answer for another check,
  a declared check is asked of no case and measures nothing, while its name in
  the suite reads as if it did. `digline run`, `rejudge`, MCP's `run` and
  `pytest --digline-run` now say it before the first call, among the suite's
  notes (*contains judges no case: …*), and `digline where` carries the names
  among its facts: `idle_checks` in `--json`, a list, empty where every check
  has a case or no suite was given, and a line in the text. Said, never
  refused: no exit code moves. Found in a Java application with a judged
  suite.
- **A judge's reply with `\'` inside a string is read.** JSON has no such
  escape, and a model writes it for an apostrophe; `loads_lenient` read the
  whole reply as an error. After the reply fails to parse as it was, that one
  escape is read as `'`, and nothing else is repaired: a reply broken any
  other way is still an error.
- **A check that was not compared says how to compare it again.** The
  sentence *N checks were not compared … the two documents cannot say* now
  ends on the step back in line: if the change was meant, make this run the
  reference, `digline promote --suite <suite> --run <run> --replacing
  <reference>`, with both keys written in. `promote` does not refuse a run
  for this cause (#642). A line `digline compare` prints changed; the guide
  quotes it, and the README does not.
- **`digline suggest --suite <name>` says why a name was read as a suite.**
  Where a file of exactly that name is in the directory, the name is read as
  a suite and its loading fails; the refusal now adds that a file of that name
  is here, and the rule that names `--tenant` and `--repository`. It exited 64
  naming neither. And where one of the two flags is given, the refusal
  explains only the one missing.
- **The Claude Code plugin passes `--tenant` where its configuration gives
  one.** `plugin.json` declares an optional `tenant` in `userConfig`;
  `.mcp.json` hands it to the launcher, which starts digline-mcp with
  `--tenant <tenant>` when it is set, and without it when it is empty or left
  unsubstituted. The plugin's version stays the digline release it is tagged
  with.
- **A judge with no price refuses the run before the first call.** The driver
  now calls `preflight()` on every judge the suite holds, inside `Repeated`
  and every other wrapper, after the target's own preflight. Until now only a
  plugin's tests called it, so an unpriced judge let the run pay for every
  case, the target's call and the judge's, before each errored on the price.
  The refusal is the one `preflight()` already raised, and no call is made
  (ADR 0004 §8.0, decided 2026-11-12). Found in a Java application with a
  judged suite.
- **How many judgements a case gets, before and after.** `Repeated` under
  `Suite(samples=…)` multiplies: a `Repeated` of 3 under `samples=2` is 6
  judgements a case. The line `run` prints before the first call now says
  that figure (*each answer is judged 3 times by llm_rubric, 6 judgements a
  case*), and the fold records `judgements` and `in_favour`, summed through
  every level, which the run report prints beside each mean (*6 judgements,
  4 in favour*). The outer fold's `scores` are the inner means, so neither
  number could be read back before. The two keys are driver metadata, numbers,
  and cross a projection in clear as `samples` and `agreement` do.
- **`digline run` estimates what a run will cost, and `--max-cost` caps it**
  (ADR 0064, proposed by a first use outside the project). Before the first
  call, beside the plan, `run` prints what the suite's newest stored run
  measured per case, scaled to the cases it will call, naming that run: an
  estimate, said as one, because nothing before the first call can say what a
  run will cost at most. With no stored run there is no figure, and the line
  says so. `--max-cost USD` stops the run between two cases once what it has
  measured, the target's calls and the judges', is above USD: exit 2, where it
  was, and the `--resume` command that finishes it, the cases already paid for
  kept. `execute(max_cost=…)` is the library's form, raising
  `CostCeilingReached`. A new line `digline run` prints on standard error.
- **`digline record proxy` goes through a company proxy.** An HTTPS upstream
  is reached through the proxy `HTTPS_PROXY` names, with a `CONNECT` tunnel and
  the proxy URL's credentials as `Proxy-Authorization`, except a host
  `NO_PROXY` names; the start line says which routes go through it, never the
  credentials. The upstream's certificate is checked against Python's default
  store, which `SSL_CERT_FILE` and `SSL_CERT_DIR` replace, and the bundle
  `REQUESTS_CA_BUNDLE` names beside it. Until now the proxy went to the
  upstream directly, so behind a company proxy every call was a 502. Found in a
  Java application with a judged suite.
- **A judge that answers in prose is asked once more for the object.** Where
  a reply holds no JSON object, a second call quotes it and asks for the
  object alone, timed, priced and counted on the judge's line like the first.
  Where that holds none either, the sample is an `error` whose reason quotes
  the first reply. An empty reply and an object with a wrong field are not
  asked again (ADR 0004 §4, as noted 2026-11-12). Found in a Java application
  with a judged suite.
- **`record status` and `record import` say how many recordings are under an
  earlier setup.** Per suite, and at the head of the import's listing before
  any answer: *N recordings under an earlier setup <setup>: an answer recorded
  only there cannot be imported; in force: <setup>*, from the reading the
  import makes. `--json` carries `under_earlier_setups` and `earlier_setups`,
  and the status `setups_in_force`, keys recorded in `_ADDED`. Found in a Java
  application with a judged suite, where a variable in the system prompt made
  a setup per value.
- **The import's listing puts a case's answers together.** Within a group,
  the answers to the same question and context stand together, each case where
  its first answer stands, and a case answered more than once has a line over
  them, *case cap-… · 2 answers to the same question*; on the command line, on
  the page, and as a group's `cases` count in `--json`. Nothing is ranked or
  marked as the one to choose (ADR 0061 §1, as noted 2026-11-12). Found in a
  Java application with a judged suite.
- **The judge's words where its samples disagreed.** Where the samples of a
  judged check do not all reach the same verdict, each one's reason closes the
  folded verdict's, kept in the run whatever `record_responses` says, and
  `digline explain`'s terminal reading closes with *What the judge said, where
  its samples disagreed*, each such case under its check, a sample that could
  not judge included. No fact carries them: `explain --json` and the MCP
  `explain` do not (ADR 0012 §4, as amended 2026-11-12). The run report's
  Reason column shows the same reason. Found in a Java application with a
  judged suite.
- **A judge's reply cut at its cap says so.** Where neither reply held a JSON
  object and the provider said a reply stopped at the cap (`finish` is
  `length`: Anthropic's and Bedrock's `max_tokens`, OpenAI's `length`), the
  sample's reason reads *the judge's reply stopped at N tokens, its max_tokens
  of N, before it held a JSON object*, with the remedy, where it read *no JSON
  object*. And both instructions, `SCORE_SYSTEM` and `CLAIM_SYSTEM`, ask for
  the object before any other word. Found in a Java application with a
  judged suite, on Bedrock.
- **The judge's instruction is in its recorded configuration.** A judge
  records the digest of the instruction it is asked under, sixteen hex
  characters of its sha256, under one key per kind of judge:
  `score_prompt_digest` for a `ScoreJudge`, `claim_prompt_digest` for a
  `ClaimCountJudge` (ADR 0068 §3). So a comparison of runs judged under two
  instructions says the judge changed. The first run under 1.3, compared
  with a reference judged under 1.2, says it once: the reference has neither
  key, the key reads `new`, and the instruction did change. Promoted, the
  next comparison says nothing. Each key is merged over the judges that write
  it, so a suite holding a `ScoreJudge` and a `ClaimCountJudge` on one model
  keeps both; two judges of one kind under two instructions keep neither's.
  New public name: `JUDGE_PROMPT_DIGESTS` in `digline.core`.
- **A judge's reason that writes out another score is an `error`.**
  `SCORE_SYSTEM` says the input and the context are reference: *grade the
  output alone; the context is what the system was allowed to use, not what
  you grade*. Where a reason writes a score out (*score 1*, *1/1*) and none it
  writes is the `score` returned, within 0.01, the sample is an `error` whose
  reason opens *reason and score disagree*, kept in the run and said by
  `digline explain` under its case where the samples disagreed. A reason that
  writes no score is not read. Found in a Java application with a judged
  suite.
- **A judged verdict that is not firm is said, case by case.** Where the
  samples of a judged check on a case did not all agree, or their mean sits
  within a margin of the threshold, `digline explain` says so with each case,
  the check and why: the margin is the check's tolerance where it declares
  one, and 0.05 where it does not, said in the sentence. The run's report has
  a section of its own, *Uncertain verdicts*, absent when there is none, and
  `explain --json` carries the cases beside the count on a new tally,
  `uncertain`, in a key recorded in `_ADDED`. It moves no exit code and no
  sentence of `compare` (ADR 0012 §3, as amended 2026-11-14). New public
  names: `uncertain_cases`, `Uncertain` and `DEFAULT_MARGIN` in
  `digline.core`. Found in a Java application with a judged suite.
- **`digline run` and `digline record on` say when the store is in a git
  worktree.** One line on stderr, *this .digline/ is in a git worktree: what
  is written here goes with the worktree*, where `git rev-parse --git-dir` is
  not `--git-common-dir`. It only reads, does not call git where git is not
  installed, and changes no exit code. New public names: `in_a_worktree` and
  `WORKTREE_NOTE` in `digline.host`. Asked for from a Java application with a
  judged suite.

### Seen working in a browser — both walkthroughs, owed and run

- **The walkthroughs for `digline view --allow-promote` and `digline view
  --allow-record` ran on 2026-11-16, before the tag, by Alessandro**, in
  Google Chrome 157.0.8103.40 on macOS (arm64), one browser engine, on the
  release head `85bbf69d`. **Both were owed:** the review one answer at a
  time (ADR 0066 §2) is a form a person meets first in a browser, and the
  launch now keeps the reviewer's name. Every step went as written,
  `--allow-promote`'s 0 to 6 and `--allow-record`'s 1 to 12, the review's
  among them, and all were ok.

## digline-anthropic 0.10.1 — 2026-11-16

**0.10.0 never reached PyPI.** Its tag, `digline-anthropic-v0.10.0`, uploaded
it to TestPyPI, and the install that follows refused it: digline-bedrock
0.8.1 requires `digline-anthropic<0.10`, and the install takes every package
of the workspace at its version. The `pypi` job did not run. TestPyPI keeps
0.10.0, so the release takes the next number, published with digline-bedrock
0.9.0, whose requirement now admits it, on `digline-bedrock-v0.9.0`. 0.10.1
carries what 0.10.0 would have, and nothing else.

A minor, by #919's criterion: a run under the new default records another
judge configuration than one under the old, so its comparison with a
reference judged at 400 says the judge changed.

- **The judges' `max_tokens` defaults to 1024**, where it was 400: a judge
  that reasoned before its JSON object was cut at 400 and the case stayed
  unjudged. `max_tokens` is in the judge's recorded configuration, so a run
  under the new default, compared with a reference judged at 400, reports the
  judge's configuration as changed. A judge that passes `max_tokens` is
  unchanged. The same default as digline-bedrock 0.9.0's.

## digline-bedrock 0.9.0 — 2026-11-16

A minor, by #919's criterion: a run under the new default records another
judge configuration than one under the old, so its comparison with a
reference judged at 400 says the judge changed. It requires
`digline-anthropic>=0.10.1,<0.11`, and the two are published together on
`digline-bedrock-v0.9.0`.

- **The judges' `max_tokens` defaults to 1024**, where it was 400: a judge
  that reasoned before its JSON object was cut at 400 and the case stayed
  unjudged. `max_tokens` is in the judge's recorded configuration, so a run
  under the new default, compared with a reference judged at 400, reports the
  judge's configuration as changed. A judge that passes `max_tokens` is
  unchanged. Found in a Java application with a judged suite.

## digline-mcp 0.10.0 — 2026-11-16

A minor, decided 2026-11-14: this release requires digline 1.3.0, and its
floor is raised to `digline>=1.3.0,<2` at the cut.

- **A core older than 1.3.0 is refused at start**, by a sentence that names
  the version needed, `digline-mcp needs digline 1.3.0 or later`, instead of
  a `KeyError` in the middle of `where`. The floor keeps such a core out; the
  refusal is for an environment installed around it.
- **`where`'s `tenant` is optional, as `record_status`'s is.** Without it,
  `where` reads the tenant the server was started for with `--tenant`, and
  with neither, the one the named suite declares. With no tenant anywhere and
  no suite, it refuses and says so. A tenant given still verifies and never
  overrides.
- **`where` carries `idle_checks`**, the suite's checks no case is asked,
  as `digline where --json` does; under `--names project` each by the token
  its run carries.
- **`record_listing` and `record_status` carry the recordings by setup**,
  as the command line's `--json` does: `under_earlier_setups`,
  `earlier_setups`, and per suite `setups_in_force`, setups by their eight
  characters under either `--names`.
- **`record_listing` counts each group's `cases`**, the questions its answers
  are to, beside `answers`.

## digline-openai 0.8.0 — 2026-11-16

A minor, by #919's criterion: a run under the new default records another
judge configuration than one under the old, so its comparison with a
reference judged at 400 says the judge changed. It also carries the fix
under *Security*, which was owed as 0.7.1 and never released.

### Changed

- **The judges' `max_tokens` defaults to 1024**, where it was 400: a judge
  that reasoned before its JSON object was cut at 400 and the case stayed
  unjudged. `max_tokens` is in the judge's recorded configuration, so a run
  under the new default, compared with a reference judged at 400, reports the
  judge's configuration as changed. A judge that passes `max_tokens` is
  unchanged. The same default as digline-bedrock 0.9.0's.

### Security

- **The recording map no longer writes a credential into the setup.** It
  merged `extra_body` into the setup whole, as digline-anthropic 0.9.0 did,
  so a credential an application passed in the body was written into the
  recording and folded into the setup digest. The keys digline-anthropic
  0.9.1 leaves out, an MCP server's `authorization_token`, are now left out
  here too: at the top level, where `extra_body` merges, and in each entry of
  an `mcp_servers` list, the rest of the entry kept. A hardening: no
  credential field of Chat Completions' own body was measured, and
  GHSA-v7r8-xg2j-wjx4 names digline 1.1.1 and digline-anthropic 0.9.0, not
  this package. Affected: 0.7.0, the first release with a recording map,
  wherever an application passed such a key through `extra_body`.

## 1.2.0 — 2026-11-10

digline **1.2.0**, a minor: `digline suggest` changes meaning. A bare
`digline suggest` on a suite that names `[suggest] model` no longer asks
that model, and `--assist` does (*Changed*, below; RELEASING.md, *Choosing
the version*). Beside it, three advisories against the recorder and
`digline record proxy`, both new in 1.1.1, and repairs found by the same
delta-pass. No public name is removed or renamed, and no exit code changes.
**digline-anthropic 0.9.1**, which carries one half of the third advisory,
follows on a tag of its own, with the other plugins' patches.

### Security

- **The recorder wrote recordings through a symlink committed in the store**
  (advisory [GHSA-v524-xvf5-jrf9](https://github.com/digline/digline/security/advisories/GHSA-v524-xvf5-jrf9)).
  `RecordingWriter` created `.digline/<tenant>/recordings/<process>/` and
  linked each recording into it without checking where the path resolved, and
  the generated `.gitignore`'s `*/recordings/` does not match a link, so a
  repository could carry one and send the application's prompts and answers
  wherever it pointed. The writer and the ceiling marker now refuse a path
  outside the store, as the readers have since 0.7.2; the call is counted as
  not recorded. Affected: 1.1.1.
- **`digline record proxy` answered a web page**
  (advisory [GHSA-mg7q-phfv-2g93](https://github.com/digline/digline/security/advisories/GHSA-mg7q-phfv-2g93)).
  It read neither `Host` nor `Origin`, so a page could send a CORS-simple POST
  through it, spend through an upstream that needs no key and plant
  recordings under a suite it named. A request that carries `Origin` is now
  refused with 403, and `Host` is held to `127.0.0.1:<port>` or
  `localhost:<port>`. Affected: 1.1.1.
- **The recorder and `digline record proxy` could write or print a
  credential** (advisory [GHSA-v7r8-xg2j-wjx4](https://github.com/digline/digline/security/advisories/GHSA-v7r8-xg2j-wjx4),
  with digline-anthropic below). The proxy wrote a call site's path with its
  query, so a key sent as `?api-key=...` was recorded; and `--upstream` kept a
  user name and password in its address, printed it on the start line and
  quoted it in its refusals. The call site now carries the path alone, and an
  address with a credential is refused without being repeated. Affected:
  1.1.1.

### Changed

- **`[suggest] model` names the assistant and no longer asks it.** A bare
  `digline suggest` on a suite whose `suite.toml` names a model makes no
  call, and says in one line the command that would, with the new
  `--assist`, which asks the model the suite names; `--model` still wins
  over it. A committed suite in a cloned repository otherwise sent the
  tenant's recordings to a model with nobody asked. Whoever relied on the
  bare command calling the model adds `--assist` (ADR 0063 §4, as amended
  2026-11-10).

### Fixed

- **The recorder's own lines on standard error show a control character
  rather than obey it.** The sentence a plugin says once for a call it does
  not record, and the warning that a switch file cannot be read, are built
  from what the recorder did not write: a key of the application's request, a
  model's id, a key of `recorder.toml`. Both now go through `visible()`, as
  the command line's own lines do.
- **A gate marker dated in the future is no longer live for ever.** A marker
  is live while its modification time is within 120 seconds of now, on
  either side: a run touches its marker with the time it is, so one dated
  later is not a run's touch, and taken as live it would never age, filing
  every recording of the tenant as the gate's. Within the window a clock a
  little ahead still marks the gate's calls. `digline record status` names
  such a marker with the stale ones, and its line says *untouched for more
  than 2 minutes or dated in the future* (ADR 0058, as amended 2026-11-05).
- **A recording nested deeper than 200 levels is refused, not read.** One
  deep enough to make Python's parser give up ended `digline record status`
  with exit 70; now every reader of recordings refuses it by name, and the
  status counts it unreadable. The limit is `RECORDING_MAX_DEPTH`, and the
  format's page declares it.
- **`digline view`'s recorder page is the server's own tenant's.** Another
  tenant's `/recorder/<tenant>/` was read, and under `--allow-record` its
  switch was written; it is now the 404 of a page that does not exist, to a
  GET and to a POST alike, as the where and proposal pages already were
  (decision 8).
- **`digline record proxy` answers an upstream whose reply is not HTTP with a
  502**, as it answers one it cannot reach. A status line that is not HTTP
  escaped the proxy's handling: the application's connection closed with no
  answer, the line reached standard error inside a traceback, with whatever
  control characters it carried obeyed by the terminal, and the call was not
  counted. The 502 now quotes the line with its control characters written
  out, never obeyed, cut at 200 characters, and the call is counted `upstream
  not HTTP`. Nothing reaches standard error.
- **`digline view` refuses a form that is not UTF-8 with a 400**, as it
  refuses a form with no usable length. Such a body, sent with the session,
  raised `UnicodeDecodeError`: the connection closed with no answer and a
  traceback reached standard error. Nothing is written, as before.
- **A recorded key with DEL no longer makes `digline suggest` write TOML
  that cannot be read.** The key is quoted with DEL escaped, as a value
  already was.

## digline-anthropic 0.9.1 — 2026-11-10

### Security

- **The recording map wrote an MCP server's token into the setup**
  (advisory [GHSA-v7r8-xg2j-wjx4](https://github.com/digline/digline/security/advisories/GHSA-v7r8-xg2j-wjx4),
  with digline above). The map put every key of a Messages request but the
  messages into the recording's setup, `extra_body`'s keys merged in, so
  `mcp_servers[].authorization_token` was written in clear into every
  recording, shown by `digline record compare --show-setup`, and folded into
  the setup digest. Each server's `authorization_token` is now left out of its
  entry, and the rest of the entry is kept. Affected: 0.9.0.

## digline-bedrock 0.8.1 — 2026-11-10

- **A model named by its ARN is said without the account.** The sentence the
  recorder prints once for a model family it does not record names the
  model, and an application inference profile's ARN carries the AWS account:
  it is now scrubbed as every message this package records is, `<arn>` in
  its place.

## digline-mcp 0.9.1 — 2026-11-10

- **Under `--names project`, a finish no plugin wrote is withheld.**
  `record_listing`, `suggest` and `where` let a shape's `finish` through as
  one of `digline.core.Finish`'s words, which a provider plugin writes, and
  withhold any other whole as *a finish withheld: no plugin normalised it*:
  a recording made without a plugin carries the text it was given. In clear
  nothing changes.
- **`suggest`'s description says that a model `[suggest]` names is asked
  only with `--assist`**, and that `command` asks none.

## 1.1.1 — 2026-11-09

digline **1.1.1**, the release of what was tagged as 1.1.0. **1.1.0 did not
reach PyPI**: TestPyPI serves it, PyPI does not. Its publish run
(`42639021156`) tried every plugin PyPI serves beside it, and digline-mcp
0.8.1, whose range admits it, failed: `digline.host.measure` had gained a
required argument, `marker_root`, and the server's call without it raised
`TypeError`. The run stopped before the gate. A minor does not add a required
parameter to a public function (RELEASING.md, *Choosing the version*), so the
repair below is a patch, and everything in this entry is 1.1.1's.

- **`measure()` takes its 1.0 form again** (ADR 0058 §4, note of 2026-11-09).
  Left out, `marker_root` is derived from a `FileResultStore`: the project it
  lives in, which is the directory `digline run` and the MCP server pass, so a
  run started the 1.0 way marks its calls as the gate's. `None` still says
  that nothing can be recording. **What is left of the break:** a call without
  `marker_root` on a store that is not a `FileResultStore` is refused, with a
  `TypeError` that names the argument, rather than run with no marker. Such a
  store names no project to write the marker under.
- **A public callable cannot gain a required parameter unseen.**
  `tests/test_public_signatures.py` holds every name in the `__all__` of
  `digline.core`, `digline.run` and `digline.host` to the required parameters
  it had at `v1.0.3`, read by `tools/public_signatures.py`. Read against
  1.1.0's tree, it names `measure`'s `marker_root` and nothing else.

**1.1 is a minor because the schema moves**: the run document is at schema 23, and
`digline migrate` takes a document from 22 by a step that writes nothing. No
public name is removed or renamed and no exit code changes.

- **Schema 23: a recorded response keeps the trajectory the checks read live,
  and a case keeps what a person said of a reviewed answer**, four passengers,
  each additive and absent where it was not recorded:
  - **`RecordedResponse.finish`**, why the reply ended, and
    **`RecordedResponse.tools`**, the names the target reported (ADR 0057).
    `ToolsCalled` reads both live, and the document did not keep them, so a
    reply that ended on a tool call and named none was `error` live and `fail`
    replayed, and a target whose two lists disagreed was judged on one live
    and on the other replayed. Where `tools` was not recorded, the replay
    derives the names from `tool_calls`, as before.
  - **`RecordedResponse.steps`**, the trajectory as steps: a `model` step per
    call to a model and a `tool` step per tool call it asked for (ADR 0060
    §5). The replay hands them back, so `MaxSteps` is re-judged where the run
    recorded steps, and refused by name where it did not; `Subsequence`,
    `Before` and `Never` read the steps where they were recorded, and the
    names otherwise. Steps whose calls are not the response's `tool_calls`,
    in the same order, are refused rather than recorded. A recording keeps
    them in its response too, a single call's as an episode's, and an episode
    is told by the id of its own (ADR 0060 §6).
  - **`CaseResult.reviewed`**, on a reviewed answer alone: the check it is
    for, by name and identity, and the person's `good` (ADR 0059 §1). The
    answer itself is never written.
  - **The replay's refusal narrows.** A target that reported names and no
    calls is re-judged for `ToolsCalled`, where it was refused.
    `ToolCalledWith` reads the arguments, which only `tool_calls` carries, and
    is still refused.

  The three on a recorded response are written where the target reported
  them, under `record_responses`, with no switch of its own. A document
  written before 23 records none of the four, and **no stored document
  changes its verdict**: absent is *not recorded*, so it replays exactly as
  it did.

- **`digline view` listens on 127.0.0.1 and nowhere else, and `--host` is
  gone**: a command that passes it is refused, exit `64`. A CLI option
  removed, which moves the minor (*Choosing the version*). Anyone who served
  the view beyond loopback loses that, and it is the case ADR 0032 §4a filed
  (ADR 0061 §4.1).
- **Every response of `digline view` carries a Content-Security-Policy**,
  `default-src 'none'; style-src 'self'; script-src 'self'; form-action
  'self'; frame-ancestors 'none'`, with `X-Content-Type-Options: nosniff`
  and `Referrer-Policy: same-origin`. No page carries a style or a script
  inline, and a test parses every page the server sends to hold that
  (ADR 0061 §4.4). `same-origin` and not `no-referrer`, under which Chrome
  sends `Origin: null` on a form posted to its own page, the origin check
  refused it, and no form wrote, promotion included; a request with
  `Origin: null` is refused in a sentence that says what sends it.
- **A promotion from `digline view` answers a `303` to the runs page**, as
  every write does, so a reload reads and never promotes again (ADR 0061
  §4.2). It answered `200` with the runs page and *Baseline set to …*. The
  page the `303` leads to reads the baseline back from the store, and when
  the list of runs cannot be drawn it still says which run is the baseline
  and when it was promoted, beside *The list of runs could not be drawn: …*
  (friction 59). A refused promotion is a `400` with the refusal, where it
  was a `200`; nothing was written, so it is never the `303`.
- **The runs page draws *Make baseline* only where the store would promote**,
  and asks it with the store's own functions rather than a list of its own:
  `digline.host.promotion_refusal` gives the refusal a promotion would raise
  first, the document's conditions and then the pins, and the page draws its
  marker, which says why when hovered. The conditions it ignored now have
  one: a replayed run, a judge that contradicted a person (#910), a lost
  scale, a pin that moved, an artifact that may not leave the perimeter and
  a run that does not reconcile; a run that judged nothing says that rather
  than how many cases errored. Condition 8, the baseline
  moved since the page was drawn, stays the write's. A run so marked stays
  comparable.
- **`digline view` starts without `--suite`**, and serves a tenant's pages:
  *Where you are* is its `/`, and the recorder beside it. The tenant is
  `--tenant` or the one `.digline/` holds; from the fourth state on the page
  lists the suites the store holds, with the command that serves one.
  `--allow-promote` is refused without a suite. With `--suite`, `/` stays the
  runs and the menu opens with *Where you are*, as before.
- **`digline view` reads its suite again when a file beside it changes**: a
  `[capture]` written, or a case imported, while it runs is on the next page,
  where it used to read as *no suite yet* and as no case until a restart.
- ***Where you are* shows each language's lines with the page's tenant and
  suite**, where it showed the documentation's example, `acme` and `triage`,
  above a command that named the page's; each language links its own page.
  Before `--from _unassigned` it says to declare `[capture]` first, for a
  suite that declares none, which the import refuses. The keys two setups
  differ on fit the page, as the answers table does.
- **The recordings page fits its answers in the page**: the column that
  names an answer sat outside the box on a wide table, and the command under
  the button was cut at the box's edge. The table's cells wrap, the date
  excepted, inside a box that scrolls rather than run off the page, and the
  command wraps; a copy of it is still one line.
- **`digline view` opens its menu with *Where you are***, which reads
  `.digline/` and says the next step: one state of eleven, the first that
  holds, from *Nothing recorded yet* to *Nothing to do*, each with two
  sentences, the command, and the page that says more. It is
  `digline.host.where`, which writes nothing and renders nothing, so a
  command can print the same value. A command it names is shown and never
  run; the recorder's switch is a button only under `--allow-record`
  ([`docs/view.md`](docs/view.md#where-you-are)).
- **A second skill in the Claude Code plugin, `proposing-a-suite`**, copied
  byte for byte to `.claude/skills/`, where skills.sh reads it, and the
  same procedure in `AGENTS.md` for any other agent: how an agent proposes a
  first suite by digline's method. It reads what was recorded and reviewed
  (`digline record status`, the grouped listing of `digline record import`,
  the reviewed answers), chooses the checks from the tree in
  `docs/metrics.md`, writes the suite with at least one case it fails on, runs
  it once, and hands it over as a proposal: it never marks an answer, promotes
  or imports, and the commit is the person's. A test holds every command,
  flag, metric and page it cites to the CLI, the registry and the docs. A page
  says the three rules: [Letting an agent propose a suite](docs/proposing-a-suite.md).
- **`digline suggest`, new: a first suite, proposed and never marked**
  (ADR 0063). It reads the suite's recordings, the reviewed answers in its
  capture file and its runs, and writes `suite.proposed.toml` beside the
  suite, or, for a suite that does not exist yet, named with `--tenant` and
  `--repository private|public`, in the working directory. In it: the
  `[capture]` of a new suite; the checks every recording holds, `is_json`, a
  draft `json_schema`, `length`, `tools_called`, `subsequence`, `before`,
  `never` and `max_steps`, and the budgets where every recording carries a
  cost or a latency, none of them where a single recording contradicts it;
  the judged check the capture names, where the suite does not declare it;
  limits from the runs, and otherwise a placeholder, the strictest value its
  check accepts, marked; a counterexample, the reviewed noes or a case
  constructed and marked as constructed; and a calibration skeleton. It
  chooses no case and marks nothing, no command reads the file, and a file
  already there is refused by name. What it assumed is said on standard
  error in the words of the `proposing-a-suite` skill's fifth step, and no
  recorded text reaches either stream. The skill, `AGENTS.md`,
  `docs/record.md` and `docs/proposing-a-suite.md` start from it
  ([`docs/suggest.md`](docs/suggest.md)).
- **`digline suggest` asks an assistant, where one is declared** (ADR 0063
  §4). `[suggest] model = "provider/model"` in a suite.toml, or `--model`,
  which wins, names a model of its own, never the suite's judge. It is built
  and called as a judge is, through the provider plugin, and says what it
  will cost before the one call. Under `"private"` it reads the suite's
  recordings and reviewed answers, the newest of the setups in force, at most
  50 recordings and 200,000 characters; under `"public"` it reads their shape
  and never their text. It writes rubrics, a sentence of why per check,
  limits in place of placeholders and a counterexample into the proposal,
  each marked as its own. A check it adds, a key outside its reply's form or
  a limit less strict than the runs measured is discarded and counted. With
  no model declared nothing is called, and the proposal is what it was.
- **`digline where --tenant T [--suite S]`, new: where the project is, on
  the command line.** The reading *Where you are* lays out on its page, the
  first of eleven states that holds, the counts that put it there, the command
  for the next step and the page that says more, printed in English or with
  `--locale it`. `--json` is the same reading for a program, and digline-mcp's
  `where` returns it. It reads and writes nothing, and exits 0 whenever it
  could read the store. The next step's command and the pages moved from the
  view into `digline.wire.where`, which both read (`docs/view.md`).
- **`digline record import --json`**: the listing for a program, the
  declaration, the setup in force per form and, per group, the shape and
  counts, with no input, no answer and no answer's id. It says where a yes or
  a no is given, a page of `digline view`, and is refused beside `--good`,
  `--bad` and `--by`, with the reason: a yes or a no is a person's, given by
  reading the answer (ADR 0023 §9, as noted 2026-11-06).
- **`digline record compare --json` carries an episode's shape** beside each
  setup: `calls`, how many model calls its episodes made, and `models`, the
  models its calls name, which are values of the configuration and travel as a
  run's do. Added keys: `OUTPUT_VERSION` does not move.
- **The recordings page says *case from the first call* beside an answer's
  id**, where the proxy read an episode with no case given and took its
  first call's, as `digline record import` says it after the input
  (ADR 0062 §3).
- **`digline record import` says the cases file from the repository**, in
  the declaration and in the line after a write, the same from a `suite.py`
  and a `suite.toml`: one printed it whole and the other as typed.
- **`digline record import` writes a `suite.toml`'s cases file beside the
  suite when `--root` is elsewhere.** With both paths relative, the file was
  written under the root, and the suite then refused to load for the cases
  it did not load.
- **One stylesheet for the HTML report and the view, and the report's look
  changes with it**: system fonts, tabular figures, and a light and a dark
  theme from `prefers-color-scheme`. `digline report` still writes one
  self-contained file with the sheet inline and no script; the view links
  to it at `/static/digline.css`. What a report says, and its order, do not
  change. `digline.report.VIEW_CSS` is gone, folded into
  `digline.report.SHEET` (ADR 0061 §7).
- **uPlot 1.6.31 (MIT) is shipped inside the package**, with its licence
  beside it, and served with one script of digline's: uPlot draws one case
  over time across setups, and digline's script keeps the command line under
  each form equal to the form. Every page reads, and every form writes,
  without JavaScript (ADR 0061 §7).
- **`digline view --allow-record`** serves the page's two writes: the
  recorder switched on or off, and recorded answers written as cases with a
  person's yes or no and the name they type. Each calls the function the
  command calls, answers a `303` to the page that reads it back, and needs
  the cookie of the browser that opened the printed address. Under each
  button is the command that does the same thing. Without the flag there is
  no form, and a POST is a `404` (ADR 0061 §2, §4).
- **`digline view` shows the proposal `digline suggest` wrote**, read only,
  at `/proposal/<tenant>/<suite>/` and in the menu: what it declares, each
  check in the file's order with why it is there, the placeholders marked as
  such and a value the assistant wrote marked as not measured, the
  counterexample and the calibration skeleton, and the command that writes
  one, without and with `--model`, shown and never run. It is looked for
  where `suggest` writes it, beside the suite's file or, for a suite that
  does not exist yet, in the root and the server's directory, and takes no
  POST. `digline where` names it in `no_suite_yet`, in its sentence and in
  `--json` as `proposal`, a path relative to the root or `null`, and the MCP
  server's `where` with it (ADR 0063, as ruled 2026-11-09).
- **The recorder's three views in `digline view`**, in the menu of every
  screen: the recordings of the suite as `digline record import` lists them,
  each answer with the first 200 characters and a page for the whole of it;
  its answers across setups as `digline record compare` shows them, two
  setups side by side with the keys they differ on, and a chart of one case
  over time; and the tenant's recorder as `digline record status` says it,
  opening with four figures. Each calls the command's own host function and
  says what the command says, refusals included. Without `--allow-record`
  they read only (ADR 0061 §1). The recorder's page says, beside the files
  that are not recordings, how many processes keep recordings and no counts,
  whose unrecorded calls are *not counted* (ADR 0062 §2).
- **Views from other packages**: an entry point in `digline.views` adds a
  read-only page at `/x/<name>/`, listed in every screen's menu with the
  package beside it and loaded the first time it is asked for. The contract
  is `digline.report.View`, `ViewContext` and `MenuEntry`. A name that is
  not lowercase letters, digits and hyphens, or one two entry points share,
  stops the server at its start, named (ADR 0061 §5).
- **A judge says whether `spent_usd` is the whole of its cost**:
  `JudgeBase.every_cost_known`, new and additive. It is `False` from the
  first call whose usage was not read or whose cost could not be computed,
  read off `uncounted_calls` and `unpriced_calls` as a run's judge line reads
  them, and stays `False` for the life of the judge. Such a call adds nothing
  to `spent_usd`, so a `0.0` could be a judge that cost nothing or one none
  of whose calls could be priced, and outside a run nothing told the two
  apart (#569; reported by the brief project). `spent_usd` does not change.
- **A recording is no longer `fsync`ed**: it is still written to a temporary
  file and linked into place, so no reader sees half of one, and it is
  durable at the operating system's pace, so a crash of the machine may lose
  the last recordings. On a CI Linux runner, writing one recording with its
  sync took 21 to 117 ms, and held the caller, an event loop among them, for
  as long (ADR 0058 §10).
- **An agent's steps, live**: `metadata["response"]["steps"]`, one `model`
  step per call and a `tool` step per tool call, beside `tools` and
  `tool_calls`, which do not change. A run reads every call a target makes
  through a client `digline.recorder.wrap()` returned, recorder on or off,
  through `execute(around_target=...)`, which `digline run` and the MCP server
  pass; the response then sums usage and the model's time, without the tools'
  (ADR 0060 §1–§3).
- **`digline record compare`**, new: a suite's recorded answers, case by
  case, under each setup in the order they were recorded, with `--case`,
  `--since`, two setups side by side with `--setup A B`, the keys they
  differ on with `--show-setup`, and `--json`, which carries digests and
  never the recorded text. It judges nothing and writes nothing.
- **Four checks on an agent's steps**: `Subsequence`, `Before`, `Never` and
  `MaxSteps(limit, count=)`, in Python and in TOML. The three on order read
  the steps, or `tools` where there are none; `MaxSteps` reads the steps
  alone. A suite that declares two of them that cannot both pass is refused
  (ADR 0060 §4).
- **`Case.reviewed_answer`, a person's yes or no about an answer, and the
  judge measured against it**: `ReviewedAnswer(output, check, good, input)`,
  in Python and in a cases file. The suite checks that `check` is one judged
  assertion and that it samples at least twice. The target is not called for
  it, only the check it names runs, and **a judge that contradicts the person
  exits `1`**, from `report`, `explain` and `compare`, with or without a
  reference, counted on the headline by direction, `reviewed_passed_no` and
  `reviewed_failed_yes`, and named in its sentence. It is in no aggregate,
  `reviewed_excluded`; the report shows each beside what the judge said, next
  to the calibration section; a replay re-judges it from the declaration; and
  `contradicted(run)` reads it from a run alone. `digline run` exits as it
  does for a lost scale, says the contradiction on stderr and names
  `explain` next. **`promote` refuses a run with a contradiction**,
  `ContradictedRunError`, promotion's condition 12, naming each case and
  which way the judge went (ADR 0059 §1, noted 2026-11-04). On the wire,
  `compare --json` and the run document gain the keys, and `OUTPUT_VERSION`
  stays 5.
- **`explain` names each calibration case outside its band, and each
  reviewed answer the judge contradicted**, where it said a count: the case,
  the check, the score, the band and the side it landed on, `above` or
  `below`, and for a reviewed answer which way the judge went. The text says
  them in the tally's sentence; `explain --json` gains `bands` on the
  `calibration` fact and `contradictions` on the `reviewed` one, beside the
  count and only where there is one, added keys under `OUTPUT_VERSION` 5. The
  report's sections said this already. The run document does not change
  (ADR 0024 §4.5, ADR 0059 §1).
- **`explain` says a contradicted reviewed answer among what the run found**,
  where it said *Nothing in this group*: a check of the kind `contradicted`,
  first, with what the person said, `good` on the `--json` fact.
- **Nothing a run does is recorded.** With the recorder on, a run's target
  and judges called a wrapped client and their calls were filed as the
  application's, under the suite the call site named. Inside a run the
  wrapper now collects and writes nothing, no count moves, and an
  `episode()` is an empty context: `digline.recorder.running()`, which
  `digline run` and the MCP server enter around `execute()`, and
  `collecting()` for the target's calls on their own.
- **`digline record import --from _unassigned`** lists the calls that named
  no suite as the named suite's, under its capture declaration, and writes
  the answers named into its cases file; the recordings stay where they are.
  Each answer shows the function its calls were made from, `made at:`.
- **An episode's recorded response carries `finish` and `tools`**, read off
  its steps as a run reads them live. `RECORDING_VERSION` stays 1.
- **`record_responses` is listed among `[suite]`'s keys**, which already read
  it, and **a value that is not `true` or `false` is refused**, in TOML and in
  Python: `"no"` is a truthy string, and a data suite that said it recorded
  every answer. This breaks a suite that loaded with such a value.
- **The declarative page says an agent lives in a `suite.py`**, as a target
  that is a function, and links where its target and its steps are
  documented.
- **A page, *Calibrating a judge*** (`docs/calibration.md`): reviewed
  answers, calibration cases, the labelled aggregates and `Repeated`, in one
  suite, with what to read and where. It writes down the convention the
  confusion matrix counts by: a check's `pass` is agreement with the label,
  so with a judge named as `over` a negative it rightly fails is counted a
  false positive.
- **A suite that declares a tool argument digline cannot tell apart is
  refused, and this breaks a suite that loaded before**: a `date`, a `time`,
  a class, a function or any value that `ToolCalledWith` compared as
  `"<TypeName>"`. From TOML the right value sent as JSON text failed, and only
  the placeholder passed; from Python any other `date` passed. The refusal
  says where the value is and to declare it as the model sends it, a date or
  a time as its ISO 8601 text (ADR 0018 §5).
- **`digline record import` writes reviewed answers**, by `--good ID` and
  `--bad ID` with a mandatory `--by NAME`, in place of `--positive` and
  `--negative`, which never shipped. An id names an answer to an input, and
  the listing groups the answers by the shape of their output, counts each
  group and ranks nothing. The source declares its `check`, and a `suite.toml`
  declares it as a `[capture]` table, with `cases` an array of files.
  `Suite.deterministic_output` makes a yes also write an `expected`. The
  declaration is printed at every use (ADR 0059 §2–§4).
- **The recorder writes each answer's input**, which the import puts beside
  the answer for the judge and refuses an answer without: a call's case
  `messages`, made, streamed or awaited, and an episode's whole case, as JSON
  text. Without it no answer the recorder kept could be written as a reviewed
  answer. `RECORDING_VERSION` stays 1.
- **The recording is a public contract**, on a page of its own,
  [`docs/recording-format.md`](docs/recording-format.md), for a program in
  another language that writes one. A float enters `setup_digest` as text in
  one form Java and Python both write. `recorded_at` is UTC written with
  `+00:00` and nothing else, refused by name otherwise, and the import
  compares it as an instant. The `label` compartment is gone, and a file
  written with one is still read. `digline record status` says *not counted*
  of a process that keeps no counts file, and `--json` carries it as
  `recordings.uncounted`. `RECORDING_VERSION` stays 1 (ADR 0062 §2).
- **`digline record proxy --tenant T`** records the calls of an application
  in any language, which points its SDK's base URL at it: OpenAI's and
  Anthropic's, whole and streamed, under the same switch, into the same
  files, with the same digest and counts as `digline.recorder.wrap`. It
  listens on `127.0.0.1` alone, and passes each reply on as it came. The
  suite comes from `X-Digline-Suite` or a `/suite/<name>/` path,
  `X-Digline-Episode` makes an episode of the calls that carry it, and
  `--upstream ROUTE=URL` sends a route to a gateway or a compatible endpoint.
  Each plugin reads its route through a new entry point,
  `digline.recording_wire`. An episode whose case nobody gave says
  `case_from_first_call`, and the import shows it (ADR 0062 §3).
- **`docs/record-node.md`, digline for Node**: the three lines a Node
  application needs to be recorded through `digline record proxy`, the base
  URL, `X-Digline-Suite` and `X-Digline-Episode`, each a line the new CI job
  `through-the-proxy` runs. That job sends one request from Node's `openai`
  and `@anthropic-ai/sdk`, from LangChain4j's OpenAI model in Java and from
  Python's SDKs, single and streamed, through the proxy to a fake provider,
  and holds that it is recorded with one case and one setup digest whatever
  language sent it, and that `digline record import` lists it electable. It
  is not a required check (ADR 0062 §5).
- **`digline record proxy` records Bedrock's `converse` and
  `converse-stream`**, with `digline-bedrock` installed. The AWS SDK's
  request is checked to be signed with the credentials boto3 finds on the
  proxy's machine, a 403 that says why where it is not, then signed again
  with them for Bedrock, and the start prints
  `AWS_ENDPOINT_URL_BEDROCK_RUNTIME`. A stream that carries an error after
  it began is counted `stream error`.
  In an episode, a tool step is now closed by the result the next call sends
  back to the model, with the provider's status where it carries one. A
  path a plugin reads goes to that provider whatever the headers say: boto3
  sends a Bedrock API key as a bearer, which would otherwise have gone to
  OpenAI, and is now refused. Measured against a fake Bedrock only: the one real call made was
  refused for its key (ADR 0062 §3).
- **A recorder for Java, as a file to copy**:
  `recorders/java/src/main/java/dev/digline/DiglineRecorder.java`, the JDK
  alone, which writes the recording to its contract (ADR 0062 §4). It reads
  the tenant's `recorder.toml` with the rules digline reads it with, in
  development and in production, names a suite, an episode and an attached
  thread per thread, and never fails the application's call. It keeps no
  counts file, so `digline record status` says *not counted* of its process.
  The CI job `recorder-java` holds it to fixtures digline's Python writes, a
  recorded call byte for byte among them, and imports what it writes with
  digline alone.
- **Three hooks hand it a Java client's calls**, each a file to copy beside
  it: `DiglineOkHttp.java` for the official OpenAI Java SDK and any OkHttp
  client calling Chat Completions, `DiglineAnthropic.java` for the official
  Anthropic Java SDK's own interceptor, and `DiglineAws.java` for Bedrock's
  `converse` and `converseStream` in the AWS SDK v2, the model's id read off
  the path. Whole and streamed, each divides a request and reads a reply as
  its provider's map does, held byte for byte to the file the plugin writes
  from the same bytes, and run on each SDK's real client against a fake
  provider. [`docs/record-java.md`](docs/record-java.md), *digline for
  Java*, says which door a Java application takes, the proxy for LangChain4j
  and Quarkus, and what stays out: Spring AI, not measured, and a call made
  through an asynchronous client, which reaches the hook on another thread
  and is recorded under `_unassigned`.
- **The Java recorder's call site skips LangChain4j's frames**, as it skips
  the SDKs': a call made through LangChain4j is named by the first frame
  outside both, not by the library's class.
- **A recorder for Node, as a directory to copy**: `recorders/node/digline/`,
  Node alone, which writes the recording to its contract (ADR 0062 §4, as
  amended 2026-11-06). Its writer reads the switch as digline does, in
  development and in production, and names a suite, an episode and an attach
  through `AsyncLocalStorage`. `diglineFetch` is the `fetch` given to the
  OpenAI and Anthropic SDKs, for Chat Completions and Messages, whole and
  streamed. `diglineAws` is a middleware of Bedrock's runtime client, for
  Converse and InvokeModel with an Anthropic model, single and streamed: AWS's
  event stream is read by `eventstream.mjs`, with no package, and a stream
  whose checksum does not match, or that carries an exception, is counted
  *stream error*, as the proxy counts it. A reply is recorded only where it
  is 2xx, and the application's call never fails because of the recorder. The CI job
  `recorder-node` holds it to the fixtures Java's recorder is held to and
  imports what it writes with digline alone, and `through-the-proxy` holds
  that the same request gives the same digest through it as through the
  proxy. [`docs/record-node.md`](docs/record-node.md) now starts with it, and
  the proxy is the second door.
- **`docs/record-java.md` says what a Java team does around the files**, from a
  user's pass over it: how to install the `digline` command as a tool of its
  own, `uv tool install digline --with digline-openai`; how the gate runs a
  Java app, a `suite.toml` with an `http` target at the app's endpoint and a
  judge by coordinates, and that a suite of reviewed answers alone never calls
  the target; a `suite()` inside an episode, without which the turn's calls are
  `_unassigned`; and an asynchronous call, which the SDKs make on their own
  thread and an `attach` in its callback reaches too late, made instead with
  the synchronous client on a thread that names its suite and episode. Every
  Java line on the page is run by the Java tests, and its `suite.toml` is
  loaded by digline's. `docs/record.md` no longer lists Java among the
  interceptors not yet written.
- **A tenant is a name, whole: `acme\n` is no longer one.** The store's
  check matched against `^…$`, where `$` also matches before a final newline,
  so `digline view --allow-record` made a tenant directory named `acme\n` from
  `POST /recorder/acme%0A/`. It is `checked_name` now, the one function a name
  passes before it is a path under the store, called where a tenant arrives:
  the view's addresses, `wrap()`, which read a switch file outside `.digline/`
  for `tenant="../outside"`, and the Java writer, held to the same names.
- **The gate no longer records itself as traffic.** A `digline run` whose
  `[target] http` is an application that records its calls in another
  process, behind `digline record proxy` or through the Java recorder, filed
  the run's own calls, and its `HEAD` before the first case, as the
  application's. While a run is in progress it now keeps a marker in
  `.digline/<tenant>/runs/.gate/`, and every writer still records a call made
  then and marks it `origin: "gate"` with the run's key in `run_id`. Lists,
  the import, `where` and `compare` leave those recordings out, and *since the
  last import* does not count them; `digline record status` counts them as
  *from gate runs*, and names a marker a killed run left behind. Two optional
  keys, so `recording_version` stays 1. `docs/declarative.md` now says what
  only `docs/api.md` said: the `HEAD`, and that an application answers it
  without calling the model (ADR 0058 §4, ADR 0062 §2, amended 2026-11-05).
- **A sampled check on the steps says what each sample said.** `Subsequence`,
  `Before`, `Never` and `MaxSteps` name the tools in their reason, and a suite
  that samples folded it into *mean of 2 samples (0.000000, 0.000000)*. The
  folded reason now ends with each distinct sample's reason, once, with how
  many said it; a judge's reason is not added. `Subsequence`'s red reads
  *expected 'search', 'answer' in this order, saw 'answer', 'search'* (ADR 0018
  §1, noted 2026-11-05).
- **An episode's reviewed answer carries its steps, and the suite's trajectory
  checks run on it.** `ReviewedAnswer.steps`, written by `digline record
  import` for an answer taken from an episode, in the run document's form. The
  six checks on a trajectory run on the case beside the named check, and on a
  yes a red one is a contradiction, exit `1` and refused by `promote` like the
  named check's. An answer without steps is asked its check alone, as before
  (ADR 0059 §1, amended 2026-11-05). `run` and `explain` say who contradicted,
  in one sentence: the judge, or *a check on the steps … : before, on case
  T3*, or both; and explain's list of what it found has every contradiction,
  the judge's and the steps', where it had only the judge's. `compare` says
  that sentence too, and its headline and explain's tally count answers, each
  once: a yes whose steps went red on `never` and on `max_steps` was *the judge
  contradicted a person on 2 reviewed answers … failed 2 the person said yes
  to*, and is *checks on the steps contradicted a person on 1 reviewed answer:
  never, on case T3; max_steps, on case T3, and the case fails*, with each
  contradiction and its direction after it. `reviewed_failed_yes` and
  `reviewed_passed_no` in `compare --json`, and `count` on explain's
  `reviewed` entry, count answers too, as ADR 0059 §1 counts the cases.
  `promote`'s refusal of such a run says the same sentence and names each
  answer once: *checks on the steps contradicted a person on 1 reviewed
  answer: never, on case T3; max_steps, on case T3, by answer T3 (failed a
  yes)*, where it said *2 reviewed answer(s) the judge contradicted*.
- **`digline run` names `explain`, never `promote`, after a run whose own exit
  is not 0**, and says why on a contradiction: *reads this run back; a check
  contradicted a person*, the judge or one on the steps. Measured: every cause of a lone run's 1 or 2 was
  already one `promote` refuses, so the line changed only in its words.
- **The recorder page of `digline view` says the calls from gate runs**, as
  `digline record status` says them, under the table of suites: *suite
  refunds: 2 from gate runs, kept apart: not listed, imported or compared*,
  and in Italian on `?locale=it`. The `proposing-a-suite` skill says where the
  checks on the steps go, that every case is asked every check, and that a yes
  on an episode is a yes to its steps too.
- **Bedrock's `invoke_model` is recorded for an Anthropic model, and counted
  by name for any other.** `invoke_model` and
  `invoke_model_with_response_stream` passed through the recorder in process
  and the Java hook with no trace, and through the proxy as *route not read*.
  Now the three read an Anthropic model's body with `digline-anthropic`'s map,
  which `digline-bedrock` depends on, and the Java hook with the new
  `DiglineMessages.java`, which `DiglineAnthropic.java` uses too. Titan,
  Llama, Mistral and embedding models are not recorded: each call is counted,
  *model family not recorded* or *embeddings not recorded*, and standard
  error says it once a family. `docs/record-java.md` lists the files each
  port copies, and the Java hooks no longer need `DiglineOkHttp.java` to
  compile (ADR 0062 §2, noted 2026-11-05).
- **Three more patterns are anchored whole**: a window's date, an endpoint's
  host and a journal leg's name matched with `^…$`, where `$` also matches
  before a final newline. They are `\A…\Z` with `fullmatch` now. Measured:
  only the journal leg was reachable, a file named `<key>.1\n.jsonl` read as
  a leg of `<key>`; `urlsplit` drops a newline before the host is matched,
  and `strptime` already refused a date with one.
- **The Claude Code plugin's hook asks before an import that writes and
  before `digline record on`**: `digline record import` with `--good` or
  `--bad`, and `record on`, which decides what of an application's calls is
  kept. The listing, `off`, `status` and `compare` are not asked about.
  `digline record` now refuses an abbreviated option, so `--good` and `--bad`
  have no other spelling for the hook to miss.
- **A suite that declares a capture may hold no case yet**, so the first
  `digline record import` into it, which is what writes its cases, is no
  longer refused with *declares no cases*. Its run judges nothing and exits
  2. Without a capture an empty suite is refused as before.
- **A suite whose cases are all reviewed answers or calibration cases may
  leave its target out**, in `suite.py` or as `[target]`: the run never calls
  the target for either. Run, `rejudge` and `promote` treat it as any suite.
  A case the target answers needs one, and the refusal names that case
  (ADR 0059 §1).
- **`digline record on` says what production is in every language**: an
  application that resolves its tenant per request, `wrap(tenant=callable)`
  in Python or `DiglineRecorder.production` in Java, and never the proxy.
- **`digline record compare --show-setup`, and the view's setups page, show a
  list of messages by its first message's text and how many there are**, a
  `system` the way Chat Completions carries it. It was the list as JSON, with
  its quotes escaped.
- **`digline record import` reads the setup in force per form**: the newest
  among the episodes for an episode, among the single calls for a single call,
  and each group says its own. An episode recorded last no longer puts every
  single call under an earlier setup, so an answer reads the same in a suite's
  listing and with `--from _unassigned` (ADR 0059 §3). The listing's head no
  longer names one setup.
- **A call the provider refuses is counted `provider error <status>`**, 4xx or
  5xx, and not recorded, by the Python wrapper (once per call), the proxy, and
  the Java and Node hooks (once per attempt, so a retried 500 counts beside
  the recording it led to); `digline record status` shows it among the calls
  not recorded where the writer keeps counts.
- **`digline record proxy --upstream` names the package** for a route whose
  plugin is not installed, as the start does; and a client that closes its
  connection is one line on standard error, never a traceback, its call
  counted `client gone`. `docs/record-node.md` says the proxy's machine needs
  the plugins and the application does not, and the SDK versions it was
  measured with.
- **A `suite.toml` prices its judge beside the coordinate**, with
  `judge_pricing`, the rates of `[target.pricing]`; a judge whose model has no
  price says that key where its cost is asked, where it said *Pass
  `pricing=` to the target*, which a TOML file cannot write (ADR 0007 §3).
- **An episode's setup is a set, written down and exposed**: its calls'
  setups, the order not counted and each once, and the commit; a declared
  `setup=` wins whole. It was already so in the Python and the Java recorder,
  and is now one function, `digline.core.recording.episode_setup`, which the
  recorder writes with (ADR 0058 §8).
- **`digline record compare` and the view's *Across setups* show an
  episode's shape**: beside its setup, how many model calls its episodes made
  and the models its calls named; `--show-setup` shows `child_setups` one per
  line, each with its model. `--json` is unchanged.

### Examples

- **`examples/langgraph` shows the four checks on the steps.** The order the
  agent keeps was `ToolsCalled`, the whole sequence; it is now `Before` for
  the policy, no refund without a lookup before it, and `Subsequence` for the
  job, a lookup then a refund with anything between. The agent is given a
  third tool, `cancel_order`, that `Never` holds no case calls, and
  `MaxSteps(limit=3, count="model")` bounds its turns at the three the
  baseline measured in every case. The target reports its steps beside its
  calls, and the baseline is promoted again: six runs on the scripted model
  gave one set of verdicts.

### Security

- **A name becomes a path through one function**, `joined_inside`, which
  normalises the path and holds it under its root wherever the store joins a
  tenant, a suite or a run key (the recorder, which does not import the
  store, restates it in the same form); and the view's bar finds the runs'
  link in linear time, where a page of many lookalike links took quadratic
  time.
- **`digline record proxy` with no `--root` starts.** `joined_inside`
  held its paths as written, so under the default root, `.`, it refused
  every one, `.digline/acme/recordings is not inside .`, exit `70`. It now
  holds them as absolute paths and returns them as written, in both copies.

### Seen working in a browser — both walkthroughs, owed and run

- **The walkthrough for `digline view --allow-promote` ran on 2026-11-09,
  before the tag, by Alessandro**, in Chrome 156.0.8078.80 on macOS
  (arm64), one browser engine, on the release head `2aa1b117`. **It was
  owed:** the promote form changed after 1.0.3, and *Make baseline* now
  answers a `303` (ADR 0061 §4.2). Steps 0 to 6 went as written, in a store
  built from the quickstart in `/tmp/walk`.
  - **Which digline ran:** step 0 printed the release worktree's
    `src/digline/__init__.py`.
  - **The promotion worked.** *Make baseline* moved the baseline from the
    13-53-59 run to the 13-54-25 run, read in `git diff`.
  - **The refusals, each a 403:** no cookie, in a private window (step 4); a
    cookie not issued by this start, after a restart (step 5); and step 6's
    three, the address *already been opened*, the button with no cookie, and
    the baseline unmoved in `git diff`.
- **The walkthrough for `digline view --allow-record` ran on 2026-11-09,
  before the tag, by Alessandro**, its first run by a person, in the same
  browser on the same head. **It was owed:** 1.1.1 is the first release that
  carries the flag. Steps 0 to 6 went as written, in the store the script
  builds in `/tmp/walk-record`.
  - **The answers.** Two answers, each with `--good` and `--bad`, and no
    button that writes them all. The line under the button followed the
    form, with `--by 'Ada Lovelace'` quoted. Both were written, `--good` and
    `--bad`, and `captured.json` held `reviewed_by` *Ada Lovelace* and `good`
    `true` and `false`. A reload wrote nothing again.
  - **The recorder.** *Switch off* wrote `on = false`. The line under
    *Switch on* read `--sample 0.5`, with the point. *Switch on* wrote
    `on = true` and `sample = 0.5`.
  - **The refusals.** Step 5's two, on an untouched store: *--by NAME is
    missing* and *invalid float value: 'x'*, with no file changed. Step 6's
    two, each a 403: *no cookie* and *already been opened*.
  - **The store held four recordings for the script's two calls**, and the
    proxy did not write them twice. Each of the four has a latency of its
    own, and they came in two pairs whose `recorded_at` are 20.4 s apart, so
    four calls reached the proxy. The same script run again, with the proxy stopped by
    SIGINT, left alive past two intervals, or sent one call, wrote one
    recording per call.

## digline-mcp 0.9.0 — 2026-11-10

Published by its own tag, `digline-mcp-v0.9.0`, after digline 1.1.1 was on
PyPI. **A minor**, as `RELEASING.md`, *Owed at the cut*, ruled for this
release: its floor on `digline` rises from 1.0.2 to 1.1.1, and a floor is a
thing users rely on.

- **Thirteen tools: the five of the first verbs join**, and none of them writes
  ([ADR 0011](docs/adr/0011-the-mcp-server.md) §1, as noted 2026-11-06).
  `where`, `record_status`, `record_listing`, `record_compare` and `suggest`
  read what a project holds before its suite gates anything, each the
  command line's `--json` of the same reading, whose command its description
  names. Two differences are declared: `record_status` says its paths
  relative to the repository's root, and `record_compare` names each case and
  answer by its number in the answer, where the command line prints the
  digest of the input and of the text. No recorded word reaches an answer.
  `where` carries the next step in words, `next.say`, the sentence `digline
  where` prints under its title, where `next.command` is `null` because the
  step is an edit, as `no_suite_yet`'s suite to write; `digline where --json`
  carries it too, so the two stay equal key for key.
- **`where` names the proposal `digline suggest` wrote**, in `no_suite_yet`,
  as `proposal`: a path relative to the root, beside the suite's file where a
  suite is named and in the root where none is, or `null`. It is the same
  key `digline where --json` carries, equal key for key (#962;
  [ADR 0063](docs/adr/0063-suggest-a-first-suite-proposed-and-never-marked.md),
  as ruled 2026-11-09).
- **`run`'s `notes` say a contradiction**, as `digline run` says it on
  stderr beside the bill: *the judge contradicted a person on 1 reviewed
  answer*, or the checks on the steps by name and case. It was empty on such
  a run, which exits 0 while `compare` and `explain` exit 1, so an agent heard
  it only from them. A check's name and a case's id, under `--names project`
  their tokens, and no recorded word. `digline run --json` carries the same
  note (ADR 0059 §1).
- **`suggest` writes nothing and asks no model.** It returns the proposal's
  facts and the command that writes the file; what an assistant costs is said
  before its call, and a tool has no before, so the command with `--model` is
  in the answer for a person to run.
- **A yes or a no is not given here**: `record import --good` and `--bad`,
  `record on` and `record off` are absent, and the listing says where a person
  gives a yes or a no, a page of `digline view` at its default port.
- Under `--names project` the five are projected at the boundary: a check's
  name, a setup's key and a model are tokens, digline's own keys stay in clear
  as a run's do, and a cases file's path and the plugins installed are
  withheld.
- **The dependency is `digline>=1.1.1,<2`.** The five tools above read
  through `digline.host`'s `where`, `recorder_status`, `import_listing`,
  `listed`, `record_compare`, `suggest_for` and `suggest_new`, which 1.1.1
  is the first release on PyPI to carry (v1.1.0 is tagged and never reached
  PyPI). Against 1.0.3 the import raises `ImportError`.

## pytest-digline 0.6.1 — 2026-11-10

- **Each row of an episode's reviewed answer fails on its own check.** An
  episode's reviewed answer is asked the checks on its steps beside the one
  it was reviewed for, so one case has several rows (ADR 0059 §1, amended
  2026-11-05). 0.6.0 failed every row of a case where one check contradicted
  the person: the judge failing a yes failed the rows on the steps too, each
  with *Score unchanged*, while the summary named one contradiction. A row
  now fails where its own verdict contradicts the person, read off the run by
  case and check, and the case's other rows pass or fail on what they
  measured. The session's exit status does not change.

## pytest-digline 0.6.0 — 2026-11-10

- **`--digline-run` measures as `digline run` does.** Inside
  `digline.recorder.running()`, so with the recorder on none of the target's
  or the judges' calls is written as the application's traffic; and with
  `around_target`, so the calls a target makes through a wrapped client are
  read into its response, and a check on steps reads them (ADR 0060 §3).
- **A reviewed answer's row fails where the judge contradicted the person,
  and only there.** It used to read the delta's movement like any other row:
  a no the judge failed harder than in the reference failed its row, and a no
  the judge now passes, which the comparison calls improved, passed it. The
  row now reads the run's contradictions, as the suite's exit code already did
  (ADR 0059 §1). And its FAILURES line says the contradiction, *llm_rubric
  passed where the person said no* or *failed where the person said yes*,
  where it said the movement: on a reviewed answer added after the
  reference, *Checked here, not present in the reference*, which names
  nothing that failed.
- **Its floor on `digline` is 1.1.1**, the first core on PyPI with
  `digline.recorder.running`, `digline.host.around_target`,
  `digline.core.contradicted` and `AssertionDelta.reviewed`, which the two
  changes above read.

## digline-openai 0.7.0 — 2026-11-10

**A minor, because the package gains a function**: 0.6.0 carried no recording
map, and this release carries the maps and the reading of the wire that ADR
0058's recorder and `digline record proxy` load from it.

- **Its floor on `digline` is 1.1.1**, the first core on PyPI that reads the
  recording maps below and that has `digline.recorder.StreamReading`, which
  they import.
- **The package carries its recording maps for ADR 0058's recorder**:
  `digline_openai.recording`, under the entry point `digline.recording_maps`,
  for `chat.completions.create` (#874), streamed or not, and
  `chat.completions.stream` (#883), on `openai.OpenAI` and on
  `openai.AsyncOpenAI` (#885). The case is the messages after the leading
  `system` or `developer` ones, which are the setup's `system`; the setup is
  what else the call decides with, and not how it travels, streaming, or who
  it is for; the reply is read by the target's own `completion_of`, with no
  price list, so a reply without usage is recorded as *not recorded*. A stream is read with the SDK's own
  `ChatCompletionStreamState`, and reaches the application as it passes.
  Usage arrives in a stream only with `stream_options` `include_usage`, which
  the recorder never adds: without it the reply is recorded with no counts,
  and *usage not reported* is noted.
- **`digline record proxy` reads OpenAI off the wire** (#909): the entry point
  `digline.recording_wire` names `openai`, for Chat Completions, whole and
  streamed (ADR 0062 §3).
- **A call recorded with `extra_body` has the setup it has off the wire**
  (#919). The recorder's map merges `extra_body`'s keys into the setup at the
  top level, as the SDK merges them into the body it sends, where it kept them
  under a key of their own, `extra_body`. So a call recorded in process,
  through `digline record proxy` or by the Java recorder has one setup digest.
  No release of this package carried the earlier map, so the digest moves only
  for a recording made from this repository before #919. The stream readings
  are typed with `digline.recorder.StreamReading`, for the type checker alone
  (ADR 0062 §2).
- **The dependency is `digline>=1.1.1,<2`**. The cap is new since 0.6.0,
  which declared none (#862).

## digline-anthropic 0.9.0 — 2026-11-09

- **Its floor on `digline` is 1.1.1**, the first core on PyPI that reads the
  recorder's map this package has carried since 0.8.0, and that has
  `digline.recorder.StreamReading`, which the map now imports.
- **A reply handed back as the SDK gave it is recorded.** An agent that puts
  `reply.content` into its next call's messages passes the SDK's own models,
  which the map wrote as they came: the call was counted `not JSON` and not
  recorded, and its turn was written one model step short. The map now
  writes each model as the SDK sends it, and a value that is still not data
  is counted, and said once on standard error, by the key it sits at and its
  type, such as `messages[0].when holds a date`.
- **A call recorded with `extra_body` has the setup it has off the wire**, as
  for `digline-openai` above, and with the same consequence: a setup that sent
  `extra_body` records under another digest than before. The stream readings
  are typed with `digline.recorder.StreamReading` (ADR 0062 §2).

## digline-bedrock 0.8.0 — 2026-11-10

- **Its floors are `digline` 1.1.1 and `digline-anthropic` 0.9.** 1.1.1 is
  the first core on PyPI that reads the recording maps below and that has
  `digline.recorder.StreamReading`, which they import; digline-anthropic 0.9.0
  is the first release with the `WIRE` and the stream reading this package
  imports from it.
- **The package carries its recording maps for ADR 0058's recorder**:
  `digline_bedrock.recording`, under the entry point `digline.recording_maps`,
  for `converse` (#874) and `converse_stream` (#883). The case is the
  messages; the setup is `modelId` and the call's other keys but
  `requestMetadata`; the reply is read by the target's own `completion_of`,
  with no price list, so a reply without usage is recorded as *not recorded*.
  A stream's events are folded into the Converse reply the whole answer would
  have been, and reach the application as they pass.
- **`digline record proxy` reads Bedrock off the wire** (#913): the entry
  point `digline.recording_wire` names `bedrock`, for `/model/<id>/converse`
  and `/model/<id>/converse-stream`. The application's request is checked to
  be signed with the credentials botocore finds on the proxy's machine, then
  signed again with them for Bedrock (ADR 0062 §3). Measured against a fake
  Bedrock only.
- **`invoke_model` and `invoke_model_with_response_stream` are recorded for an
  Anthropic model, and counted by name for any other** (#939). An Anthropic
  model's body is read with the map `digline-anthropic` reads a direct
  Messages call with, so there is one reading of Messages. Titan, Llama,
  Mistral and embedding models are not recorded: each call is counted, *model
  family not recorded* or *embeddings not recorded*, and standard error says
  it once a family. **The package now depends on `digline-anthropic`**,
  `>=0.9,<0.10`, with no extra (ADR 0062 §2, noted 2026-11-05).
- The stream readings are typed with `digline.recorder.StreamReading`, for the
  type checker alone (#919).
- **The dependency is `digline>=1.1.1,<2`**. The cap is new since 0.7.0,
  which declared none (#862).

## digline-anthropic 0.8.0 — 2026-11-03

Published by its own tag, `digline-anthropic-v0.8.0`, after digline 1.0.3 was
on PyPI. **A repair, and a minor because the outcome of a suite changed**: a
suite with a `cost_budget` on a model that reports `"not_available"`, such as
claude-haiku-4-5, errored every budget and exited `2`, and now judges it and
exits by its verdict (*Choosing the version*: an exit code changed).

- **A reply that reports `inference_geo: "not_available"` is priced at the
  standard rate** (reported by the brief project, on digline-anthropic 0.7.0
  with digline 1.0.3). A model that does not take the `inference_geo`
  parameter, such as claude-haiku-4-5, reports that string, and Anthropic's
  data-residency page says standard pricing applies to such models. 0.7.0
  left every such call unpriced: in a suite every `cost_budget` errored, and
  a judge's `spent_usd` stayed at 0.0 with the calls counted in
  `unpriced_calls`. 0.6.1 refused the reply, and 0.6.0, before the
  geography was read, priced it. `GEO_MULTIPLIERS` now has `"not_available"`
  at 1.0, and `unpriced_of` still says why for any other geography with no
  rate. ADR 0004 §8.9's first criterion takes a dated note: its example was
  this string.
- **The dependency is `digline>=0.35.0,<2`.** The floor is unchanged. The cap
  is new since 0.7.0, which declared none, and it reaches a resolver with
  this release: from 1.0.0 a minor of digline does not break a public Python
  signature, so every 1.x installs under it.
- **The package also carries its recording map for ADR 0058's recorder**
  (`c4bef150`): `digline_anthropic.recording` and the entry point
  `digline.recording_maps`, which names `anthropic.Anthropic:messages.create`.
  It is inert until a digline release carries the recorder, which loads it
  only when a call is recorded. It imports `digline.targets.Completion`,
  public since digline 0.8.0, and the plugin's own `completion_of`, so the
  floor is unchanged.

## 1.0.3 — 2026-10-31

digline **1.0.3**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*.** No public name is removed or renamed, no subcommand or option
is removed or changes meaning, no exit code changes, the schema stays 22 and
`OUTPUT_VERSION` stays 5. What changes is lines that `digline run`, `rejudge`,
`compare`, `explain` and the report print, and the command `run` names next.

**The surface, measured against `v1.0.2`** on `main` at `ac36714b`: the
derived JSON contract (`tools/contract_diff.py`) prints nothing, and its
control, `v0.35.0..v1.0.0`, prints 18 lines. In `src/` no `__all__`, class or
field is added or removed: the five files that moved add private functions
and change a private one's signature.

- **The bill is three facts, each with its own qualifier, said only where it
  carries information.** `digline run` and `digline rejudge` printed
  *"target: 2 calls, no counts reported, 0.000000 USD (counted 0 of 2); cost
  not known for every call"*, where the parenthesis was the counts' and stood
  by the cost, and the figure was a sum six decimals could not show. It now
  reads *"target: 2 calls · counts: none · cost: more than zero, not every
  call priced"*. A number whose completeness is known and true is exact. The
  counts and the cost sum over the calls, so they inherit the calls' marker:
  where only that makes them incomplete, the figure is exact *on the calls
  seen*; where their own marker does, it is a lower bound, *at least …*, with
  the reason (*not every call priced*, or *completeness not recorded* where
  that was not recorded). So the calls read *at least 3 calls, not every call
  seen*, the counts *from 2 of 3 calls* where not every call reported, and a
  figure six decimals cannot show reads *under 0.000001 USD* where its
  ceiling is known and *more than zero* where it is not (F-1 of the
  delta-pass over 1.0.2). Where no figure can be printed the line says the
  state: *not known*, or *completeness not recorded*. *counts: none* is no
  measurement, not a zero. The README's run reads
  *"target: 1 call · counts: none · cost: not known"*. `--json` is unchanged.
- **A declared width whose cases disagree says so, on one side or on both.**
  *"has no single value on one side"* was false where the cases of each side
  declare different widths, and both sides have values (F-2). The width's
  row now reads *"contains.floor_standard_errors is declared differently by
  the cases of one side or of both, so whether it moved is not known"*, and
  the report's cell the same without the name, in English and in Italian.
  The threshold, the tolerance and the count of samples keep their sentence,
  which is true of them: they reach the row with exactly one side lacking a
  value. A threshold both sides' cases disagree on still gives no row.
- **`run` no longer tells you to promote a run `promote` refuses.** After a
  first run with a case that could not be judged, `next:` named `digline
  promote … --replacing none`, which exits 64 on that run (#844). It now
  asks the refusals `promote` asks and names `digline explain --suite … --run
  latest` there, which reads the run back and says which checks could not be
  judged.

### Seen working in a browser — not owed

- **The walkthrough was not owed for 1.0.3, and did not run.** Nothing in the
  launch key, the hand-over or the promote form changed since 0.34.0, the last
  release that ran it. Between `v1.0.2` and `7af6da7c`, the tree this release
  is cut from, `src/digline/cli/view.py`, `src/digline/report/pages.py` and
  `src/digline/host/promotion.py` have no commit, measured on 2026-10-31.
  `src/digline/report/text.py` and `src/digline/report/render.py` have one,
  `ea85a222`, which gives a width whose cases disagree a sentence of its own;
  none of the three files above reads it. The same count between `v0.33.0`
  and `v0.34.0` finds three.

## digline-mcp 0.8.1 — 2026-10-31

Published by its own tag, `digline-mcp-v0.8.1`, after digline 1.0.3 was on
PyPI. **A patch**, by the enumeration in `RELEASING.md`, *Choosing the
version*, which holds for each package: a key added to one tool's answer, a
floor that 1.0.2 and 1.0.3 both meet, and a description's text.

- **The `run` tool says why a cost is not known, as `unpriced`.** It used to
  collect the sentences a plugin wrote for a reply it could not price and
  leave them out, so an agent read `every_cost_known: false` and no reason.
  It now passes them, with its minter, to the same `run_json` that builds
  `digline run --json`, and answers with the same keys. In clear the
  sentences cross as given. Under `--names project` each is withheld whole as
  `WITHHELD_WORDS["cost_reason"]`, because it names a model and nothing mints
  it, and the list keeps its length. An empty list means the run looked and
  nobody said why. The tool's description says so. (ADR 0004 §8.0, item 2)
- **The dependency is `digline>=1.0.2,<2`.** The floor: the `run` tool passes
  `mint=` to `run_json` and relies on `WITHHELD_WORDS["cost_reason"]`, both
  new in 1.0.2; against 1.0.1 the call raises `TypeError`.
- **`server.json` says what `--names project` does with what it cannot
  mint.** Its description of `--names` said *"every answer carries tokens
  where it carried names"*. Some content is withheld whole instead: the
  `list_runs` scan, which holds file names; parts of a refusal; and now each
  sentence of `unpriced`. It now reads *"an answer carries a token where the
  projection mints a name, and withholds whole what it cannot mint"*. The
  registry entry is made from this file, and cannot be changed once
  published.

Nothing that worked stops working, as for digline-mcp 0.6.3.

## 1.0.2 — 2026-10-30

digline **1.0.2**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*.** No public name is removed or renamed, no subcommand or option
is removed or changes meaning, no exit code changes, the schema stays 22 and
`OUTPUT_VERSION` stays 5. The enumeration governs and adds no case of its own,
and a value added to a public type alias is none of its cases: `WithheldKind`
gains `"cost_reason"` beside the two values it had, which is an addition, and
additions are what the patch number is for. The rest of this release is lines
that `digline run`, `compare`, `explain` and the report print.

**The new surface, measured against `v1.0.1`** on `main` at `882f1fd5`, with
the three diffs of the delta-pass and one reading more:
- the `__all__` of every module: nothing added and nothing removed;
- the derived JSON contract: no key added, removed or retyped;
- the fields and properties of every public dataclass: nothing added and
  nothing removed;
- every function's signature and every module-level type alias, read with
  `ast`: `run_json` gains `mint`, and `WithheldKind` gains `"cost_reason"`.

`WITHHELD_WORDS` is a dict, which none of the four reads. Its one new entry,
`"cost_reason"`, was found by reading the diff. The three are the surface the
entry below declares by hand, and nothing else moved.

- **A bill line whose cost is not known and whose known costs sum to zero
  prints no figure.** A target that states no cost read *"1 call, no counts
  reported, 0.000000 USD (counted 0 of 1); cost not known for every call"*,
  and the figure read as a run that cost nothing. That line now names the
  calls, says what it counted, and says *cost not known*, with no number:
  *"1 call, no counts reported (counted 0 of 1), cost not known"*. A sum over
  nothing, or a lower bound of zero, says nothing about the bill. Where some
  calls were priced and one was not, as Bedrock's one-hour cache write leaves
  it, the sum above zero is a lower bound that does say something, and the
  line keeps it with *cost not known for every call*, as before. *Corrected
  2026-10-31:* not below half a millionth of a dollar, where six decimals
  print the sum as `0.000000 USD` beside the clause, which reads as a run
  that cost nothing (F-1 of the delta-pass over 1.0.2; 1.0.3 says *more
  than zero, not every call priced*). A target
  that states its cost and no token counts, as the quickstart does, keeps its
  figure, because that cost is known. `--json` is unchanged: `spent_usd` is
  still `0.0` beside `every_cost_known: false`.
- **A rule whose value cannot be compared now says why, in the words that are
  true.** `compare`, `explain` and the report printed *"contains.samples not
  recorded on both sides"* for a rule with no single value on one side. That
  was wrong in two of the three ways the row arises: a threshold or a declared
  width that a side's cases disagree on was recorded, only not once. It now
  reads *"contains.samples has no single value on one side, so whether it
  moved is not known"*, and the report's cell the same without the name, in
  English and in Italian. The row, when it appears and what moves it are
  unchanged.
- **A reason a cost is not known can cross a projected answer: withheld, and
  counted.** `run_json` takes `mint`, the minter of a front end that projects
  its answers. With one, each sentence of `unpriced` is replaced by
  `WITHHELD_WORDS["cost_reason"]`, and the list keeps its length: the reasons
  exist, they cannot be shown, and their number is digline's and names
  nothing. A sentence is a plugin's free text, which names a model and which
  nothing mints, so it is kept back whole. In clear, and on the command line,
  which passes no minter, nothing changes. The key is still a list of
  strings, so the JSON contract did not move, measured against the table.
  This is what lets digline-mcp's `run` tool carry `unpriced` under `--names
  project`; that is digline-mcp's own release, on a floor of this one.

  **Declared by hand, because none of the three diffs of the delta-pass sees
  them:**
  - `WithheldKind`, a public type alias in `digline.core`, gains the value
    `"cost_reason"`. A value added to an alias is not a name, a key or a
    field;
  - `WITHHELD_WORDS` gains the entry `"cost_reason"`: *"a reason a cost is not
    known, withheld: it is a plugin's sentence, and nothing mints it"*;
  - `run_json` gains the keyword `mint`, `None` by default. A parameter is not
    a name, a key or a field either.

  A consumer that enumerates `WithheldKind` or `WITHHELD_WORDS` meets one more
  kind. Nothing is removed or renamed, and no signature gains a required
  parameter.

### Seen working in a browser — not owed

- **The walkthrough was not owed for 1.0.2, and did not run.** Nothing in the
  launch key, the hand-over or the promote form changed since 0.34.0, the last
  release that ran it. Between `v1.0.1` and `b19743de`, the tree this release
  is cut from, `src/digline/cli/view.py`, `src/digline/report/pages.py` and
  `src/digline/host/promotion.py` have no commit, measured on 2026-10-30.
  `src/digline/report/text.py` has one, `6f376949`, which rewords the two
  phrases of a rule whose value cannot be compared.
  `src/digline/report/render.py` reads them, for the report's rules row and
  its sentence, and none of the three files above does. The same count
  between `v0.33.0` and `v0.34.0` finds three.

## 1.0.1 — 2026-10-30

digline **1.0.1**. **A patch, by the enumeration in `RELEASING.md`, *Choosing
the version*.** No
public name is removed or renamed, no subcommand or option is removed or
changes meaning, no exit code changes, the schema stays 22 and
`OUTPUT_VERSION` stays 5. What this release brings is two lines that `digline
run` prints, sentences rewritten so that the command they name runs, and a
field with a default: additions, which the patch number is for.

**The new surface, measured against `v1.0.0`** with the three diffs of the
delta-pass, run on this tree:
- the `__all__` of every module: nothing added and nothing removed;
- the derived JSON contract: no key added, removed or retyped;
- the fields and properties of every public dataclass: one field,
  `digline.host.Measured.baseline_found`, below.

A return type is in none of the three, so one change is named here by reading
the code: `refuse_unreadable_baseline` returns a `bool` where it returned
`None`. It gains no parameter, and both plugins that call it ignore the
return.

- **The release delta-pass over 1.0.0, and the delta-pass over 0.35.0 that
  was still owed, came back clean.** Nothing in either earns an advisory or
  a fix. Their records are in the maintainers' notes.
- **`digline run` says where the run went and what to type next.** Two lines
  on standard error, after the bill: `digline: recorded <path>`, the document
  the run wrote, as read from the folder the command ran in, and `digline:
  next: <command>  # <what it does>`, which pastes whole and runs. With no
  reference the command is `digline promote … --run latest --replacing none`;
  beside a reference it is `digline compare … --run latest`, whether or not
  that reference is one `compare` can read, which is `compare`'s to say.
  After a run let through with `--accepting-baseline-schema` it is `digline
  migrate …`: the person declared the reference's schema with the flag, and
  `compare` refuses such a reference until it is migrated. It repeats
  `--suite` as given, `--root`, `--tenant` and `--env`, and `--target` on
  `promote`. A run that judged nothing says `recorded` and no `next`, and a
  refusal before the run is written says neither. Standard output is still the
  key alone.
- **A command digline prints runs as printed, or declares its placeholder.**
  Three did neither, because a shell read their placeholder as something else:
  `<key>` is a redirection from a file named `key`, and `…` is passed to digline
  as a suite.
  - `compare` with no reference now says `digline promote --suite SUITE --run
    KEY --replacing none`, *"with SUITE the suite and KEY the key of the run you
    looked at"*.
  - Deleting the run under the reference says `digline promote --suite SUITE
    --run KEY --replacing` and that run's own key, *"where SUITE is the suite
    and KEY another run's key"*. The `delete` page of the documentation writes
    the same command, with `THIS` for the run being deleted.
  - The note on a run started and never written names the command that
    finishes it with the suite and the options this launch was given, so it
    runs as printed.

  The other commands digline prints without `--suite` are unchanged here.
- **`refuse_unreadable_baseline` returns whether a baseline file stands**, and
  `Measured` carries it as `baseline_found`, `None` where nobody looked. A
  caller that ignores the return is unaffected.
- **What an absent `unpriced` means on the MCP `run` tool is now said as it
  is.** The record of the key in `src/digline/wire/contract.py`, the comment
  in `run_json` and the table in `docs/mcp.md` said that absent meant the
  producer had not looked. The tool's run collects the sentences as the
  command line's does and leaves them out, because they name a model in clear
  and under `--names project` nothing mints them. So absent there says only
  that the producer does not carry the key. The key itself did not move:
  present on `run --json` and `rejudge --json`, absent from the tool, as in
  1.0.0. ADR 0054 takes a dated note saying why.

### Seen working in a browser — not owed

- **The walkthrough was not owed for 1.0.1, and did not run.** Nothing in the
  launch key, the hand-over or the promote form changed since 0.34.0, the last
  release that ran it. 1.0.0's entry measured `src/digline/cli/view.py`,
  `src/digline/report/pages.py` and `src/digline/host/promotion.py` with no
  commit between `v0.34.0` and `d783cac5`. Between `d783cac5` and `277ae6b0`,
  the tree this release is cut from, those three files and
  `src/digline/report/text.py` have no commit either, measured on 2026-10-30.
  The same count between `v0.33.0` and `v0.34.0` finds three.

## 1.0.0 — 2026-10-29

digline **1.0.0**.

- **1.0.0 makes a promise about the Python surface, and only about it.** From
  1.0.0 a minor does not break a public Python signature: a public name is
  not removed or renamed, and a function does not lose a parameter, rename
  one or gain a required one, before the next major. The promise does not
  cover the two contracts that have versions of their own: the `--json`
  output and every MCP response say their shape in `OUTPUT_VERSION`, and the
  stored document says its shape in `SCHEMA_VERSION`, with `digline migrate`
  as the way through. Both keep moving in a minor. The rule is written in
  `RELEASING.md`, *Choosing the version*.
- **What 1.0.0 does not contain, and why it can wait.** Because the stored
  document has a version of its own and moves in a minor, the work on it goes
  to 1.1 and not into this release: `withheld` renamed `redacted` where it
  means *kept back* in the stored document (ADR 0055), the calibration band
  as a relation between two answers (ADR 0056's first case), the two
  migration steps that carry them, and a store written by an older release
  walked again to the schema that release writes. This release writes schema
  22, as 0.35.0 did, and no baseline is migrated or promoted again for it.
- **The examples pin `digline>=0.35.0,<2`.** The cap is the next major, which
  the promise above makes safe. The floor is the oldest release that reads the
  baselines the examples commit, schema 22: until now four examples admitted
  0.9.0 and seven 0.20.0, which `pip` could leave installed beside a baseline
  they refuse.
- **`OUTPUT_VERSION` is 5: five keys are renamed, with no alias.** A consumer
  that parses the old names breaks, so each one says the new name:
  - `log --json`: each roll's `sent` is `asked`, the one model the roll was
    asked for. A sighting's and a span's `sent` stay.
  - a run document's `disclosure`: `artifacts` is `artifact_body`.
  - `explain --json`: the top-level `scope` is `reading`, `comparison` or
    `run`. Each fact's `scope` stays.
  - the MCP tool `list_runs`: `runs` is `rows`.
  - `diff --json`: `runs` is `sides`, holding `left` and `right`.

  No document carries an old name beside its new one. `unpriced` (below) ships
  first under 5.
- **`Disclosure(artifacts=...)` is now `Disclosure(artifact_body=...)`, with no
  alias.** A public name breaks: a suite that discloses its artifacts says
  `Disclosure(artifact_body=True)`, and code that reads the flag reads
  `.artifact_body`. The flag and its key in the document moved together.
- **`Sighting.answered` and `IdentitySpan.answered` are now `reported`, with no
  alias.** A public name breaks, for code that reads the reading through
  `digline.report`. `log --json` already said `reported` since `OUTPUT_VERSION`
  4; the field now says what the key says.
- **`explain_json(scope=...)` is now `explain_json(reading=...)`, with no
  alias**, and its first parameter, the facts, is `facts` where it was
  `reading`. A public name breaks for code that builds an `explain` document
  through `digline.wire`; a call that passes the facts by position changes
  only the keyword. The parameters now say what the document's keys say.
- **`digline.host.Explained`'s `reading` is now `facts`, and its `scope` is now
  `reading`, with no alias.** A public name breaks, and one name changes what
  it holds: code that read the facts from `.reading` reads them from `.facts`,
  and `.reading` is now `"comparison"` or `"run"`. The fields say what
  `explain --json`'s keys say.
- **`digline.core.Quoted` is now `Written`, with no alias.** A public name
  breaks: code that imports or builds it says `Written`, `Written.of(...)` and
  `Written.said(...)`.
- **A refusal carries the names it quotes as names, not only as text** (ADR
  0054 §8). `Written`, the sentence a refusal is built from, can now hold
  `NameRef`s, a name and the kind a projection mints it under, among its
  words, and needs no exception to quote: `Written.said(...)` is a sentence of
  digline's alone. `str()` of a refusal reads as it did. A front end that
  projects hands `refusal_text` a `mint=` and gets each name as its token.
  The validations of a stored run that quote a case, a check, a group, an
  artifact path or a foreign verdict's metadata key now raise this way, and so
  do the refusals of loading a suite that quote a case, a check, a group, a
  calibration's check or an aggregate (`run/suite.py`), and the declarative
  loader's that quote the provider or the judge a suite names. A suite's own
  name stays in clear. `split_coordinate` takes an optional `kind=`. New
  in `digline.core`: `NameRef` and `Said`. **The next version is a major**:
  a public name is renamed with no alias (above), public names are added, and
  `Written`'s fields widen.
- **A band or a verdict refused in a stored run now names the file** (ADR 0054
  §8). `CalibrationBand`'s refusal of its band and `UnidentifiedVerdictError`
  passed through the reader unchanged, so the command line said what was wrong
  without the path of the run or the baseline, and an agent got no `role`.
  Both are now refused as the document's, `DocumentRefusedError`, with
  "the run at … could not be read" before them, as every other fault of a
  stored document is. A caller that caught `UnidentifiedVerdictError` from a
  read finds it as the `__cause__`.
- **A refusal keeps back what a projected document keeps back, and says what
  it kept** (ADR 0054 §8). A value the projection lets through neither as a
  token nor in clear is quoted in a `Written` as a `Withheld` of its kind: in
  clear it reads as it did, and a front end that projects reads the word
  `WITHHELD_WORDS` gives that kind instead, never the value. Two kinds: a
  run's own metadata, which a projection drops as payload, and an identity
  that is not a digest, which makes the projection refuse the document. That
  refusal now names the check, as a token once projected, and keeps the
  identity back: "the verdict 'levenshtein' … has the identity 'x', which is
  not a digest", where it said "the verdict 'x' … has an identity that is not
  a digest". New in `digline.core`: `Withheld`, `WithheldKind` and
  `WITHHELD_WORDS`.
- **`digline rejudge` says what it spent** (ADR 0004 §8.0, item 2, and its
  note). A re-judge calls the judge, so it spends, and it said nothing of it:
  no bill line on standard error, no sentence for a cost that is not known,
  and a `--json` document with no `usage`, so not even the markers. It now
  prints the judge's line and each sentence after it, as `digline run` does
  (§8.3), and its `--json` carries `usage` as `run --json` does (ADR 0025 §9).
  `rejudge` in `digline.run` takes an optional `on_unpriced`, which `execute`
  already takes.
- **`run --json` and `rejudge --json` carry why a cost is not known** (ADR
  0004 §8.0, item 2, decided). `unpriced` is the list of sentences the command
  prints on standard error after the bill, once each, and it is present on
  every document, empty where there was none, so an empty list says the
  command looked. It is in the envelope, not the stored run document. An
  added key, so `OUTPUT_VERSION` does not move. The MCP `run` tool does not
  carry it yet: its half waits with the server's half of ADR 0054 §8.
- **A bill line where every call raised no longer says `0 calls` and
  `0.000000 USD`.** It read `target: 0 calls, no counts reported, 0.000000
  USD; not every call seen`. `calls` counts the calls that answered, so its
  zero was not how many were made, which digline records nowhere. And a call
  that raised may have been billed, so the zero was not a sum it knew. It now
  reads `target: no call answered, calls made and cost not recorded; not every
  call seen`, on standard error only: `--json` and the run document are
  unchanged.
- **`digline log` no longer says a run that recorded no configuration was
  asking another system** (ADR 0056 §2). Its spread excluded such a run as
  `asking another system`, or `grading with another instrument` for the
  judge, which reported a change nobody measured: `compare` and `diff` read
  the same run as `unknown`. Every run digline 0.1.x wrote is one, through
  `digline migrate`. The run still stays out of the range, because whether
  it measured the same system cannot be told, and the reading now says why:
  `where only one of the two runs recorded its configuration`. On the wire it
  is the word `config_unrecorded` in a spread's `excluded`, new under
  `OUTPUT_VERSION` 5. Runs that all recorded none are counted, as before.

### Seen working in a browser — not owed

- **The walkthrough was not owed for 1.0.0, and did not run.** Nothing in the
  launch key, the hand-over or the promote form changed since 0.34.0, the last
  release that ran it: `src/digline/cli/view.py`, `src/digline/report/pages.py`
  and `src/digline/host/promotion.py` have no commit between `v0.34.0` and
  `d783cac5`, and no `view.` key of `report/text.py` changed, measured on
  2026-10-29. The refusals ADR 0054 §8 reshaped are in `core/refused.py`,
  `core/run.py` and the suite loaders, none of them the three above.

## 0.35.0 — 2026-10-27

digline **0.35.0**.

- **The image ships pip 26.2.2, not the base's 25.0.1.** `python:3.12-slim`
  bundles the `pip` its Python came with, and a newer base digest does not
  move it, so the weekly scan of `ghcr.io/digline/digline` reported it
  against six advisories. The image upgrades it before installing digline, to
  a version the `Dockerfile` pins. A derived image that runs `pip install`
  now does so with that version. Nothing in digline's behaviour moves.

- **The release workflow verifies what it says it verifies** (#717). Two
  install checks in `publish.yml` installed something other than what they
  claimed to prove, and one After-the-tag step had no check at all. Nothing in
  digline's behaviour moves; this is the release process.
  - **The PyPI job's install check leaves out what the TestPyPI job classified
    as excluded by its own cap, and names it.** It installed the whole
    manifest, and on a minor that raises the plugins' caps it could not pass:
    on v0.34.0 it went red ten times out of ten over digline-mcp 0.6.2 and
    pytest-digline 0.3.1, which `plugins_against_core.py` had already called
    excluded two jobs before. The classification now travels as the TestPyPI
    job's output, and `dist_manifest.py --classification` names each package
    it leaves out and why. A version the tag itself publishes is never left out.
  - **The classification is made on every tag, and one never made stops the
    check** (#731). It came from the step that runs on `v*` tags only, so on a
    plugin tag the PyPI job was handed an empty output and installed the whole
    manifest. On `pytest-digline-v0.4.0` (run 40308536493) that went red with
    `ResolutionImpossible` over digline-mcp 0.6.2, which the TestPyPI job had
    left out two jobs before; on `digline-mcp-v0.6.3` it passed only because
    nothing needed leaving out. A step of its own now makes it on
    every tag, and it begins with the word `classified`: an output no step
    wrote is the empty string, and the install check stops on it rather than
    reading it as nothing to exclude.
  - **A conflict between the pins no longer advises a re-run.** It stops at the
    first `ResolutionImpossible` and says a re-run gives the same red. The
    advice stays where it can work: a version the index does not serve yet.
  - **The TestPyPI install is pinned.** It installed the roster unversioned, so
    on v0.34.0 pip went down to digline-mcp 0.5.0 in silence, and the step
    proved the core beside a plugin two minors old. It now installs the same
    pins, less the same exclusion, said the same way.
  - **`release-followup` asks a sixth question, step 5's:** whether every
    committed example report outside the step's perimeter was rendered after
    the tag. 0.33.0's step 5 was skipped and nothing noticed; 0.34.0 found the
    nine reports still rendered against 0.32.1. A curated `-dirty` report and
    `prompt-first` are left out, and every answer says so.
  - **Every example's `.digline/.gitignore` ignores `*/name-table/`.** Each
    kept `*/runs/` only, so every run of an example said that `git add` would
    commit the name table, and the example taught the gesture that does it.
    #523, closed, is the general case; these were eleven instances of it.

  The last two were found on the way, and neither went through an issue first:
  each repair was shorter than the issue would have been.

- **A check the comparison could not pair is a cause of `2`** (#642). `compare`
  pairs a verdict with its reference on the assertion's identity, and a
  `Repeated` check's identity holds its `inner`'s threshold and tolerance. So a
  bar moved inside a `Repeated` turned the check into a `new` and a `missing`,
  and neither was counted: with the reference at 0.75 passing and the run at
  0.65 passing under a bar lowered from 0.7 to 0.6, `compare` said *Nothing got
  worse* and exited `0`. Where the reference and the run hold a `missing` and a
  `new` on the same case, in the same scope and under the same name, the
  comparison now exits `2`, and the sentence says so straight after the count it
  qualifies: each pair, what each side scored and whether it passed, the
  threshold or tolerance where they differ, and that the two documents cannot
  say whether the check was changed or replaced. A regression beside it still
  exits `1`. **An exit code changed, so the next version is a minor.** The same
  cause holds when a check's definition is edited, a rubric's text or a needle,
  or replaced by another of the same name, where it used to exit `0` with a
  `new` and a `missing`.
  - The headline gains `unpaired`, the number of such pairs, on `compare --json`
    and over MCP, and `unpaired` joins `unjudged_causes`. An added key:
    `OUTPUT_VERSION` does not move. The register's `outcome` records it, and a
    line without it reads as *not declared*, never `0`. `REGISTER_VERSION` does
    not move.
  - **`promote` does not refuse on it.** The pair a promotion reads is the run
    it promotes against the reference it replaces, which after a redefined
    check is exactly the re-baseline a person makes on purpose.
  - **The identity of `Repeated` does not change.** Taking the bar out of it
    would make every stored baseline holding a `Repeated` check stop pairing
    until re-promoted, the move this project has declined each time it came up.
- **The headline of a run that judged nothing no longer says that nothing got
  worse, or that every case could be judged** (#576). A run whose every case
  was suspended said, one sentence after another, *"None of the cases this
  suite measures was judged…"*, *"Nothing got worse compared with the
  reference."* and *"Every case could be judged."*, and in Italian *"Tutti i
  casi sono stati giudicati."*, which is false.

  **The rule: each sentence is left out when what it is about was not
  measured, with one exception.**
  - *"Every case could be judged."* is about cases, and is left out where no
    case was judged.
  - *"Nothing got worse."* is about the checks that were compared, and is
    left out where no case was judged and no check was compared. A run-level
    check compared over a run of suspensions keeps it: it is true of that
    check.
  - **The exception is #642's.** A run that judged a case but compared no
    check, because each was redefined, keeps *"Nothing got worse."*, and the
    clause after it names the pairs that were not compared. There the sentence
    is qualified instead of left out.

  What stays is the fact and its reason: the suspensions (*"3 cases are
  suspended."*), or, where every case errored, the count of cases that could
  not be judged. A check that got worse is always counted. It is the sentence
  `compare`, `report` and pytest-digline's summary print.

  **`explain` said the same thing by a road of its own**, in its tally: *"No
  check ran. Every case could be judged."*, and in Italian *"Ogni caso è stato
  valutato."*. That line is now left out of a reading of a run that judged no
  case, read alone or against a reference, and the line after it names the
  suspensions. No exit code moves.
- **The bill on stderr says when a judge's line is not recorded** (#569). A
  judge written as a function makes its calls where digline cannot count them,
  and its line, with no call on it, printed nothing at all. It now reads
  *"judge: not recorded"*, with no figure, because `0.000000 USD` would say
  the judging cost nothing. A line with calls on it whose markers are not
  recorded, such as a readable judge beside one written as a function, ends
  *"not recorded in full"*. A judge that keeps its bill prints it as before.
  The run file and `--json` do not change.
- **A custom aggregate no longer passes over no score** (#735).
  `RunAssertionBase._graded` now refuses an empty denominator as `_ratio`
  does, in the same words: `error`, *"nothing to measure: … has an empty
  denominator (0 counted, 2 suspended, 0 could not be judged)"*. It refuses
  where no case was counted and the matrix names where the outcomes went. A
  `Matrix()` built from no outcome names none, and is graded as before.

  **How it was measured.** The aggregate was written from `docs/api.md`, *A
  custom aggregate* and *Per class: `by_group`*. It averages raw scores, sets
  `requires_label` to `False`, exits through `_graded`, and takes `1.0` as the
  mean of no score. Two classes: `kept`, which answers right, and `parked`,
  which answers wrong. The path was `digline run`, `digline promote …
  --replacing none`, `suspended=` on the cases of `parked`, then `digline run`
  and `digline compare`.
  - **Before**, `mean_score[group=parked]` went from `fail` `0.0` to `pass`
    `1.0`, *"mean over 0 scores"*. The report listed it under *What got
    better*: *"Went from failing to passing (0.000000 → 1.000000). 0 of 2 cases
    counted; 2 suspended."* `run` and `compare` exited `0`, and `promote`
    accepted the run as the reference.
  - **Now** it is `error`, the report lists it under *What could not be
    judged*, and it is no longer under *What got better*. **The exit code does
    not change**: `run` and `compare` still exit `0`, because an aggregate in
    `error` changes no exit code (`docs/api.md`, *Per class*).

  `docs/api.md` now says what both exits do with an empty denominator. It said
  it of `_ratio` alone.
- **A check whose score rose because its denominator moved is no longer an
  improvement; one whose score fell still counts** (ADR 0012 §3, amended
  2026-10-26). An aggregate over raw scores, which needs no label, counts its
  cases as unlabelled, so the matrix's `considered` read `0` on both sides and
  its denominator never moved. Set aside the class that fails, and its mean
  rose from `0.5` to `1.0` under *What got better*.
  - **A rise** over a different number of cases now goes under *What was not
    compared: measured over a different number of cases*, with *"…but it was
    measured over 2 cases against 4 in the reference: the two are not the same
    measurement"*, and the headline counts it as not a comparison.
  - **A fall** stays counted, and the run exits `1` as it did.
  - **The reason, in one sentence:** a moved denominator may withdraw a claim
    of improvement, never one of getting worse.

  An aggregate that counts a matrix reads as before, in both directions. No
  exit code moves.

  The row in the report and the line in `explain` stated the incomparability in
  the matrix's `considered`, which is `0` for such an aggregate: *"Measured over
  0 cases here and 0 in the reference"*. They now state the cases it counted,
  with or without a label, read by `digline.core.counted_cases`, new beside
  `considered_cases`. For an aggregate that counts a matrix the two are the same
  number.

- **A provider's usage that could not be read is *not recorded*, never zero**
  (#629). A plugin reads its counts off its SDK's reply, and where a field it
  needs is absent, a rename or a release older than the field, it used to read
  `0`: a call priced at nothing, the undercount that reads as good news.
  `Completion.usage` may now be `None`, and that is how a plugin says it.
  `ProviderTarget` then answers `Response(cost_usd=None, usage=None)`, with no
  counts in `metadata`, so the target's line counts the call, not its tokens,
  and says `every_cost_known: false`. `JudgeBase` counts such a call in a new
  `uncounted_calls`, beside `raised_calls`: in `calls`, not in `spent_usd` or
  `tokens`. **The judge's line reads that count instead of assuming**: it
  wrote `every_cost_known: true` for every billable judge, on the claim that a
  call the judge could not price had raised. A judge that keeps no such count
  is now *not recorded* there, as it already is for `every_call_seen`. A count
  present at zero is a measurement and stays zero. No key of the documents
  changes and `OUTPUT_VERSION` does not move: a call's own usage rides the
  recorded answer, which `digline.wire` does not carry, and the marker already
  took `false`. Widening a field of a record touches no name, option, exit
  code or schema, so by *Choosing the version* it is a patch: the next version
  is a minor for #642's exit code, not for this. *Corrected 2026-10-26:* this
  said the widening made the next version a minor, and that #738 did too.
  - **The plugins' half is owed after this core is on PyPI.** Each provider
    plugin has to read each count through a helper that answers `None` where
    the field is absent, and hand over `Completion(usage=None)`. Its floor
    rises to this core. Three rows in RELEASING.md's *Owed at the cut* hold
    it, one per plugin.
  - **Bedrock keeps its defaults where the service declares the absence.**
    botocore's service model for `bedrock-runtime` `Converse` makes
    `inputTokens`, `outputTokens` and `totalTokens` required in `TokenUsage`,
    and `cacheReadInputTokens`, `cacheWriteInputTokens` and `cacheDetails`
    optional (read at botocore 1.43.118). An optional member the service
    leaves out is a value it declared, nothing to count, so it stays `0`. Only
    a required one that is absent is *not recorded*.
  - **What the measurement covers, read on 2026-10-26:** anthropic's major 2
    (2.3.0), openai's major 3 (3.37.0) and botocore's major 1 (1.43.118). Every
    path the three plugins read exists there, read by introspecting the SDKs'
    types and, for anthropic's 2.0.0, its migration guide to API version
    2026-10-21, which names no change to a response's usage, stop reason or
    content blocks. **No response was observed**: nothing called a provider,
    so what a field means rests on the types and the guide, not on a reply.
- **A refused document names its file and whether it is the run or the
  baseline** (#672). `compare`, `explain`, `register` and `report` printed
  *"DocumentRefusedError: schema_version 21 is not supported (expected 20)"*,
  naming neither. The refusal now begins *"the baseline at <path> could not be
  read:"* or *"the run at <path> …"*, and a schema refusal ends with the advice
  in its direction: `digline migrate` for an older document, a newer digline
  for a newer one. `DocumentRefusedError` gains `role`, `"run"` or
  `"baseline"`, beside `declared_schema`, so a program tells the two apart by a
  field. A quoted message stays quoted.
- **`--out` that cannot be written says it is `--out`** (#672): the option,
  the path and the errno's text, exit `64`, where it printed
  *"FileNotFoundError: …"*.
- **A calibration case no longer keeps *Nothing got worse* over a run that
  judged nothing** (#672). With every case that counts suspended and a
  calibration case judged, the headline still said it, because the calibration
  check counted as compared. It places the judge and counts for nothing, as
  `Comparison.counts` already said.
- **`compare --run latest` over a store it cannot read advises in the direction
  the schema differs** (#670). It said *"Run `digline migrate`"* also of
  documents newer than the reader, which `migrate` refuses. It now says what
  `list` says, from `Listing.advice()`.
- **`ToolsCalled` names the key a function target fills** (#626). A target
  that reported no `tools` was told *"only a provider target on a provider
  that reports them can be judged on its trajectory"*, which a function
  target that fills the key, as `examples/langgraph` does, disproves. It now
  names `tools` in the response's metadata and how a function supplies it.
- **The README names `64` and `70`, and points `2` at its causes** (#672). It
  said `2` was *could not be judged*, which is one cause of several, and named
  no code a setup mistake meets.
- **Every name `docs/api.md` lists is held to the code** (#702).
  `tests/test_api_doc_names.py` reads the section *What is imported from
  where* and requires each name in a public package's `__all__`, or a method of
  a class it lists, as the four `FileResultStore` methods are. It found nothing
  missing.

- **A projection tokenises `Run.modules_unchecked`** (#712). The names of the
  application modules a check could not reach crossed a projected document in
  clear, though an application's module name can carry a customer's. `redact()`
  keeps them because they come from the perimeter the artifact and pinned
  paths cross from (ADR 0052), and in a projection those paths are tokens. They
  are now tokens of a kind of their own, `module_name`, resolved where the name
  table is like every other kind. The projection gate holds the path as a
  token, so its exclusions are two: numbers, and a verdict's metadata keys
  (#711). A document already projected with the names in clear is still read:
  refusing it would change what a valid document is. ADR 0036 §3 said the core
  knows no list of kinds. It keeps one, and its dated note says so: a new kind
  is written in the core, and digline-ward, which stores a kind as text, does
  not change. No `OUTPUT_VERSION` or `SCHEMA_VERSION` moves: the field is
  still a list of strings. It touches no name, option, exit code or schema, so
  by *Choosing the version* it is a patch, and the next version is a minor for
  #642's exit code.

- **The release follow-up asks which plugin releases a core release owes, and
  asks every release whose follow-up is still open** (#731, #634).
  `release-followup` has a seventh question. Every plugin under `packages/` is
  read from PyPI with the `served` and `admits` the publish job reads by
  (`plugins_against_core.py owed`), and a served version whose cap on digline
  stops below the newest release is red by name until the release it owes is
  out. 0.34.0's two were held only by rows in *Owed at the cut*. Its control is
  a core no release carries, which no served range may admit, and a reading
  that skipped a plugin of the workspace is a check that cannot fail. It asks
  about a plugin's cap, not about an example's pins. And a run now asks about
  the version it was started for and about every release named by an open
  follow-up issue, one matrix leg each. A superseded release keeps the two
  questions that do not move, and its issue closes when they are answered:
  until now it could be closed only by hand. Nothing in digline's behaviour
  moves: this is the release process, and a patch.
  - `CONTRIBUTING.md` says that a `proposed` ADR is not an invitation to
    implement it, and that from outside the project the way in is an issue
    before code (#632).
  - `docs/api.md` says what the identity's taking a judge by its type costs:
    replacing a judge written as a function with one that is a class turns
    every verdict of its checks into `missing` and `new` against a baseline
    taken with the function.
  - *Choosing the version* says the enumeration governs and the opening
    sentence summarises it; a change to what a report says, touching no name,
    option, exit code or schema, is a patch, with #738 and #740 its instances.
- **The pre-run bill counts each calibration case's judge calls by the check
  it calibrates** (#565). It multiplied once for every calibration case, so a
  check repeated three times was announced at *"judged 3 times"* where it makes
  9 judge calls, and two cases calibrating different checks got a number true
  of neither. It is now the sum, over the cases, of each case's samples times
  the multiplier of its check, and where a judged check digline did not write
  may call its judge more than once per evaluation the bill says *"judged at
  least N times"*. One case on a check that is not repeated reads as before.
- **`ToolCalledWith` names the key a function target fills.** Its refusal said
  only that a target which reports its trajectory can be judged on it, which
  is true and short of the key. It now names `tool_calls`, each call's shape
  and how a function supplies it, as `ToolsCalled`'s does since #626.
- **`docs/api.md` names every cause of exit code `2`**, `unpaired` (#642)
  included, which shipped beside the other five and was missing from the row.
  Each is named by the key `unjudged_causes` carries, and a test holds the row
  to `CauseOfTwo`.

- **nltk moves to 3.10.4 in both locks, two pages say which command printed
  their output, and the operator example's cycles are made again** (#691,
  #649, #696).
  - `uv.lock` and `examples/llamaindex/uv.lock` hold nltk 3.10.4, moved with
    `--upgrade-package` and by hand: GHSA-8mgp-746c-j5xp names no patched
    version, so Dependabot does not raise it, and its range reads `<= 3.10.3`.
    Nothing else moves in either lock. The fix's three commits and three pull
    requests are in nltk's `v3.10.4` and not in `v3.10.3`; their code was not
    read. `SECURITY.md` and `RELEASING.md` no longer say there is nothing to
    move to, and the two accepted rows stay until the weekly audit lists them
    as no longer found. `tests/test_accepted_advisories.py` holds each lock to
    the version `SECURITY.md` says it moved to: a lock taken back below it is
    red, and one above it passes.
  - `docs/declarative.md`'s refusal of `treshold` and `docs/migrate.md`'s note
    on a file left out for its name open with the command that prints them,
    and show what it prints today: the refusal goes to standard error after
    `digline: `, and the note counts the files it left out.
    `docs/log.md`'s *Run-to-run spread* excerpt opens with `digline log` and
    says, before it, that no scenario in the repository produces its numbers,
    as `docs/explain.md` does. `tests/test_console_blocks.py` holds every
    `console` block under `docs/` to a `$ ` line, with no exception.
  - `examples/operator`'s two cycles were made again with this tree's digline,
    with no key: the default path's target and judge are stand-ins, and the
    judgment layer did not run. Every row of the three alerts now carries how
    far the baseline's samples spread, and `held-decision.json` came out byte
    for byte the same.

  Nothing in digline's behaviour moves, so this is a patch.

- **Docs: ADR 0004 §8, *A cost that cannot be computed*, proposed** (#569).
  It records a decision about a call that answered, whose counts were read
  and whose cost cannot be computed: a geography or a cache write with no
  rate, or tokens of a kind the price list has no rate for. Today such a call
  is refused, and its check or its case errors. §8 makes it a call whose
  cost is not known, beside the case where the counts were not recorded. It
  also records, measured, a judge line that reads complete when a price
  raises after an answer. Nothing in it is implemented, and this entry names
  no release for it.

- **The delta-pass diffs the whole JSON contract with one command** (#709).
  `tools/contract_diff.py THEN [NOW]` reads, in each reference's tree, the
  contract `_lines(_SHAPES)` derives, and prints each key added, removed or
  retyped. It reads none of the three tables the contract is assembled from,
  so a fold of `_ADDED` into `_BASE` between the two references changes
  nothing it prints. Over v0.33.0 and v0.34.0 it prints the eight keys that
  release added and nothing else. `RELEASING.md` names it in place of the
  commands it gave. Nothing in digline's behaviour moves, so this is a patch.
- **The attributes a plugin reaches for in digline are read by type** (#702).
  `tools/plugin_calls.py` lists, per plugin, each attribute it reads on an
  object whose class takes that attribute from digline, read through pyright,
  beside the names it imports. A reading by name gave 104 pairs and took every
  `list.append` for `Journal.append`; by type there are 75 pairs, 56 names,
  and no `append`. A receiver pyright types `Any` is **unresolved**: not
  measured, never not present, and counted in what the tool prints. Six are,
  each a reply of the Anthropic SDK. The names are listed, not yet dated.
  Nothing in digline's behaviour moves, so this is a patch.
- **Each method and attribute a plugin calls is dated** (#702). The 56 names
  are 69 entries once each is keyed by the class that defines it:
  `tools/plugin_calls.py` now prints that class, the one in the receiver's
  MRO, and `name` on two classes is two entries. `CALLED`, a table of its own
  in `tests/test_plugin_floors.py` beside `INTRODUCED`, dates every one from
  git's release tags, through `tools/plugin_call_dates.py`; none is left
  undated. Two tests hold it: every entry the scan finds is dated or declared
  undated, and every dated entry is still an attribute of its class. A method
  a shipped plugin calls is a public name at the second level, and its date is
  what lets the delta-pass tell a name a release added from one a plugin
  already relied on. The six unresolved receivers are replies of the Anthropic
  SDK, not names of digline's, and are not dated. Nothing in digline's
  behaviour moves, so this is a patch.
- **Docs: ADR 0054, *The names a server lets out*, proposed** (#548). It
  records a decision about digline-mcp: a declaration, required at start and
  with no default, of whether the names in a store may leave in clear. It has
  two values: `clear`, or `project`, under which the server's responses and
  its refusals carry tokens where they carry names today. Nothing in it is
  implemented, and this entry names no release for it.
- **A refusal of a corrupted document names the place, not what the file
  holds.** Five refusals repeated a value read from the file: a verdict's
  `status` and its `floor_standard_errors`, a recorded response's `kind`, the
  line of the bill under `usage`, and a journal record's `kind`. They now name
  the field, and in a journal's leg the line, which is #350's rule: a refusal
  names the field and never echoes what the file holds.
  - **The change is wider than the journal.** Four of the five are in the
    readers every run document goes through, so a run, a baseline and a
    journal's leg read with a bad `status`, `floor_standard_errors`, response
    `kind` or line of the bill are refused in new words. A `status` that is not
    one of `error`, `fail` and `pass` is refused by name, where `Verdict`'s own
    check used to repeat it, and a line of the bill that is not an object says
    which JSON type it is. Only the record's `kind` is the journal's alone.
  - **A byte that is not UTF-8 still gets the codec's message.** In a journal
    it reaches only the person who ran the command (ADR 0043).
  - ADR 0054's open question about the journal's refusal now says what would
    make it one: a resume on digline-mcp.
- **A call whose counts were read and whose cost cannot be computed is judged,
  not errored** (#569, ADR 0004 §8). A price list with no rate for tokens a
  reply reports, a cached read or a cache write, raised in `Pricing.cost`, and
  the case or the judged check errored over a call that had answered. Now:
  - **`Completion.unpriced`** is the word a plugin hands over for such a reply:
    a sentence saying why, beside the counts it read. It is refused beside
    `usage=None`, which already says the cost is not known, and refused empty.
  - **`Pricing.why_unpriced(model, usage)`** answers for the list's own rates,
    and the reading asks it before `cost`. `cost` still raises on those counts,
    and still refuses an unknown model, which is not *cost not known*. Every
    list built from `Pricing` inherits it, so a list of yours with no
    cached-read rate moves without doing anything. **A subclass that overrides
    `cost` overrides `why_unpriced` too**, or it is read as unpriced before its
    own `cost` is asked; a test holds that on this repository's subclasses.
  - **The call is counted with its tokens, and its cost is not known.** On the
    target's line through `Response(usage=…, cost_usd=None)`, and on the
    judge's through `JudgeBase.unpriced_calls`. The driver reads that count
    beside `uncounted_calls`, and `every_cost_known` is `true` only where it
    reads two zeros: a judge written by hand that keeps one count and not the
    other reads *not recorded*.
  - **`digline run` prints why, once per sentence, after the bill**, on
    standard error, as *cost not computable: …*. `execute()` hands the
    sentences to `on_unpriced`, and the host carries them on `Measured`. No
    document holds them, and no key of `--json` moves.
  - **A `CostBudget` over such a cost is still `error`**, and says *not
    computable* with the sentence, where it said *missing*.
  - **A judge line that read complete over a price that raised is true now.**
    Measured at `80b70b7e`: a judge whose price raised after an answer, a model
    its list does not know or a list digline did not write, left the call in
    `calls` and out of its tokens, its money and every marker. Its tokens are
    now on the line, its cost is not known, and the check errors with *the
    judge answered, and pricing its reply raised …*, raised as
    `JudgePriceRaised`, where it said *the judge raised*.
  - **`UNRELEASED` beside `UNDATED`** in `tests/test_plugin_floors.py`, for a
    name a plugin calls that is on `main` and in no tag: `Completion.unpriced`
    and `Pricing.why_unpriced`. A test in `ci.yml`'s `readers` job holds that
    no tag carries an entry, and RELEASING.md moves them into `CALLED` in the
    release commit.

  **The next version is a minor for this**: an exit code changed. A run whose
  price list has no rate for tokens a reply reports exited `2` where every case
  errored, and is judged now. No `SCHEMA_VERSION`, `OUTPUT_VERSION` or
  `JOURNAL_VERSION` moves. ADR 0004 §8 is accepted with this. Its one point
  still open stays open: where the sentences go under `--json` and in
  digline-mcp, which print no bill line.
- **Every floor owed at the cut has a keeper.** A row in RELEASING.md's table
  owed at the cut now has to name a plugin whose `pyproject.toml` carries the
  marker, or `tests/test_plugin_floors.py` fails. Without the marker the
  floor test returned early, and the rows of digline-anthropic,
  digline-bedrock and digline-openai, from #739 and #569, were held by
  nothing but RELEASING.md. The three now carry it. The table owed to the
  next version is declared out of that rule, because its rows name a number
  and not a floor, and its header is pinned. The row parser no longer splits
  a cell on an escaped pipe, which had read those three rows as five cells.
  Nothing in digline's behaviour moves, so this is a patch.
- **What a front end needs to project its answers** (#548, ADR 0054).
  digline-mcp is the first process to project what it serves with a name table
  it is handed, and these are the parts it needs, each an addition:
  - `digline.host.load_name_table`, which loads a table named
    `module:attribute` through the loader's own `_split`, and `NameTable`, the
    two callables it must hold, `mint` and `lookup` (ADR 0036 §2);
  - `digline.host.one_table`, the check `suite_runs` makes across a list,
    holding a minter to one token per name for one answer;
  - `digline.core.project_check_name` and `project_declared`, which name a
    suite's checks and declared cases as a projection names them, so that a
    sentence composed from a suite says the tokens its runs carry;
  - `mint=` on `explained`, `history` and `suite_notes`, `None` by default so
    a published caller keeps working, and `runs_json` taking a projected
    listing's counts in place of the listing, which holds file names (#362).
  A patch: nothing that existed moves.
- **`output_version` is 4: one concept, one name** (#678). A verdict's
  `score.name` was `assertion` in the run file, `compare --json`'s `deltas`,
  `diff --json`'s `checks` and `explain --json`'s `facts`, and went by three
  other names. Each is `assertion` now: `name` on a verdict in the MCP tools
  `get_run`, `get_baseline` and `list_runs`, `name` in `log --json`'s
  `spread`, `check` in `shape` (`compare --json full` and `explain --json`),
  and `rule` in `suite_deltas`. `answered` is `reported` on `log --json`'s
  sightings and spans, the word every sentence already used. A consumer
  reading an old name reads the new one. No alias carries both: the bump is
  the transition. `name` on an `explain` setting fact and `check` on a
  calibration band stay, because they are not this concept.
  The contract's table folds the five keys added under 3 into its base: three
  shipped under 3 in 0.34.0, and `unpaired` on `compare` ships first under 4.
  A bump of `OUTPUT_VERSION` is a minor, and this release is already one.
- **Schema 22: a projection reads who wrote what, and lets digline's own words
  cross in clear** (#323, #711; ADR 0034 §17). A projection receives a
  document and not a suite, so the document now records two provenances, and
  neither adds text:
  - **`SystemConfig.named`**, the keys of a configuration that are digline's
    words (`NAMED_CONFIG_KEYS`), recorded by the driver. In a projection they
    cross in clear, in `values` and in `withheld`; every other key and every
    string value is a token. So `base_url`, `fingerprint`, `resolved_model`
    and the declared rates are named as what digline withheld, where they
    were tokens a reader had to ask the data owner to resolve (#323). A key a
    hand-written target chose stays a token.
  - **`Verdict.origin`**, `builtin` or `foreign`, stamped by the driver: who
    wrote the metadata, not who wrote the class, so `FromAutoevals` is
    foreign. A foreign verdict's own metadata keys become `metadata_key`
    tokens with their values withheld, where they crossed in clear and could
    carry the data an assertion read (#711). A builtin verdict's keys and
    values cross in clear, and so do the keys the driver writes on any
    verdict, `DRIVER_METADATA_KEYS`, so `compare`, `misnamed()` and
    `unreconciled()` still read a projected foreign verdict.

  A document written before 22 records neither, and its provenance is never
  read as digline's: every configuration key and every non-builtin metadata
  key is a token. The 21 -> 22 step writes nothing. `tests/test_projection_gate.py`
  holds both, and one exclusion remains there: numbers. A schema that moves
  is a minor.

### Seen working in a browser — not owed

- **The walkthrough was not owed for 0.35.0, and did not run.** Nothing in the
  launch key, the hand-over or the promote form changed since 0.34.0, the last
  release that ran it: `src/digline/cli/view.py`, `src/digline/report/pages.py`
  and `src/digline/host/promotion.py` have no commit between `v0.34.0` and this
  tag, measured on 2026-10-27. The strings `report/text.py` gained are
  `fact.unpaired.*` and `detail.threshold_moved.*`, and none of them is a
  `view.` key.

### Why this is a minor and not a patch

This release records two things a projection could not read from a document
before: which of a run's configuration keys belong to digline's own vocabulary
(`SystemConfig.named`), and who wrote a verdict's metadata (`Verdict.origin`).
Recording them fixes the day's reading, so a later change to either vocabulary
cannot reinterpret a document written today.

New public names appear — `SystemConfig.named`, `Verdict.origin`, `origin`,
`Origin`, `NAMED_CONFIG_KEYS`, `FOREIGN_METADATA`, `DRIVER_METADATA_KEYS` and
the token kind `metadata_key` — and a verdict whose origin was never recorded
is treated as foreign, which is a behaviour third-party metadata can observe.
That is what makes this a minor.

Schema 22 moves nothing on the wire: `OUTPUT_VERSION` is 4 in this release for
#678's renames, and the two fields add no key to it. The schema step to 22
writes nothing. No document written by 0.34.0 stops being read, which is what
keeps this from being a major.

This release also carries the core half of ADR 0004 §8: a target can report a
cost it cannot compute (`Completion.unpriced`, `Pricing.why_unpriced`) instead
of raising. It also carries the core half of ADR 0054: `NameTable` and its
`mint`. The server's half, which calls them, ships in digline-mcp 0.7.0.

## 0.34.0 — 2026-10-26

digline **0.34.0**.

- **Schema 21, and one command: `digline migrate`.** `SCHEMA_VERSION` moves
  20 → 21 for three fields. The step writes nothing for any of them: a
  document written before this release recorded none, and the absent key says
  *not recorded*, never `null`. A 0.33.x reader refuses a schema-21 document.
  `JOURNAL_VERSION` does not move: a journal line from either side of the bump
  is missing a key, never misread, and that is its rule, as it was for `pid`
  and `host`. **A minor**, under *Choosing the version*: *"a schema change that
  needs `migrate`"*.
- **A line of the bill says whether it is the whole bill** (#563). `calls` and
  `spent_usd` counted the calls on the line and said nothing about the ones
  that were not: a target call or a judge call that raised was on no line, and
  a reply with no `cost_usd` added zero. Each line of `Run.usage` now carries
  two markers, each `true`, `false` or *not recorded*:
  - **`every_call_seen`** is `false` where a call was made and is on no line,
    because it raised. It is *not recorded* where digline cannot know whether
    a call was made: a judged check whose judge is not one it can read, such
    as a judge written as a function. `JudgeBase` gains `raised_calls`, which
    is how a judge's line knows;
  - **`every_cost_known`** is `false` where a call is on the line and its cost
    is not known: a `Response` with `cost_usd=None`, and a reply that is not a
    `Response`.

  In a sum `false` wins over *not recorded*, and *not recorded* over `true`.
  `digline run` adds *not every call seen* or *cost not known for every call*
  to its bill line on stderr where a marker is `false`, and prints the line even
  when every call raised, which it skipped before. `CallTotals.plus` takes
  `spent_usd=None` for an unknown cost, and `NO_CALLS`, the line of no call, is
  new in `digline.core`. `CallTotals()` built by hand claims nothing: its
  markers are *not recorded*.
- **A case says what kind of error errored it** (#425). `CaseResult.error_kind`
  is `raised` where the target or the mapper raised and `shape` where the
  target returned something that is not a `Response`, and `None` on any other
  case. The sentence that says it is the reason, which a redacted or projected
  document does not carry; the word is digline's own and crosses, a projection
  included, where it is checked for its form. `shape` is the target's alone:
  nothing checks what a mapper returns. `ErrorKind` is new in `digline.core`.
  Where the reason is not included, the report and the pages `digline view`
  serves now say the kind after *"Not included in this report."*, in English
  and Italian: that the code asking the system under test, or the code reading
  its answer, raised an error, or that it returned something that is not an
  answer.
- **Three added keys, so `output_version` does not move**: `every_call_seen`
  and `every_cost_known` on each line of `usage` (`run --json` and the MCP
  tools `run`, `get_run` and `get_baseline`), `null` where not recorded, and
  `error_kind` on each case of `get_run` and `get_baseline`, `null` on a case
  that did not error there.
- **The projection gate reads a closed vocabulary as a string** (#710's test).
  It read a field as a string only when its type was `str`, so a `Literal` of
  strings was outside its model half: `Verdict.status` and three fields of a
  recorded answer were, and `error_kind` would have been. Nothing in digline's
  behaviour moves.
- **A projected document is held to ADR 0034 §4's classes by a test, as §16
  said it would be** (#710). Until now nothing held them: `_check_projected`
  checks by name, and a string field added to a case and kept by `redact()`
  reached a projection with a person's name in it, refused by nothing.
  `tests/test_projection_gate.py` walks the projected document and fails on a
  string at a path in none of the three classes, and walks the model so that a
  string field with no place in a projection is red even while it is empty.
  It covers strings less three exclusions, each with its reason: numbers, which
  §4 leaves undecided; the keys of a verdict's metadata (#711); and
  `Run.modules_unchecked`, which crosses a projection in clear (#712). ADR 0034
  and `CLAUDE.md` now say what is held and what is not. Nothing in digline's
  behaviour moves.
- **`output_version` is `3`** (#669). In 0.33.0, under `output_version: 2`,
  `noise_min`, `noise_max` and `noise_samples` on a case row and `within_noise`,
  the count and the boolean, changed what they mean (ADR 0050), and the version
  did not move. It moves now. Version 3 changes no key and no type.
  - **Version 2 is ambiguous, and that is a cost.** A version-2 document from
    before 0.33.0 and one from 0.33.0 read the same and mean different things.
    Nothing in the document tells them apart: `digline_version` names the
    digline that wrote the run, not the one that ran `compare`. A consumer can
    tell only by knowing which digline it ran. `docs/api.md`, *What `--json`
    promises*, says so, and so does the record in `wire/contract.py`.
  - **The rule is extended**: a value that changes meaning with its key and type
    unchanged is a bump, a count or a boolean as well as a number.
  - **The contract's table is folded**: the 34 keys and the one word added under
    version 2 are in version 3's base, each beside its provenance, and the
    delta-pass diffs `_BASE` when the version moved between two tags.

  **A minor**, under the rule this release adds to *Choosing the version*: *"A
  bump of `OUTPUT_VERSION` is a minor"*. It is the first release that applies
  to itself the rule it introduces.
- **`digline run` and `digline rejudge` refuse before spending when the
  baseline is at a schema this digline cannot read** (#621). Until now `run`
  called the target, wrote a run at its own schema beside the baseline, and
  exited `0`, `1` or `2`; `rejudge` called the judge the same way. Only
  afterwards did `compare` exit `64` on the baseline, so the run was paid for
  and the comparison it was made for could not be read. Both now exit `64`
  before the first call, and say which way to go: a newer baseline asks for a
  newer digline, an older one for `digline migrate` (ADR 0014 §5).
  - **`--accepting-baseline-schema N`** runs anyway, on either command, when
    `N` is exactly the schema the refusal names; another number, or one where
    nothing is unreadable, is refused. The acceptance is said on standard
    error once the run is written.
  - **Only the schema is read before spending.** A baseline that is not JSON,
    or belongs to another tenant or suite, is still refused by `compare` and
    not by `run`: anticipating those would make spending depend on the whole
    shape of the baseline. `DocumentRefusedError` gains `declared_schema`,
    which is how the two are told apart.
  - **No baseline is no refusal**: a first run has nothing to be compared with.
  - **The MCP server's `run` tool refuses the same way** through the core, and
    has no way to accept: it takes no such argument. Accepting is done from
    the command line.

  **A minor**, under *Choosing the version*: *"an exit code changed"*, since
  on this input `run` and `rejudge` exited as on any other and now exit `64`,
  and a new option.
- **A run whose every case was suspended no longer reads as every check
  removed** (#671; ADR 0028 §3, corrected). Against a reference that judged its
  cases, each check the suite still declared came back as a rule `missing` and
  `loosened`, beside `config_changed: false`. A side with no case verdict now
  gives no row about the cases, whether or not the suite was also edited. The
  aggregates are compared as before, and removing the last one is still a rule
  removed. What moves, for that input only:
  - `compare --json full`: those `suite_deltas` rows are gone;
  - `explain --json`: so are the `setting` facts of kind `rule` for them;
  - the MCP server's `compare` tool, which returns the same object.

  And where one side did not record a rule's field, the terminal's rules line
  and the report's table now say so, `contains.samples not recorded on both
  sides`, where they printed `samples of contains 2 → —`, a declaration moved
  to nothing under a sentence saying the suite was unchanged. That row was
  already `unknown` on the wire and in `explain`, and it stays so.
  `Comparison.loosened_rules` no longer claims to be what the headline names.
- **The table of what each `min_agreement` floor can catch says what the gate
  computes** (#703). Agreement divides the larger judged side by every sample
  asked for, errored ones included (ADR 0006 §12), and the table's `3/5` row
  said *"any majority of the judged samples"*: two `pass`, one `fail` and two
  errored has that majority, and `3/5` binds on it. The row now reads *three of
  the five agree*, binding only when errored samples leave fewer than three in
  agreement. The `4/5` row named the 3–2 split and stopped there; it binds too
  where errored samples leave fewer than four. Both are corrected in ADR 0006
  §13, in `docs/guide.md` and in `as_agreement`'s docstring, and a test now holds
  each row, in all three places, to `combine_samples` on every vote of five
  with a judged sample. Nothing in the gate moves.
- **`docs/api.md` names the lost pin among what `run_exit_code` cannot see, and
  documents `accepting_pins` and `unjudged_causes`.** Its bullet on
  `run_exit_code` said the function never returns `1` because *worse*, a moved
  canary and a drifted pin are relations, and left out the lost pin, which is a
  relation too (ADR 0051 §3): it now names all four. *Reading and promoting from
  a program* says what `promote`'s `accepting_pins` is for, empty by default and
  `--accepting-pin` on the command line, and the section on exit codes points
  at `unjudged_causes`, the key on `compare --json` that says which causes of
  `2` hold. And *a public name*, which decides when the minor moves, is now read
  in three levels: a name `docs/api.md` lists, a name a plugin uses, and the
  rest of an `__all__` (`RELEASING.md`, *Choosing the version*). Nothing in the
  code moves.
- **A sample that never voted is said where a person looks** (#656, from #598).
  A sampled check can meet its `min_agreement` with a sample that could not be
  judged, and its floor then rests on the judged ones alone. Two places now say
  so:
  - `digline promote` prints one more line per such check, after the line that
    names the baseline: the case, the check, and *"4 of 5 samples were judged,
    so the reference rests on fewer samples than the suite asked for"*. It does
    not refuse: `min_agreement` is the suite author's declaration of how many
    samples are enough;
  - the floor's sentence, in `compare`'s reason, in the report and in
    `explain`, in English and Italian, names the count asked for beside the
    judged one: *"over 4 judged samples of the 5 asked for"*. Where every
    sample was judged it reads as before, word for word.

  Nothing of it reaches `--json`. A run where every sample was judged prints
  exactly what it printed before, at `promote` and everywhere else.
- **`compare --json` and `explain --json` say how far the reference's samples
  spread, on a flip too** (#1; ADR 0006 §6, noted). Each delta and each check
  carries `before_interval`: the range the reference's own samples spanned, as
  `{"min", "max", "samples"}`, or `null` where the reference holds no samples
  for the check. A
  flip still carries no `noise_min`, `noise_max` or `noise_samples`, because
  nothing was judged against an interval, and the report still prints none on a
  flip. The new key is the scale of the movement and changes no verdict and no
  exit code. An added key, which moves no version of its own. This release's
  `output_version` is `3`, for the reason under *`output_version` is `3`*
  above.

  *Corrected 2026-10-26, by the delta-pass over 0.34.0.* The sentence above is
  corrected in place. It read *"An added key, so `output_version` stays
  `2`."* It was written in the cycle, before the bump to 3, and at 0.34.0 the
  version is `3`.
- **`digline run` exits `2` when it judged nothing** (#654; ADR 0049 §3,
  amended). When none of the cases the suite measures was judged, because every
  one was suspended or every one errored, `run` still writes the run and prints
  its key, then says on stderr *"None of the cases this suite measures was
  judged, so this run cannot say whether anything got worse."* and exits `2`. It
  used to exit `0`. **An exit code changed, so the next version is a minor.**
  Only this cause reaches `run`: a run with a case that could not be judged
  beside judged ones, and a first run that lost its scale, still exit `0` from
  `run`, while `report` and `explain` say `2` about them. A script that treats
  any non-zero exit of `run` as a failed run now meets `2` on a run that exists;
  read its key from stdout as before.
- **`digline migrate` replaces a document instead of overwriting it** (#668).
  It rewrote each run and baseline with a write that empties the file before
  the new content arrives, so an interruption in between, such as a full disk
  or a killed process, left a run with neither its old content nor its new
  one. A run has no other copy, because `.digline/.gitignore` excludes
  `*/runs/`. The damage was always detected and never read as a run: `explain`
  and `compare` refused the file, and `list` counted it unreadable. Now the new
  document is written to a temporary file beside the old one and moved into
  place, as `run` and `promote` already did, so an interruption leaves the
  original whole. `docs/migrate.md` has promised this since 2026-08-27, and the
  code did not do it until now. Nothing else moves: no output, no exit code, no
  stored document, and nothing in `__all__` or `api.md`.
- **A sampled check says why a sample could not be judged, even when others
  were** (#655, reported by uoparaji in #600). When some samples of a
  `Repeated` check, a sampled suite or a `--judge-samples` replay were judged
  and some errored, the reason wrote the word `error` in place of each errored
  one and dropped what it said.
  A reader could see that a sample errored and not why. The reason now ends with
  how many could not be judged and what they said, in the form already used when
  no sample is judged at all:
  `mean of 3 samples (0.900000, error, 0.900000); 1 of 3 could not be judged: hit the cap`.
  When the samples did not agree, the rule now comes before that count:
  `…; an errored sample counts against agreement, never for it; 1 of 3 could not be judged: hit the cap`.
  A fold with no errored sample keeps its reason byte for byte. It changes only
  the text of `reason`, which is payload and crosses no boundary. No schema, no
  key, no exit code, and no stored document moves.
- **`digline run` says how many checks could not run** (#654). On stderr, when
  any could not, *"2 checks could not run."*; in `run --json` and
  `rejudge --json`, always, as `errored_checks`, `0` included. The count is every verdict in `error`, a
  case's checks and the run's aggregates alike. An added key, so
  `OUTPUT_VERSION` does not move. The first half of #654 made `run` exit `2`
  when it judged nothing; this is the other half, the sentence.
- **`Comparison` names the paths behind its two pin facts** (#483). Three
  additions: `pinned_changed`, the pinned paths whose outcome is `changed`;
  `pinned_changed_count`, how many; and `pinned_gone`, the paths the reference
  pinned that the judged run neither pins nor records. `pinned_drifted` and
  `pinned_lost` are now read from them, and the headline's clause counts
  `pinned_changed`. `pinned_gone` is narrower than `pinned_withdrawn`, which
  also holds a pin taken off a file the run still records. Nothing moves: no
  exit code, no sentence, no output, no stored document.
- **`digline promote` refuses a drifted or lost pin unless you name it** (#483;
  ADR 0053). When a pinned file drifted from the baseline the promotion
  replaces, or a pin lost its path, `promote` used to promote, and the next
  comparison was green with nothing saying anybody had looked. Now it exits
  `64` with `UnacceptedPinsError`, names the paths, and prints the command that
  accepts them: `--accepting-pin PATH`, once per path. That must be exactly
  the paths implicated. One more, one fewer or another is refused, and a lost
  pin implicates both its old and its new path. It holds whatever the exit
  code, so a drift beside a regression, which exits `1`, is refused too.
  `promote` then says which paths it accepted, and the baseline does not record
  it. The button of `digline view --allow-promote` cannot accept, so it refuses
  such a run and names the command. **A promotion that used to exit `0` exits
  `64`, so the next version is a minor.** `promote_baseline`, `host.promote`
  and `promote_priced` take `accepting_pins`, defaulted to empty. A caller is
  unaffected; a `ResultStore` written outside digline needs the parameter.
- **`compare --json` says which causes of `2` hold** (ADR 0053), as
  `unjudged_causes`: a list of the names of the keys beside it, `unjudged`,
  `scale_lost`, `pinned_drifted`, `pinned_lost` and `nothing_judged`. It lists
  them when a regression makes the code `1` too. An added key, so
  `OUTPUT_VERSION` does not move. `Headline` gains the same field, and it is
  mandatory: a `Headline` built by hand must pass it, because `exit_code` reads
  it.
- **The causes of `2` are written once, in `digline.core`** (ADR 0053):
  `causes_of_two`, `pins_implicated` and the type `CauseOfTwo` are new, and
  `unjudged_cases` moves there from `digline.report`, which still exports it.
  `exit_code` reads the causes from the headline instead of listing them, and
  promotion reads them from the same function. No exit code moves for
  `compare`, `report` or `explain`.

- **`digline run` says when git would commit the run directory** (#523). The
  `.gitignore` digline writes in `.digline/` is written only where none exists,
  and one you already had may lack `*/runs/` or `*/name-table/`. After each run
  it writes, `digline run` asks `git check-ignore` about the tenant's `runs/`
  and `name-table/`, and says on stderr, for each one git would not ignore,
  what `git add` would commit and the line to add. Git decides, so a rule kept
  elsewhere or written another way counts; where git cannot answer, nothing is
  said. `digline rejudge`, which writes a run of its own, says the same. Never
  a refusal, and no exit code changes. New in `digline.host`: `unignored` and
  `unignored_notes`.
- **`digline run` says whether a pending journal's process is still running**
  (#478). Each leg's header records the process id and the host that opened
  it, and the note about a run started and never written now says whether the
  newest leg's process is still running, has ended, or cannot be told from
  here. Resuming is still allowed: the note is there so you do not resume a run
  another process is still paying for. Neither field is compared on resume,
  and `JOURNAL_VERSION` does not move: a journal an older digline left is
  still finished. New in `digline.host`: `this_process`, `process_state` and
  `ProcessState`; `JournalHeader` and `Pending` gain `pid` and `host`.
- **`declared_floor` and `floor_width_refusal` are out of
  `digline.core.types.__all__`.** Both joined it with 0.33.0's bump. No text
  named them, and nothing in this repository outside `digline.core` and
  `digline.run` uses them. `digline.core` never re-exported them. A direct
  import of either still works; `from digline.core.types import *` no longer
  brings them.

  *Added 2026-10-26, by the delta-pass over 0.34.0.* 0.33.0's entry announced
  this removal in its note of 2026-10-21, and this entry, the release that made
  it, did not name it.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough ran on 2026-10-26, before the tag, by Alessandro**, on
  `main` at `479eff8f`. **It was owed:** the refusal ADR 0053 added can be
  reached from the *Make baseline* button of `digline view --allow-promote`,
  and it is a state the page could not show before. That is the case of the
  walkthrough of 2026-10-07, not of 0.31.0's, where `view` changed in two
  answers only. **That state was reached during the run**, not only the
  ordinary path: the *Make baseline* button met ADR 0053's refusal. In his
  words, he followed the documented script from start to finish, all its
  steps went, and so did the refusal on the *Make baseline* button. The script
  is *The walkthrough for `digline view --allow-promote` (ADR 0033 §8)*, in
  `RELEASING.md` under *Before the tag: a control a person meets first in a
  browser*.

## digline-mcp 0.8.0 — 2026-10-29

Published by its own tag, `digline-mcp-v0.8.0`, after digline 1.0.0 was on
PyPI. **A minor**: the keys its tools answer with are renamed at
`OUTPUT_VERSION` 5, and the sentence an agent reads from a refusal under
`--names project` changed.

- **The dependency is `digline>=1.0.0,<2`.** The floor: `errors.translated`
  passes `mint=` to `refusal_text`, and the `explain` tool passes `reading=` to
  `explain_json` and reads `Explained.facts` and `Explained.reading`, all new
  in 1.0.0; against 0.35.0 the calls raise `TypeError`, and there
  `Explained.reading` holds the facts. The cap is the next major: from 1.0.0 a
  minor does not break a public Python signature, so every 1.x installs under
  it. 0.7.0 caps the core at `<0.36`, so a project that holds it stays on
  digline 0.35. This release is the one that stands beside 1.0.0.
- **`examples/operator` requires `digline-mcp>=0.7,<0.9`**, so it installs
  this release.

- **Under `--names project` a refusal names its tokens, not its names** (ADR
  0054 §8). A refusal digline composes from the names it quotes reaches the
  agent with each one minted by the name table, as an answer names it. Where
  the table answers a name wrongly while a refusal is rendered, the agent gets
  the projection's own refusal, which names nothing.
- **The tools answer with the keys of `OUTPUT_VERSION` 5, which renames five
  with no alias.** An agent or a client that reads the old names breaks, so
  each one says the new name:
  - `list_runs`: `runs` is `rows`;
  - `diff`: `runs` is `sides`, holding `left` and `right`;
  - `explain`: the top-level `scope` is `reading`, `comparison` or `run`. Each
    fact's `scope` stays;
  - `log`: each roll's `sent` is `asked`. A sighting's and a span's `sent`
    stay;
  - `get_run` and `get_baseline`: a run document's `disclosure` says
    `artifact_body` where it said `artifacts`.

  The core builds these responses, so this ships on digline 1.0.0, which
  writes `OUTPUT_VERSION` 5.

## digline-mcp 0.7.0 — 2026-10-27

Published by its own tag, `digline-mcp-v0.7.0`, after digline 0.35.0 was on
PyPI. **A minor** (ADR 0054 §5). A declaration with no default stops a
configuration that passes `--root` alone from starting, which is a
command-line option changed in meaning, as `--root` becoming required was in
0.5.0. And the keys its tools answer with were renamed at `output_version` 4.

- **The dependency is `digline>=0.35.0,<0.36`.** The floor: `--names project`
  imports `load_name_table`, `one_table`, `project_check_name` and
  `project_declared`, new in 0.35.0, calls `NameTable.mint`, and passes `mint=`
  to `explained`, `history` and `suite_notes`; against 0.34.0 the imports raise
  `ImportError`. And its tools answer with the keys 0.35.0 renamed. 0.6.3 caps
  the core at `<0.35`, so a project that holds it stays on digline 0.34. This
  release is the one that stands beside 0.35.0.
- **`examples/operator` requires `digline-mcp>=0.7,<0.8`**, because its
  `.mcp.json` and `loop.py` pass `--names clear`, which no earlier release
  knows.

- **Breaking: `--names` is required** (#548, ADR 0054). Declare whether the
  store's names may leave in clear: add `"--names", "clear"` to your MCP
  client's configuration to keep what it did, for example
  `"args": ["--root", "/path/to/your/repo", "--names", "clear"]`. A
  configuration without it has to be updated: the server exits 64 with the
  usage line and starts nothing. There is no default, because whose cases are
  in a store is written nowhere in it. The Claude Code plugin's launcher
  passes `--names clear` to a server that takes it, and says in the script
  when that is wrong.
- **`build_server` takes `names` and `table`, and a call with three arguments
  breaks.** It was `build_server(root, tenant, environment)`, and it is now
  `build_server(root, tenant, environment, *, names, table)`: two keyword
  arguments, both required, `table` being `None` under `clear`. A caller that
  builds the server itself has to be updated: with three arguments it raises
  `TypeError`. Neither has a default for the reason `--names` has none (ADR
  0054 §1): a default here would let a server built in code start with a
  declaration nobody made, which is the gap the required option closes on the
  command line. The function is in `digline_mcp.server.__all__` and no page
  documents it, so under *Choosing the version* in `RELEASING.md` it is the
  third level, internal, and the minor does not rest on it.

  *Added 2026-10-28, by the delta-pass over digline-mcp 0.7.0.* This entry, as
  published with the tag `digline-mcp-v0.7.0` (`CHANGELOG.md` at `9b3cde9d`),
  did not name this change. The record is corrected here, in place; the tag's
  text is not rewritten, and the package on PyPI carries no changelog of its
  own, only a link to this one.
- **`--names project` projects every answer** (#548, ADR 0054 §3, §7). Case
  ids, check names, group labels, calibration checks, configuration keys and
  values and artifact paths leave as tokens from the name table, named at
  start as `--name-table module:attribute`, the syntax `--target` takes. The
  sentences an answer carries are composed from the tokens. `tenant` and
  `suite` stay in clear, as in a projection. Without a table it does not
  start, and says what is missing; a table under `clear` is refused.
- **A gate holds it**: `tests/test_names_gate.py` drives every tool the
  server registers under `project` and fails closed on a string at a path it
  does not classify, so a new tool or a new field is red until it is
  classified.
- **ADR 0054 §8 is not complete.** A refusal the core raises reaches a tool as
  a sentence, not projected, and its names are in no field the gate can
  classify. The five refusals measured under `project` (an unknown run, a run
  diffed with itself, a corrupted run document, a suite outside the root, no
  baseline) quote no name the table minted, and five measurements are not a
  guarantee. An `xfail(strict=True)` in the gate holds what is missing, the
  core's error classes carrying those names in fields, and turns red when they
  do.
- **Breaking: keys renamed at `output_version` 4** (#678), which the core
  release that carries #678 writes. A verdict's check is `assertion` in
  `get_run`, `get_baseline` and each aggregate row of `list_runs`, where it was
  `name`; in `compare`'s and `explain`'s `shape`, where it was `check`; in
  `compare`'s `suite_deltas`, where it was `rule`; and in `log`'s `spread`,
  where it was `name`. `log`'s sightings and spans say `reported` where they
  said `answered`. A client reading an old name has to read the new one. No
  alias carries both. And `explain` no longer adds `key` beside its document:
  the run it read is `run_key`, which it has carried since #448, when `key`
  was kept until the next bump; this is that bump, and `explain` is now
  `digline explain --json` as it is. It rides the minor #548 already makes.
- **`run` refuses an unreadable baseline before it asks for the count, and
  takes `accepting_baseline_schema`** (#707). A baseline at a schema this
  digline cannot read made `run` ask an agent to type back a count of calls,
  and only then say the calls would not be made. The refusal now comes first,
  and names the parameter and the schema by number. `accepting_baseline_schema`
  goes through it as `--accepting-baseline-schema` does on `digline run`, the
  number expiring by itself, and naming another schema is refused. The rule that
  an agent never passes an acceptance on its own initiative now covers the
  parameter, in `AGENTS.md`, the skill and the tool's description. No exit code
  and no name moves: a patch.

## digline-mcp 0.6.3 — 2026-10-26

Published by its own tag, `digline-mcp-v0.6.3`, after digline 0.34.0 was on
PyPI. **A patch, because nothing that worked stops working:** two additions,
a description's text, and the words an unanticipated failure reaches the agent
in, which is a correction of a sentence and not a change to a tool.

- **The dependency is `digline>=0.34.0,<0.35`.** The floor: the `run` tool
  passes `errored_checks=` to `run_json` and imports `unignored` and
  `unignored_notes` from `digline.host`, all new in 0.34.0; against 0.33.0
  the call raises `TypeError` and the import `ImportError`. The cap stays
  `<0.35`. 0.6.2 caps the core at `<0.34`, so a project that holds it stays on
  digline 0.33, and a project that takes digline 0.34.0 resolves the newest
  digline-mcp with no cap at all, 0.5.0, whose `compare` does not answer on
  it. This release is the one that stands beside 0.34.0.
- **The `run` tool's log says when git would commit the run directory**
  (#523). After the run is written, each of the tenant's `runs/` and
  `name-table/` that git would not ignore is a warning in the server's log, on
  its standard error, and not in the answer. Needs the core release that
  carries `unignored`.
- **The `run` tool carries `errored_checks`** (#654), the count `digline run
  --json` carries, from the same function. It needs the core release that
  carries the count, 0.34.0, which is this release's floor.
- **A failure nobody anticipated says whose it was** (#507). It used to reach
  a client as the SDK's *"Error executing tool <name>"*, the same text for a
  failure of digline and a bug in this server. It now says whose code raised
  it (digline, this server, or other code the server ran), its type and its
  `file:line`, and that the traceback is in the server's log, on its standard
  error. **It never says the message**, even from digline's own code: a
  `KeyError` there has the key it was asked for as its message, and that is a
  datum. The server's own refusals and digline's are unchanged. (ADR 0011 §10
  and ADR 0043 §3, amended)
- **The `run` tool's description says a note is answered, not silenced**
  (#504): *"Do not move a tolerance, declare a KIND unchecked, or drop a case
  to make a note go away."* It is the general case of the note on `latest`,
  and it is in `AGENTS.md` rule 6 and in both copies of the skill, word for
  word.

## pytest-digline 0.5.1 — 2026-10-29

Published by its own tag, `pytest-digline-v0.5.1`, after digline 1.0.0 was on
PyPI. **A patch, because nothing the plugin does changes:** its code is
0.5.0's, and no nodeid of its rows, no exit status a session ends with and no
name it exposes moves. What moves is the dependency, as in pytest-digline
0.3.1 and digline-mcp 0.6.2.

- **The dependency is `digline>=0.34.0,<2`.** The cap is the next major: from
  1.0.0 a minor does not break a public Python signature, so every 1.x
  installs under it. 0.5.0 caps the core at `<0.36`, so a project that holds
  it stays on digline 0.35. This release is the one that stands beside 1.0.0.
  The floor does not move: nothing the plugin imports or calls was renamed or
  changed in 1.0.0.

## pytest-digline 0.5.0 — 2026-10-28

Published by its own tag, `pytest-digline-v0.5.0`, after digline 0.35.0 was on
PyPI. **A minor, because the exit status a session ends with changed** (#642):
*Choosing the version* names it among what this package's users rely on,
whatever changed it.

- **The dependency is `digline>=0.34.0,<0.36`.** The cap was raised to `<0.36`
  with the core's 0.35.0, and this is the release that carries it to a user:
  0.4.0 caps the core at `<0.35`, so a project that holds it stays on digline
  0.34. The floor does not move: nothing the plugin calls or imports is new in
  0.35.0. `Loaded`, which #702 annotates with, is imported only for the type
  checker and is in `digline.host` at 0.34.0.
- **A session ends `1` where a check could not be paired with its reference**
  (#642). With the core release that carries the cause `unpaired`, a
  comparison holding a `missing` and a `new` on the same case under the same
  name exits `2`, and a session whose suite digline does not call green ends
  `1`, as it does for every other cause. It ended `0`. **The exit status a
  session ends with changed, so the next version is a minor**, though the
  plugin's code does not change. The rows do not change: the `missing` side is
  still a `SKIPPED` row and the `new` side a row of its own, and the suite's
  sentence in the session's summary says which checks were not compared, with
  both scores. That core is the minor above 0.34, so this reaches a session
  only through the release of this plugin whose cap admits it: 0.4.0's `<0.35`
  does not.
- **`_measure`'s `loaded` is annotated `Loaded`, digline's type, where it
  read `Any`** (#702). Only the annotation moves, and it is a string at
  runtime, so nothing the plugin does changes. A type checker now sees that it
  reads `Loaded.modules_unchecked`.
- **The test module that drove a run is not counted in `modules_unchecked`**
  (#623; ADR 0052, amended). Under `--digline-run`, a test module beside the
  suite that imports the application was recorded as unchecked:
  `['app', 'test_app_first']`. pytest imported it when it collected it, so by
  provenance it was in the count, but it is the run's caller and not something
  the run called. The modules pytest collected as tests are now left out, and
  the application module a test imported is still counted. Outside pytest
  nothing changes. No exit code and no name moves: a patch.

## pytest-digline 0.4.0 — 2026-10-26

Published by its own tag, `pytest-digline-v0.4.0`, after digline 0.34.0 was on
PyPI. **A minor, because a row that passed is now skipped** (#574): a row's
outcome is something this package's users rely on, by the rule that holds for
each package.

- **The dependency is `digline>=0.34.0,<0.35`.** The floor: a check the run
  has no verdict for asks for a `fact.row_missing` sentence, and
  `--digline-run` imports `unignored`, `unignored_notes` and
  `refuse_unreadable_baseline`, all new in 0.34.0; against 0.33.0 the first
  raises `KeyError` and the imports `ImportError`. The cap stays `<0.35`, the
  minor above it. 0.3.1 caps the core at `<0.34`, so a project that holds it
  stays on digline 0.33 and is not told; this release is what lets it take
  0.34.0.
- **`--digline-run` refuses before spending when the baseline is at a schema
  this digline cannot read** (#621). The session already ended with `4` in
  that store, refused by the comparison after the run had been paid for; it
  ends with the same `4` now, before the first call. Its exit status does not
  change, and there is no option to run anyway: the session compares right
  after, so a run against that baseline could not be used. Needs the core
  release that carries `refuse_unreadable_baseline`.
- **`--digline-run` says when git would commit the run directory** (#523), in
  the same words as `digline run`, on the session's standard error, after the
  run is written. Needs the core release that carries `unignored`.
- **A check the run has no verdict for is a `SKIPPED` row, never `PASSED`**
  (#574). When the baseline judged a check and the run did not, the row used to
  pass, though nothing judged it. It is skipped now, and says why: the reason a
  suspended case declares; *"the suite no longer declares this case"*; *"the
  suite no longer declares this check"*, a run-level check included; or, for
  anything else, *"the stored run has no verdict for this check: run it again,
  or pass --digline-run"*. **An output a user reads changed**: a CI that counts
  `passed` rows, through `-rA` or `--junit-xml`, sees skips where it saw passes.
  The rows keep their nodeids, so `-k`, `--deselect` and `--lf` still name them,
  and a session's exit status does not change. The three sentences are
  digline's, so this needs the core release that carries them.

## digline-anthropic 0.7.0 — 2026-10-28

Published by its own tag, `digline-anthropic-v0.7.0`, after digline 0.35.0 was
on PyPI. **A minor, because an exit code changed**: a reply this plugin cannot
price (#569) and a reply with no `usage` (#629) used to error their case, and
are now judged. `temperature`, which an SDK older than 1.0.0 sent, is now
refused.

- **A reply this plugin cannot price is counted, not refused** (#569, ADR 0004
  §8). Two were refused, and their case or their judged check errored over a
  call that had answered: an `inference_geo` with no rate, `"not_available"`
  included (#392), and a write to the 1-hour cache (#368). Their counts are
  now read, `Completion.unpriced` says why the reply is not priced and what to
  pin or use, and the case is judged. `unpriced_of` is new, and
  `geo_multiplier` answers `None` for a geography with no rate where it
  raised. A reply that will not be priced leaves no geography factor for the
  next reading of the price list, which `_WhereServed.why_unpriced` takes
  where the list itself cannot price the reply. **The next version is a
  minor**: an exit code changed. **It needs the core release that carries
  `Completion.unpriced`**, 0.35.0, which is its floor.
- **A count the reply does not carry is *not recorded*, never `0`** (#629,
  ADR 0004 §8.9). `input_tokens` and `output_tokens` are required in the SDK's
  `Usage`, and one missing was read as `0`, which priced the call at nothing.
  The call now hands over `Completion(usage=None)`: it is on the bill line,
  its tokens and its cost are not, and `every_cost_known` reads `false`. The
  counts that were read go with it, because the core cannot hold one count
  apart. A reply with no `usage` at all raised `AttributeError`, and its case
  errored over a call that answered; it is now judged the same way. The cache
  counts, optional in the SDK, stay `0` where a reply omits them, and
  `thinking_tokens` stays `None` for *not reported*. `usage_of` answers
  `Usage | None`. An exit code changed, which the minor above already is.
- **The dependency is `digline>=0.35.0`.** `Completion(unpriced=...)`, the
  override of `Pricing.why_unpriced` and `Completion(usage=None)` are all new
  in 0.35.0. It was `>=0.17.0`.
- **`temperature` is refused, by name and with the reason.** `AnthropicTarget`,
  `AnthropicJudge` and `AnthropicClaimJudge` took it and sent it. The
  `anthropic` SDK has had no such argument since 1.0.0 (0.125.0 is the last
  that takes it, read from each wheel's `Messages.create`), so from 1.0.0 on,
  2.3.0 included, which is what a clean install resolves on 2026-10-26, the
  first call raised `TypeError` from inside the SDK. And Anthropic's API
  version 2026-10-21, which the SDK sends from 2.0.0, answers a request
  carrying it with a 400 on every model, even at its default.
  Dropping it would have been a setting the user wrote that reaches nothing, so
  building a target or a judge with one now raises `ValueError` naming both
  reasons. Left unset, nothing is sent, as before, and the run's configuration
  no longer has a `temperature` key to record. `docs/api.md` and
  `docs/declarative.md` showed it in their first provider example and no longer
  do. **On an SDK older than 1.0.0 it was sent and worked, so the next version
  is a minor.** Needs no core release.
- **A judge with a model that thinks before it answers needs a larger
  `max_tokens`, and the README says so where a judge is configured** (#599).
  The default stays at 400. A model that thinks spends its thinking out of the
  same allowance, and when it fills it every judging call is cut before the
  first character. The README names the default, how to raise it on
  `AnthropicJudge` and `AnthropicClaimJudge`, and that a TOML suite's judge by
  coordinates cannot be given another value, so it moves into a `suite.py`.

## digline-bedrock 0.7.0 — 2026-10-28

Published by its own tag, `digline-bedrock-v0.7.0`, after digline 0.35.0 was
on PyPI. **A minor, because an exit code changed**: a cache write at a TTL
this plugin cannot price (#569) and a reply with no usage block (#629) used
to error their case, and are now judged.

- **A cache write at a TTL this list cannot price is counted, not refused**
  (#569, ADR 0004 §8). A reply whose `cacheDetails` reports a 1-hour write, or
  a TTL this plugin has never seen, was refused (#368), and its case or its
  judged check errored over a call that had answered. Its counts are now read,
  `Completion.unpriced` says why it is not priced, and the case is judged. The
  sentence quotes the model and is scrubbed like the refusal was: an
  application inference profile is an ARN carrying the account. `unpriced_of`
  is new. **The next version is a minor**: an exit code changed. **It needs
  the core release that carries `Completion.unpriced`**, 0.35.0, which is its
  floor.
- **A reply with no usage block is judged, and a count it does not carry is
  *not recorded*, never `0`** (#629, ADR 0004 §8.9). The reply was refused
  unless the model was declared `free()`, and its case errored over a call
  that answered. It now hands over `Completion(usage=None)`: the call is on
  the bill line, its tokens and its cost are not, and `every_cost_known` reads
  `false`. `inputTokens` and `outputTokens` are required in `TokenUsage`, and
  one missing was read as `0`; it is now the same *not recorded*, and the
  counts that were read go with it. The optional cache members stay `0` where
  the reply omits them. A model declared `free()` reads a missing usage block
  as zero: `free()` is your declaration that there is nothing to count.
  `usage_of` answers `Usage | None`. An exit code changed, which the minor
  above already is. The refusals of a reply are still scrubbed, though none
  quotes the model any more.
- **The dependency is `digline>=0.35.0`.** `Completion(unpriced=...)` and
  `Completion(usage=None)` are both new in 0.35.0. It was `>=0.15.0`.
- **The sentence for a missing region names `AWS_DEFAULT_REGION`** (#688). It
  told a user to set `AWS_REGION`, which botocore does not read for the region:
  set on its own it gives none, and the same sentence came back. With no
  profile and no instance metadata, `AWS_DEFAULT_REGION` gave a region and
  `AWS_REGION` alone did not, measured at boto3 and botocore 1.35.0, the oldest
  this plugin admits, and at 1.43.114. The sentence is still a `ValueError`
  raised when the target or the judge is built, and still names `region=` and
  `client=`; only the variable changed. Needs no core release.

## digline-openai 0.6.0 — 2026-10-28

Published by its own tag, `digline-openai-v0.6.0`, after digline 0.35.0 was on
PyPI. **A minor, because an exit code changed**: a reply with no `usage`
(#629), unless the model is declared `free()`, used to error its case, and is
now judged.

- **A reply with no `usage` is judged, and a count it does not carry is *not
  recorded*, never `0`** (#629, ADR 0004 §8.9). The reply was refused unless
  the model was declared `free()`, and its case errored over a call that
  answered. It now hands over `Completion(usage=None)`: the call is on the
  bill line, its tokens and its cost are not, and `every_cost_known` reads
  `false`. `prompt_tokens` and `completion_tokens` are required in the SDK's
  `CompletionUsage`, and one missing was read as `0`; it is now the same *not
  recorded*, and the counts that were read go with it. `prompt_tokens_details`
  is optional, and its counts stay `0` where a reply omits it. A model declared
  `free()` reads a missing `usage` as zero: `free()` is your declaration that
  there is nothing to count.
  `usage_of` answers `Usage | None`. **The next version is a minor**: an exit
  code changed.
- **The dependency is `digline>=0.35.0`**, where `Completion(usage=None)` is
  new. It was `>=0.17.0`.

## 0.33.0 — 2026-10-21

digline **0.33.0**. **A minor, because a comparison forgives less than it did:**
a sampled check used to be given a widened `unchanged` zone whether or not
anyone asked for one, and now it is given none unless it declares
`floor_standard_errors`. A movement your reference used to call noise is
reported. Where a check does declare a width, the floor is a different quantity:
so many standard errors of the movement between the two means, computed from the
reference's samples, which narrows as the number of samples grows instead of
widening. A check whose samples are 0 or 1, and one whose samples agree, get no
floor at all, and their tolerance decides alone. A case check's `samples` row now
prints *stricter* or *looser* where it printed neither, and so does a declared
width that changed. Changing a declared width moves `config_hash`, the same cost
a changed tolerance carries. Schema 20 comes with it, for one field. Run
`digline migrate`. `OUTPUT_VERSION` does not move.

```sh
uv add --upgrade digline
digline migrate --suite suite.py
```

- **Behaviour change: the noise floor is declared, and it is the dispersion of
  the movement** ([ADR 0050](docs/adr/0050-the-noise-floor-compares-a-range-with-means.md),
  #496). Until now every sampled check carried a second route to `unchanged` that
  nobody chose: the interval its reference's samples happened to span. A drop
  inside that interval was forgiven. Two things were wrong with it. It widened as
  samples were added, so steadying a score bought a wider excuse; and it was the
  range of single draws, while what a comparison judges is the movement of a
  mean. And it forgave movements that were not noise at all: on this project's
  own home page, the example that demonstrates the floor had a longer prompt
  between its two runs, so the cost rose for a reason, and the range covered
  it. The example now rewords that line to within three characters of its
  length, and with real noise two of its checks move inside the declared floor
  where three moved inside the range. **Now a check gets a floor only where it
  declares `floor_standard_errors`, and the floor is that many standard errors of the
  movement:** `width · √2 · sd / √K` either side of the reference's score, with
  `sd` and `K` from the reference's judged samples. The `√2` is there because the
  movement is the difference of two means, whose dispersion is `√2` times one
  mean's; without it a width of 2 covers 1.414 standard deviations of what it
  judges rather than 2, and a check that did not change is reported worse about
  12% of the time at five samples, where the tolerance does not already absorb
  the movement — the tail of a t with four degrees of freedom, because the
  dispersion is estimated from those samples too. With the `√2` it is about 6%. **The declared cost:** a suite that declared no width loses the
  floor at once, with no flag and no window, and comparisons that passed on it
  fail. The reason is in the record: a flag would be a standing permission to
  keep a rule nobody chose. A check whose samples are 0 or 1 gets no floor — the
  dispersion of a mean of 0s and 1s forgives almost anything, so its tolerance
  is the control — and neither does a check whose samples agree, because no
  multiple of zero is an interval, nor does one where fewer than two of the
  reference's samples were judged, because a single sample has no dispersion.
  Where a width is declared and one of those leaves no floor, the reason of a
  reported movement says which. A run-level aggregate keeps the range of its
  samples, which this record leaves outside. Whatever prints the floor prints
  what it was computed from, so the interval can be recomputed from the
  sentence. **A case check's `samples` row now carries a direction**, more
  samples reading *stricter* and fewer *looser*
  ([ADR 0028](docs/adr/0028-the-rules-that-moved.md) §4, amended 2026-10-15), and
  a declared width that changed reads *looser* where it rose and *stricter* where
  it fell. Changing a declared width moves `config_hash`, so a run made under
  the old width can no longer be promoted against the new suite and the report
  says the rules changed; a suite that declares none pays none of that.

  **What the entry above did not name, added after publication (2026-10-21).**
  Three pieces of public surface shipped without a word here. The keys that
  carry what the floor was computed from: `noise_width`, `noise_sd` and
  `noise_judged` on every delta of `compare --json` and on every check fact of
  `explain --json`, and `noise_source` on the latter, `reference` for the floor
  a movement was judged against and `run` for the samples a run read alone,
  which is not a floor, and `""` where there is no interval: a movement judged
  without a floor, or a check that took no samples. The same surface in
  Python: those three as fields on `digline.core.AssertionDelta`, as `width`,
  `sd` and `judged` on `digline.core.Noise`, and `noise_source` on
  `digline.report.CheckFact`. The changed-rules table gained a fourth `field`,
  `floor_standard_errors`, and with it a row reading `unknown` with no numbers
  where one side's cases declare different widths; ADR 0028 §2 and §3 name both
  from today. And `digline.core.types.__all__` gained `declared_floor` and
  `floor_width_refusal`, from this release's own bump, which no text named and
  nothing else in this repository uses; 0.34.0 takes them back out of
  `__all__`, where a direct import of either still works. (0.33.0 delta-pass,
  D-1 to D-3)
- **A floor of zero width is no longer printed as a measured one**
  ([ADR 0006](docs/adr/0006-repeated-samples-and-the-noise-floor.md) §6, #602,
  #635). Where a baseline's samples all agree on its own score, a comparison
  used to print an interval — `(0.700000–0.700000 across 5 samples)` — and call
  it the floor that covered a movement. ADR 0006 §6 has said since September
  that an interval of zero width is not a floor, and the outcome was already
  right: `noise_min` and `noise_max` are now `null`, `noise_samples` is `0`, and
  the clause is gone. **No verdict moves**, measured over the offline suite and
  over 19 real runs against one baseline, at case and run level.

  **Found by uoparaji, with the measurement that showed it.** Six runs of a
  two-case suite replaying stored outputs, so that only the judge varied, under
  digline 0.31.0 and config `3bb54311dc664926`:

  ```text
  2026-10-17T17-01-35-365843-00-00-3bb54311dc664926
  2026-10-17T17-14-16-960767-00-00-3bb54311dc664926
  2026-10-18T10-35-36-722379-00-00-3bb54311dc664926
  2026-10-18T10-41-15-056274-00-00-3bb54311dc664926
  2026-10-18T10-46-43-765681-00-00-3bb54311dc664926
  2026-10-18T10-51-59-774797-00-00-3bb54311dc664926
  ```

  Taking each run in turn as the baseline, its floor contained another run's
  mean in 52 of 60 pairs; five of the eight misses came from one baseline whose
  five samples were all `0.700000`, a floor of zero width. Without that
  baseline, 52 of 55. The same six runs measured the dispersion of their own
  means, `0.0167` and `0.0214` by case, against the `0.0151` and `0.0137` that a
  single run's samples predict — the second measurement of between-run
  variation this project has, and, as the issue itself says, one of the judge
  alone and not of the generation.
- **Schema 20, and one command: `digline migrate`.** `SCHEMA_VERSION` moves
  19 → 20 for one field, `floor_standard_errors` on a verdict. The step writes
  nothing: a document written before this release could not have declared a
  width, and the absent key says *declared none*, never `null`. A 0.32.x
  reader refuses a schema-20 document, and a resume journal does not move.
  `output_version` does not move either.

**The browser walkthrough was not owed.** Nothing in the launch key, the
hand-over or the promote form changed since 0.32.1, which declared the same
back to 0.30.0, the last release that ran it. Since `v0.32.1` nothing changed
under `src/digline/host`, in `cli/view.py` or in `report/pages.py`, and
`cli/main.py` changed only in the epilog of `--help`. The pages `view` serves
render a comparison through `report/render.py` and `report/text.py`, which
changed in what a comparison says about the floor and in none of the controls.

## digline-mcp 0.6.2 — 2026-10-21

Published by `v0.33.0`, with digline 0.33.0. **A patch, because nothing the
server does changes:** its code is 0.6.1's. What moves is the dependency, now
`digline>=0.32.0,<0.34`, so a project that holds digline-mcp can take digline
0.33.0. 0.6.1 caps the core at `<0.33`, and a project that holds it stays on
0.32 and is not told. The floor stays `digline>=0.32.0`. What `compare` answers
about the noise floor is the core's, and it changes with digline 0.33.0, above.

## pytest-digline 0.3.1 — 2026-10-21

Published by `v0.33.0`, with digline 0.33.0. **A patch, because nothing the
plugin does changes:** its code is 0.3.0's. What moves is the dependency, now
`digline>=0.32.0,<0.34`, so a project that holds pytest-digline can take
digline 0.33.0. 0.3.0 caps the core at `<0.33`, and a project that holds it
stays on 0.32 and is not told. The floor stays `digline>=0.32.0`. What a
session reports about the noise floor is the core's, and it changes with
digline 0.33.0, above.

## 0.32.1 — 2026-10-19

digline **0.32.1**. **A patch, because nothing digline promised has changed:**
no schema, no `OUTPUT_VERSION`, no migration, and every run, baseline and
report it writes is what it was. What changed is who owns a stream. **Standard
output carries digline alone.** What your suite prints, what the application it
imports prints while it is imported, what your target and your judge print
while they answer, and what a thread or an `atexit` handler of yours writes
after the command has finished, all reach standard error, the stream of the
person who ran the command. They used to reach standard output, ahead of
digline's own lines: the first line of `compare`'s report could be a line your
code wrote, and `key=$(digline run …)` could hold eight lines instead of one.
The server's half of this comes with digline-mcp 0.6.1.

```sh
uv add --upgrade digline
```

- **What your suite prints goes to standard error, not standard output**
  ([ADR 0043](docs/adr/0043-a-message-digline-did-not-write.md) §8, amended
  2026-10-18). Until now a `print` in the suite, in a module it imports, in a
  target or in a judge reached `digline`'s standard output: in `run`, before
  the key, and in `compare`, as the first line, ahead of the sentence. A
  pipeline that read the key from `digline run`, or an action that read
  `compare`'s first line, read your text instead. Now standard output carries
  digline alone, and what your code writes there, through `print`,
  `os.write(1, …)` or a child process, arrives on standard error. **If you
  looked for your own prints on standard output, they are on standard error
  now.** Nothing digline writes moved, and no stored document changes. A
  caller that joins the two streams, as `2>&1` does, sees both together as
  before. What your code writes after the command has finished, from a thread
  still running, an `atexit` handler or a `__del__`, goes to standard error
  too: the `digline` command keeps standard output for itself to the end of
  the process. A program that calls `digline.cli.main.main()` inside its own
  process gets standard output back when the call returns.

**The browser walkthrough was not owed.** Nothing in the launch key, the
hand-over or the promote form changed since 0.30.0, the last release that ran
it. `view` changed in one line: its startup line, which carries the address, is
written through digline's own standard output and flushed there.

## digline-mcp 0.6.1 — 2026-10-19

Published by its own tag, `digline-mcp-v0.6.1`, after digline 0.32.1 was on
PyPI.

- **What the suite prints no longer reaches the protocol stream**
  ([ADR 0043](docs/adr/0043-a-message-digline-did-not-write.md) §8, amended
  2026-10-18; [ADR 0011](docs/adr/0011-the-mcp-server.md) §8). While it
  serves, the SDK points descriptor 1 at standard error, but what a `print`
  left in Python's buffer was written when the server exited, after the
  descriptor had been pointed back: lines that are not JSON-RPC, on the stream
  the client reads. Each tool now writes out what the user's code printed
  before it answers, so it reaches standard error. **Not reached:** a `print`
  from a thread of the suite after the tool has answered, an `atexit` handler,
  or a `__del__` at shutdown. The amendment declares those.
- **The dependency stays `digline>=0.32.0,<0.33`.** The fix is in the server
  alone and needs nothing the core added after 0.32.0.

  **The cap holds where the resolver resolves the whole environment.** In a
  project, `uv add --upgrade digline` keeps digline inside `0.32`; without this
  cap the same command moves to the next minor, which is how we know the cap is
  what held it. `pip install -U digline` and `uv pip install -U digline` do not
  hold it: both install the newer core beside this plugin, pip printing a line
  that begins `ERROR:` and exiting `0`, uv saying nothing at all. Measured with
  pip 26.2.1 and uv 0.11.14 against a `0.33.0` built locally, since PyPI holds
  no `0.33`. So upgrade the core through the project's resolver, or pin
  `digline` yourself.

## 0.32.0 — 2026-10-18

digline **0.32.0**. **A minor, because what a user relies on stops working as
it did:** a command line digline cannot parse exits 64 instead of 2, an option
given two different values is refused, a run that judged nothing exits 2 and
cannot be promoted, and a pinned file renamed and changed exits 2 where the
comparison used to pass. A suite loaded a second time in one process reads its
application from disk instead of what the first load left behind, so a cache or
a client opened at import no longer survives into the next run. A program that
calls `headline`, `render_html`, `run_exit_code` or `refusals_for`, or a store
of its own that implements `promote_baseline`, must now pass
`declared=suite.declared()`. Three things digline could not check — a pinned
file with no reference, a pin the judged run no longer declares, and a module
already loaded from elsewhere — it now names instead of passing over, and none
of them moves an exit code alone. Schema 19 comes with it, for one field. Run
`digline migrate`. `OUTPUT_VERSION` does not move.

```sh
uv add --upgrade digline
digline migrate --suite suite.py
```

- **Behaviour change: a suite loaded again in the same process reads its
  application again** ([ADR 0052](docs/adr/0052-a-suite-loaded-again-reads-its-application-again.md),
  #513). In `digline-mcp` a second load was answered by what the first left
  behind, measured three ways: an edit to the application was not read, a
  second suite's `brief` answered with the first suite's, and a module only the
  first suite's directory held was found from the second. A `pytest-digline`
  session with several suites loads them through the same loader; it was not
  measured. Now, before the next load, digline takes out what it put in
  place for the previous suite's scope: the suite's module, the modules that
  resolved in its directory, the directory on `sys.path`, its path hook, its
  importer cache entry, and the directory in the loader's own `_scoped`.
  Nothing it did not insert is touched. **The declared cost:** a suite that
  counted on module state persisting between runs in one process, a cache, a
  counter or a client opened at import, starts again at each load. A `digline`
  command loads one suite and exits, so nothing changes there. Runs already
  stored by a long-lived process after an edit cannot be told apart: nothing
  they record says which application answered. **A module already loaded from
  elsewhere is named, not refused: `modules_unchecked`.** A test module that
  imports the application before the suite does is the normal pytest layout,
  and digline cannot read that module from source; the run says so. The names
  are on the run document and, beside *already loaded, not read from source*,
  under `digline compare`'s sentence. The count is in the headline, in
  `compare --json` and in the report, read from the judged run alone. It moves
  no exit code. A program that calls `execute()` passes
  `modules_unchecked=loaded.modules_unchecked`; without it, its runs say *not
  recorded*.
- **Schema 19, and one command: `digline migrate`.** `SCHEMA_VERSION` moves
  18 → 19 for one field, `modules_unchecked`. The step writes nothing: a run
  written before this release recorded nothing about which modules it read
  from source, and the absent key says *not recorded*, never zero. Compared as
  the judged run, it gets a sentence of its own, *"This run does not record
  whether the modules it measured were read from source, so whether they match
  the files on disk is not known."*, and `null` in `compare --json`; no number
  moves. **This is what you may meet in CI:** upgrade digline without running
  `digline migrate`, and every run already stored is refused, the reference
  with them. `compare --run latest` exits `64` and says the runs at schema 18
  were ignored and to run `digline migrate`; a run named by its key exits `64`
  with *"schema_version 18 is not supported (expected 19)"*. Migrate once, and
  commit the migrated reference. A 0.31.x reader refuses a schema-19 document,
  and a resume journal does not move. `output_version` does not move either:
  the keys are added.
- **An option given two different values is refused, and the refusal names
  both** (#567). argparse kept the last value of a repeated option and dropped
  the others without a word: `compare --suite a.py --suite b.py` compared
  `b.py` alone and exited with its code, and nothing said `a.py` was gone. Now
  `digline` and `digline-mcp` exit `64` with *"argument --suite: given
  different values ('a.py', 'b.py'); it takes one, so give it once"*. The same
  value given twice drops nothing and still passes; values are compared as
  stored, so `--port 80 --port 080` is one port. `--meta`, which is
  repeatable by design, and flags such as `--json` on `run` are not touched.
  **The declared cost:** a script that builds a command line from defaults
  and overrides one by adding the flag again at the end now exits `64` when
  the new value is different, which is the case it cared about; when it is
  the same, nothing changes. Build the line without the duplicate. A command
  line that says two things at once is the person's mistake, and guessing
  which one they meant is deciding for them in silence.
- **A command line digline refuses exits `64`, not `2`.** An unknown flag,
  a flag with no value, a required flag left out, a choice that is not one,
  or an unknown subcommand exits `64`, `EXIT_USAGE`, as
  [ADR 0008](docs/adr/0008-the-two-run-report.md) §1 said a bad flag did. It
  exited argparse's own `2` instead, in every command and in `digline-mcp`.
  **For whoever reads the code in CI:** from this release `2` means only what
  the contract says, a run that could not be judged. A mistyped flag no longer
  reads as one. A pipeline that treated `2` as "fix the command" now gets
  `64` for that. `--help` and `--version` still exit `0`.
- **Behaviour change: a pinned file renamed and changed in one run exits `2`**
  ([ADR 0051](docs/adr/0051-a-pinned-path-the-run-no-longer-records.md),
  #483). Until now the old path read as *missing* and the new one as *new*,
  neither counted as drift, and `compare` exited `0` with nothing about pins
  in the headline. Now a path the reference pinned that the judged run no
  longer records, beside a pinned path with no reference value, is
  `pinned_lost`, and `compare`, `report` and `explain` exit `2`, as MCP's
  `exit_code` does. **This is what you may meet in CI without looking for
  it:** a comparison that exited `0` on that case exits `2` after upgrading,
  over the same two stored runs. A run that removes one pinned file and pins
  a new one in the same change exits `2` too: from the two documents it
  cannot be told from a rename, and the record declares that cost. To get
  past it, promote the run once you have looked at it.
- **Two facts that move no exit code**, each with a sentence of its own in
  every locale: `pinned_unreferenced`, a pinned file the reference never
  recorded, so whether it changed was not checked; and `pinned_withdrawn`, a
  pin the reference held and this run does not, which ADR 0029 §9 said the
  comparison reports and nothing did. A pin added beside its file, or one
  withdrawn on its own, stays green. `pinned_unchecked` keeps its meaning and
  its count. All three are on the headline and in `compare --json`;
  `output_version` does not move, because they are added keys, and the
  register gains nothing.
- **Breaking: a run that judged nothing exits `2` and cannot be promoted**
  ([ADR 0049](docs/adr/0049-a-run-that-judged-nothing-does-not-pass.md),
  #360, #374). A run judged nothing when none of the cases its suite measures
  was judged: every one suspended, errored or absent from the run. Until now a
  run whose every case was suspended exited `0` and could become the
  reference, and the next round then read every check as *new here* under
  *"Nothing got worse"*. Now `compare`, `report` and `explain` exit `2`, MCP's
  `exit_code` reads `2`, and `promote` refuses it with `NothingJudgedError`,
  whether or not the suite declares an aggregate. A promotion from
  `digline view`'s page refuses it the same way. **There is no flag**: such
  a run was not passing, it was reporting wrongly. To get past it, judge at
  least one case or stop running the suite. A suite of canaries and
  calibration cases only is judged by them and does not turn red. A suite
  that judges at least one of its cases exits exactly as before, and an
  aggregate in error beside judged cases still moves no exit code.
- **The headline says which:** `nothing_judged` on the headline, in
  `compare --json` and in the register's `outcome`, and a sentence of its own
  in every locale. `output_version` and the register's version do not move:
  both are added keys. A register line written before this carries no
  `nothing_judged`, and reads as *not recorded*, never as `false`.
- **Breaking for a program that calls digline's functions:** `headline`,
  `render_html`, `run_exit_code` and `refusals_for`, and the `ResultStore`
  protocol's `promote_baseline`, take a mandatory keyword-only `declared`:
  the suite's declaration, `suite.declared()`, which a run document does not
  carry. Pass `None` only for a document with no suite behind it.
  `digline.host.promote` keeps its signature. A store of your own has to
  accept the argument and hand it to `refusals_for`.
- **A sentence for a pytest session digline did not say green**,
  `fact.session_not_green` in every locale: *"{suite}: digline exits {code},
  so this session does not end green."* pytest-digline prints it (ADR 0049
  §7). An added key; nothing that read the table before reads it differently.
- `digline --help` and the package description now say that the score's own
  movement is measured and reported when you sample, and the description that
  the measurement is the reference's.

## pytest-digline 0.3.0 — 2026-10-18

Published by its own tag, `pytest-digline-v0.3.0`, after digline 0.32.0 was on
PyPI. **A minor, because sessions that passed now stop or fail**, by the rule
that holds for each package: the exit status, the nodeids of a suite named as
`file.py:attribute`, and a suite named twice, below.

- **pytest-digline 0.2.4 does not work with digline 0.32.0.** Every session
  that names a suite with `--digline-suite` stops with *"TypeError:
  headline() missing 1 required keyword-only argument: 'declared'"*, and
  pytest exits `3`. With `--digline-run` the target is called and the run is
  written first, then the session stops the same way. 0.2.4 declared
  `digline>=0.31.0` with nothing above it, so installing or upgrading digline
  gave it 0.32.0, where `headline` takes `declared` and has no default.
  Upgrade to 0.3.0, or keep 0.2.4 with digline 0.31.x.
- **The dependency is `digline>=0.32.0,<0.33`, the first cap on the core.**
  The floor: opening each suite passes `declared=suite.declared()` to
  `headline`, and the summary asks for `fact.session_not_green`, both new in
  0.32.0; against 0.31.0 the first raises `AttributeError`. The cap: a minor
  of the core can change a signature this plugin calls, as 0.32.0 did to
  0.2.4.

  **The cap holds where the resolver resolves the whole environment.** In a
  project, `uv add --upgrade digline` keeps digline inside `0.32`; without this
  cap the same command moves to the next minor, which is how we know the cap is
  what held it. `pip install -U digline` and `uv pip install -U digline` do not
  hold it: both install the newer core beside this plugin, pip printing a line
  that begins `ERROR:` and exiting `0`, uv saying nothing at all. Measured with
  pip 26.2.1 and uv 0.11.14 against a `0.33.0` built locally, since PyPI holds
  no `0.33`. So upgrade the core through the project's resolver, or pin
  `digline` yourself.
- **A run written by `--digline-run` records `modules_unchecked`** ([ADR
  0052](docs/adr/0052-a-suite-loaded-again-reads-its-application-again.md),
  decision 2): the modules the suite's directory holds that were already
  loaded from elsewhere, which in a pytest session is the normal case when a
  test module imports the application first. A run written by 0.2.4 carries
  no such field, and `digline compare` says it is *not recorded*.

**Breaking**

- **A session digline did not say green does not end green** ([ADR
  0049](docs/adr/0049-a-run-that-judged-nothing-does-not-pass.md) §7, #484).
  When any suite's comparison would make `digline compare` exit `1` or `2`
  and the session would otherwise end `0`, it ends `1`. That changes what
  failed no row and ended `0` until now: a pinned file that drifted, and a
  run that judged nothing because every case it measures is suspended, whose
  cases are still `SKIPPED` with their reasons. The summary says why, one line
  per such suite, named by the path of its rows: *"eval/suite.py: digline
  exits 2, so this session does not end green."* `1` and not `2`, because
  pytest's `2` means interrupted. A status that is already not `0` is left as
  it is. **There is no flag**: such a session was not passing. To get past it,
  fix what the suite's sentence names, judge at least one case, or stop gating
  on the suite. Needs the core release that carries ADR 0049.

- **A suite named as `file.py:attribute` has its own nodeids**, which name the
  attribute: `both.py:support::alpha::contains`, where they were
  `both.py::alpha::contains`. Before, two suites from one file collected rows
  with identical nodeids (#566), so `--deselect` with an exact nodeid removed a
  row from both suites, `-k support` selected nothing, and `--lf` reran the
  failed row of both. Now each acts on one suite. A suite named by its file
  alone keeps its nodeids.

  **What breaks, said plainly.** A `--deselect` that names a row by its old
  nodeid matches nothing now, and pytest ignores a value that matches nothing
  in silence: the row it was meant to exclude runs again. pytest-digline warns
  for each such value, naming the nodeid that replaced it, and under
  `-W error` the warning stops the session as a usage error. A `--lf` cache
  that names old nodeids reruns every row once, with only pytest's own header
  line, *"run-last-failure: … known failures not in selected tests"*. A CI
  configuration or a script that names old nodeids has to be updated.

- **Two specs that name the same suite are refused**, as a usage error (exit
  4) that names both, before any suite loads. A suite named twice collected
  its rows twice and printed two identical `FAILED` lines and two identical
  summary lines (#566). The comparison is on the suite a spec resolves to:
  `./both.py:support` and `both.py:support` are one suite, and so are
  `both.py` and `both.py:suite`. Two suites from one file are not, and keep
  working. A dotted spec, `pkg.mod:suite`, is compared as written, because
  which file it imports is known only by importing it. A session that named a
  suite twice, on the command line or in `digline_suites`, now stops: name it
  once.

- **Each line of the `digline` summary starts with the path of its suite.**
  With more than one `--digline-suite`, the summary printed one sentence per
  suite with nothing to say which was which, so a reader could match them to
  the rows only by order. Each line, and the `note:` beside it, now begins
  with the path pytest prints for that suite's rows, relative to the directory
  pytest was started from:

  ```
  =================================== digline ====================================
  support/suite.py: Nothing got worse compared with the reference. …
  billing/suite.py: 1 check got worse compared with the reference. …
  ```

  One suite is named too, so the form does not change when a second is added.
  A script that reads the summary lines sees the prefix. Two suites taken from
  one file are told apart by the attribute their rows' path carries:
  `both.py:support: …` and `both.py:billing: …`.
- **Docs: the README's example summary shows the sentence digline prints.** It
  showed a wording digline does not produce.

## digline-mcp 0.6.0 — 2026-10-18

Published by its own tag, `digline-mcp-v0.6.0`, after digline 0.32.0 was on
PyPI. **A minor, because a command line that worked or failed one way now
fails another:** a refused command line exits `64` instead of `2`, and an
option given two different values is refused.

- **digline-mcp 0.5.0 does not work with digline 0.32.0: its `compare` tool
  does not answer.** The agent receives *"Error executing tool compare"* and
  nothing that names the cause, which in the server's process is
  *"TypeError: headline() missing 1 required keyword-only argument:
  'declared'"*. The other seven tools answer. 0.5.0 declared
  `digline>=0.31.0` with nothing above it, so installing or upgrading digline
  gave it 0.32.0, where `headline` takes `declared` and has no default.
  Upgrade to 0.6.0, or keep 0.5.0 with digline 0.31.x.
- **The dependency is `digline>=0.32.0,<0.33`, the first cap on the core.**
  The floor: `compare` passes `declared=loaded_suite.declared()` to
  `headline`, new in 0.32.0; against 0.31.0 the call raises `AttributeError`.
  The cap: a minor of the core can change a signature this server calls, as
  0.32.0 did to 0.5.0.

  **The cap holds where the resolver resolves the whole environment.** In a
  project, `uv add --upgrade digline` keeps digline inside `0.32`; without this
  cap the same command moves to the next minor, which is how we know the cap is
  what held it. `pip install -U digline` and `uv pip install -U digline` do not
  hold it: both install the newer core beside this plugin, pip printing a line
  that begins `ERROR:` and exiting `0`, uv saying nothing at all. Measured with
  pip 26.2.1 and uv 0.11.14 against a `0.33.0` built locally, since PyPI holds
  no `0.33`. So upgrade the core through the project's resolver, or pin
  `digline` yourself.
- **Breaking: a command line the server refuses exits `64`, not `2`** ([ADR
  0008](docs/adr/0008-the-two-run-report.md) §1). An unknown flag, a flag
  with no value or `--root` left out exits `64`, `EXIT_USAGE`, as `digline`
  does from 0.32.0. Your MCP client reports a server that will not start
  either way; a wrapper that read `2` reads `64` now.
- **Breaking: an option given two different values is refused** (#567).
  `--root a --root b` served `b` and said nothing about `a`. Now the server
  exits `64` with *"argument --root: given different values ('a', 'b'); it
  takes one, so give it once"*. The same value twice still passes.
- **`run` records `modules_unchecked`** ([ADR
  0052](docs/adr/0052-a-suite-loaded-again-reads-its-application-again.md),
  decision 2): the modules the suite's directory holds that this long-lived
  process had already loaded from elsewhere. A run measured by 0.5.0 carries
  no such field, and `compare` says it is *not recorded*. That a suite loaded
  again reads its application again is digline 0.32.0's, and reaches the
  server through it.

## digline-mcp 0.5.0 — 2026-10-12

Published by its own tag, `digline-mcp-v0.5.0`, after digline 0.31.0 was on
PyPI.

- **Breaking: `--root` is required.** Pass the repository that holds
  `.digline/` in your MCP client's configuration, for example
  `"args": ["--root", "/path/to/your/repo"]`. A configuration that leaves it
  out has to be updated: without the flag the server exits 2 with the usage
  line and starts nothing, and your client reports it as failed. It used to
  default to `.`, the directory the client happened to launch it from. Every
  tool, the reading ones included, loads the suite it is named under that
  root, and a `suite.py` is your project's code, so an implied root is how the
  suite of the wrong directory gets run. The Claude Code plugin and every
  configuration in digline's docs already pass `--root`.
- **`run` carries `notes`** (#396). The lines `digline run` prints about the
  suite before the first call reach the agent as a `notes` list, always
  present and empty when there is nothing to say. It is an added key, so
  `output_version` does not move.
- **The README carries `mcp-name: dev.digline/digline-mcp`**, the line the
  official MCP registry reads on PyPI to verify the package, and the package
  ships `server.json`, the registry manifest. Nothing is published to the
  registry yet.
- **The floor is `digline>=0.31.0`.** `run` imports `suite_notes`, which first
  ships in 0.31.0. Against 0.30.0 the import raises `ImportError`.

## pytest-digline 0.2.4 — 2026-10-12

Published by its own tag, `pytest-digline-v0.2.4`, after digline 0.31.0 was on
PyPI.

- **`pytest --digline-run` prints a suite's notes** on stderr beside the
  planned-call count (#396): the lines `digline run` prints about the suite
  before the first call.
- **Docs: the README shows the failure line `check_line` prints.** Its example
  is a drop through the threshold, a flip, which carries no interval. The
  README showed one, in wording that was never in digline's source. ADR 0013
  §6 gains a dated note beside the same stale output.
- **The floor is `digline>=0.31.0`.** `--digline-run` imports `suite_notes`,
  which first ships in 0.31.0. Against 0.30.0 the import raises `ImportError`.

## 0.31.0 — 2026-10-12

digline **0.31.0**. **A minor, because two things a user relies on stop
working as they did:** a target of your own that answers a relative path
through `HasArtifacts` is refused at `run`, and `digline.report.case_page`
takes a mandatory `baseline_key`. Beside them, a `.py` suite run from another
directory records the prompt it sent, and `digline view` stops serving a
verdict for the baseline compared with itself. One public name is added,
`digline.run.suite_notes`, and none is removed. No command or option changes,
and neither `SCHEMA_VERSION` nor `OUTPUT_VERSION` moves.

**Breaking**

- **If you have a target of your own that declares artifacts through
  `HasArtifacts`, answer absolute paths.** A relative path is now refused at
  `run`, with a sentence that names the target's class, and nothing is sent.
  `ProviderTarget`, the only implementation in digline, already answers
  absolute. The path is resolved once, where it is read (#481, ADR 0045), and
  a relative answer would be joined to a second directory.
- **Anchor a target's prompt with `Path(__file__).parent` if you run a `.py`
  suite from a directory other than its own.** A bare relative path such as
  `"prompt.md"` names the file in the working directory, which is the file the
  provider was always sent. Now the run records that file too:
  - **outside the repository**, the run is refused before any call to the
    model;
  - **inside**, it is recorded under its own name, and against a baseline
    promoted on 0.30.0 `compare` reports the old name as no longer declared
    and the new one as added. The exit code moves only if the file is pinned;
  - **pinned**, the run is refused and nothing is sent.

  **How it looks after the upgrade:** one file under test reads *no longer
  declared*, another reads *added since the reference*, and the exit code does
  not change. That is this case.

  Until now the run sent the working directory's file and recorded the
  suite's, so the record named a prompt that was not the one sent. Suites that
  anchor the path, suites run from their own directory, and every TOML suite
  are unaffected: a baseline promoted on 0.30.0 compares clean.
- **Expect a renamed artifact for a symlink a target answers.** It is now
  recorded under the file it points at, the file the boundary checked. The
  bytes are the same. Against a baseline promoted on 0.30.0, the old name
  reads as no longer declared and the new one as added.
- **Pass `baseline_key` to `digline.report.case_page`:** the baseline's key or
  `None`, as `runs_page` already takes, held by `SuiteRuns.baseline_key`. It
  is mandatory, with no default. It is what leaves the baseline's row without
  a link to a comparison the server refuses, and a default would let a caller
  that forgot it keep the link without noticing.
- **If you match digline's wording, update two sentences.** Neither change
  moves a verdict, an outcome or an exit code.
  - **The per-check sentence** reads *"inside / outside the range of the
    reference's individual samples (…)"*, where it read *"within / beyond the
    noise of this check (…)"*. In Italian it reads *"dentro / fuori
    dall'intervallo dei singoli campioni del riferimento (…)"*. The canary
    clause follows, and `compare()`'s `reason` says *"the range of the
    baseline's individual samples"*. The interval is the range of the
    reference's samples, and "noise" read as an uncertainty on the score
    (#496). `--json` does not move.
  - **`rejudge --json`'s `sentence`** carries the replay's sentence, *"1
    answer replayed; no call to the target"*, where it announced *"1 case × 1
    sample = 1 call to the target"*. A re-judge calls no target, and
    `sentence` is the field a program reports the spend from (#500).

**Fixed**

- **A TOML suite run with a relative `--suite` that has a directory in it
  runs** (#481). For example, `--suite eval/suite.toml` from the root, or the
  same through pytest-digline's `--digline-suite`. It exited 64 on
  `…/eval/eval/prompt.md` for a suite whose prompt was where it said.
- **`digline view` no longer serves a verdict for the baseline compared with
  itself** (#489, #498). That pair, which the runs page offered by default
  right after a promotion, was answered *nothing got worse* with 200. It is
  now refused with 400, like every other run compared with itself, with or
  without `against`. A case's page no longer links to it from the baseline's
  row.

**Added**

- **The notes `digline run` prints about a suite reach every front end that
  runs one** (#396, ADR 0024 §6.4). They are the check whose class declares no
  `KIND`, and each tolerance so wide that its check is reported only when it
  flips.
  - `digline run --json` carries them as `notes`: always present, empty when
    there is nothing to say. It is an added key, so `output_version` does not
    move.
  - `digline rejudge` says them on stderr and in `--json`.
  - The MCP `run` tool and `pytest --digline-run` follow in digline-mcp 0.5.0
    and pytest-digline 0.2.4.
  - `digline.run.suite_notes(suite)` composes them, so every front end says
    the same lines.

**Changed, worth knowing**

- **A prompt missing at a suite's import names its absolute path.** Through
  the MCP server that path reaches the agent, where 0.30.0 sent `prompt.md`.
  It is a deliberate widening of what crosses to an agent, allowed by ADR 0043
  §1 as amended (ADR 0045, *Consequences*).

**Docs**

- ADR 0045, *One declared path, resolved once*, accepted. `docs/api.md` says
  why a `ProviderTarget` prompt is anchored with `Path(__file__).parent`.

**The browser walkthrough was not owed.** Nothing in the launch key, the
hand-over or the promote form changed since 0.30.0. `view` changed in two
answers only: `/compare` refuses the baseline compared with itself with 400,
and a case's page no longer links to it from the baseline's row (#489, #498).
Ruled not owed by Alessandro on 2026-10-12.

No `SCHEMA_VERSION`, no `OUTPUT_VERSION`, no migration. digline-mcp 0.5.0 and
pytest-digline 0.2.4 follow on their own tags, with floors at
`digline>=0.31.0`.

## pytest-digline 0.2.3 — 2026-10-07

Published by its own tag, `pytest-digline-v0.2.3`, after digline 0.30.0 was
on PyPI.

- **pytest-digline catches what the command line catches** (#475). After a
  suite had loaded, an `OSError`, a `SystemExit` from a target under
  `--digline-run`, and any exception nobody anticipated reached pytest as
  `INTERNALERROR`. The first two now stop the session as pytest's usage
  error, exit 4, the `SystemExit` with the line that called it. The third
  prints its traceback and digline's sentence, and exits 3.
- **A refusal it prints passes through `visible()`**, as every other line it
  prints does. A refusal raised by a `preflight` reached the terminal with its
  escape sequences live.
- **The floor is `digline>=0.30.0`.** The plugin passes `front_end=` to
  `refused_exit`, which first takes it in 0.30.0 (#452). A floor may not name
  a release that does not exist yet, so it was raised here, after the core.

## digline-mcp 0.4.6 — 2026-10-07

Published by its own tag, `digline-mcp-v0.4.6`, after digline 0.30.0 was on
PyPI.

- **An `OSError` reaches the agent in words** (#451, ADR 0043 §1, amended).
  The server translates it beside digline's refusals, where it answered
  *Error executing tool*. Its message crosses when digline asked and the
  system wrote the words. Otherwise the agent gets the type and the location.
- **A location no longer names the server** (#452, ADR 0043 §2, amended). A
  refusal caught during `run` named *…/digline_mcp/errors.py*; it now names
  the line in the user's code alone.
- **The floor is `digline>=0.30.0`.** `errors.translated` passes
  `front_end=` to `refused_exit` and `to_withhold`, which first take it in
  0.30.0. A floor may not name a release that does not exist yet, so it was
  raised here, after the core.

## 0.30.0 — 2026-10-07

digline **0.30.0**. **A minor, because a store of your own stops satisfying
`ResultStore`**: the protocol gains a sixth method, `delete_run`, and an
implementation written against 0.29.0 lacks it (ADR 0044). The file store that
ships with digline has it. Beside it, one new command, `digline delete`. No
public name is removed, no existing command or option changes, and neither
`SCHEMA_VERSION` nor `OUTPUT_VERSION` moves.

- **`digline delete` removes a run** (#237, #289, ADR 0044). Its document,
  its journal legs, and every replay chained from it across the tenant, by a
  key written out: `latest` is refused. The run under the current baseline is
  refused until another is promoted, and every refusal comes before anything
  is removed. It exits 0 whether something was removed or nothing was, and
  says which. It is not an erasure, and its limits are on
  [its page](docs/delete.md). Not on the MCP server, by construction.
- **`ResultStore` has a sixth method, `delete_run`**, returning `Removal`,
  `RemovedRun` and `Filing`, with two new refusals, `PromotedRunError` and
  `KeylessRunError`. Its reach is a whole tenant: a backend of your own has to
  list a tenant's suites and read every run document in each.

- **An `OSError` reaches an agent in words** (#451, ADR 0043 §1, amended).
  digline-mcp translates it beside digline's refusals, where it reached an
  agent as *Error executing tool* while the command line said what was wrong.
  Its message crosses when digline asked and the system wrote the words, as
  for a baseline digline cannot read. Otherwise the agent gets the type and
  the location, as for any other message digline did not write.
- **An `OSError` a suite raises while it loads is refused with its location**
  and the command that prints the traceback, like any other exception from the
  suite's code. It passed through bare, with no location. The exit code stays
  64.
- **Who raised an `OSError` is read past the standard library.** Digline's own
  read through `pathlib` was taken for the suite's, so an agent was told that
  the message of a cases file digline could not read *"was not written by
  digline"*. Now it arrives whole. The command line does not change.

- **A location no longer names the MCP server** (#452, ADR 0043 §2, amended).
  A refusal caught by the server during `run` (a target's `sys.exit`, a
  `preflight`'s refusal or `OSError`, a target's `config`) said *"reached from
  …/digline_mcp/errors.py"*. It now names the line in the user's code alone.
  Who wrote the message is read as before.

- **pytest-digline catches what the command line catches** (#475, ADR 0041,
  *Not decided here*). After a suite had loaded, an `OSError`, a `SystemExit`
  from a target under `--digline-run` and any exception nobody anticipated
  reached pytest as `INTERNALERROR` and exit 3, which read as a crash of pytest
  or of the plugin. The first two now stop the session as pytest's usage error,
  exit 4, as the CLI refuses them with 64, the `SystemExit` with the line that
  called it. The third prints its traceback and digline's sentence, and still
  exits 3, where the CLI exits 70.
- **A refusal printed by pytest-digline passes through `visible()`**, as every
  other line it prints does. A refusal raised by a `preflight` reached the
  terminal with its escape sequences live.

- **Docs: ADR 0045, *One declared path, resolved once*, proposed** (#476,
  #486). A declared path is resolved once, by whoever opens the file, and a
  path is anchored to the suite only where a suite is necessarily present.
  Nothing in it is implemented in this release: the code is #481. ADR 0042 §2
  is amended and ADR 0007 §6 gains a dated note.
- **The `digline-openai` and `digline-bedrock` READMEs anchor the prompt path**
  with `Path(__file__).parent` (#485), as `digline-anthropic`'s already did. A
  bare relative path is read against the working directory. The READMEs reach
  PyPI with each package's next release.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough ran on 2026-10-07, before the tag, by Alessandro**, on the
  release tree, narrowed to what `digline delete` can leave behind. **By the
  rule in `RELEASING.md` it was not owed:** the launch key, the hand-over and
  the promote form did not change, and neither did `view`'s pages. **It was
  owed all the same, because the states those pages can show did change.** A
  delete can leave a run named by the register and read nowhere, and a key that
  opened a page now answers *run not found*.
  - **The store.** The quickstart, with the baseline on the oldest run and
    committed, two runs after it, and the newest registered `accepted` with the
    register committed.
  - **The refusal.** `delete` on the baseline's run refused with
    `PromotedRunError`, the remedy and the key inside the command, exit 64.
    Nothing moved.
  - **The delete.** `delete` on the newest run removed its document, exit 0.
    Repeated, it said *no document, no legs, no replay. Nothing was removed.*,
    exit 0.
  - **The list.** `digline list` and `view`'s runs page showed the remaining
    run and the baseline's, and no line of what was left out. `git status`
    was clean.
  - **`log`.** Two runs read, and the line *1 run(s) named by the baseline or
    the register were not read here*. *Dispositions recorded* still showed
    the removed run as accepted.
  - **`compare` and `explain`.** On the removed key both refused with
    `RunNotFoundError`, exit 64, and `view`'s `/compare?run=` answered 404,
    *run not found*. On `latest` both read the remaining run: `compare`
    exited 0, and both carried the note that the register names a run not
    read.

## digline-mcp 0.4.5 — 2026-10-05

Published by its own tag, `digline-mcp-v0.4.5`, after digline 0.29.0 was on
PyPI.

- **A refusal no longer carries a message digline did not write to the
  agent** ([GHSA-x6w8-q92m-23h3](https://github.com/digline/digline/security/advisories/GHSA-x6w8-q92m-23h3),
  #445, ADR 0043). It classifies a refusal by type and then by frame, and
  renders it through `digline.wire`: the type, the location and the command
  that prints the traceback, without the message. **This is the release that
  fixes the advisory for an MCP user.** digline 0.29.0 alone does not: with
  digline-mcp 0.4.4 the message still crosses, because 0.4.4 returns the
  refusal's whole text.
- **`latest`'s note reaches the agent** on `get_run`, `compare`, `diff` and
  `explain` (#433), and **`compare` and `explain` name the run they read**
  (#448). This is the MCP half of digline 0.29.0's entries.
- **The floor is `digline>=0.29.0`.** `errors.translated` imports
  `to_withhold` and `refusal_text`, and the four tools pass arguments the
  builders first take in 0.29.0. A floor may not name a release that does not
  exist yet, so it was raised here, after the core.

## 0.29.0 — 2026-10-05

digline **0.29.0**. **A minor, because two things stop working for whoever
upgrades** (ADR 0042, below). A `.py` suite that declares an artifact outside
the perimeter fails at `run`, with exit 64 and the path. A run that records an
artifact under `.digline` or `.git` can no longer be promoted, whatever the
`Disclosure`. Nothing else that worked stops working. No public name is
removed, no command or option changes, and neither `SCHEMA_VERSION` nor
`OUTPUT_VERSION` moves. The criterion is whether something stops working, not
how many people do it.

### Security — a refusal no longer carries a message digline did not write to an agent ([GHSA-x6w8-q92m-23h3](https://github.com/digline/digline/security/advisories/GHSA-x6w8-q92m-23h3), #445, ADR 0043)

- **What crossed.** When code digline runs raised, the MCP server could hand the
  agent that exception's own message. That code is the suite while it loads, the
  application it imports, a target or its `preflight`. The message is written
  by that code, or by a library it calls, and it can quote a case's `vars`:
  `int()`, `float()` and Pydantic's validation errors all quote the value they
  rejected. A digline refusal type the suite raised itself, such as
  `UsageError` or `RefusedError`, crossed on every release of the server.
- **Who wrote a message is now read from the frame that raised it, through
  every wrap, and never from its type.** A refusal that quotes another
  exception carries it as a field (`digline.core.Quoted`), apart from digline's
  own words. The command line, `pytest-digline` and a library caller read
  `str()`, the whole sentence, as before. The MCP server renders the refusal
  through `digline.wire`: the type, the location and the command that prints
  the traceback, and in place of the message a sentence saying it was left
  out and where to read it.
- **A suite that does not parse is the one site the frame cannot see.**
  `compile()` is a builtin, so its frame is digline's, and *"keyword argument
  repeated: <name>"* quotes a name written in a case when the cases are written
  inline. Its message is withheld on the MCP server whatever the frame, and
  digline's sentence keeps the line and the column (ADR 0043 §6, amended).
- **What changes on the command line.** A suite that raises one of digline's
  refusal types while it loads gets the same sentence as any other exception
  from its code: its location and the command, and still exit 64 (ADR 0041
  §4.1 rule 1, amended). Every other sentence reads as it did.
- **What still crosses whole.** A refusal digline wrote, and the import
  system's own *"No module named 'x'"*, rebuilt from the exception's
  attributes, so the diagnosis of a plugin that is not installed is unchanged.
- **The MCP server needs the release of digline-mcp that requires this one**:
  its floor is owed at the cut, in `RELEASING.md`'s table.
- **Held by two gates.** `test_boundary.py` plants the marker in `vars` and
  provokes every member of the class through a tool, with the command line as
  each path's control. `tests/test_quoted_wraps.py` refuses an exception's text
  interpolated into a refusal anywhere outside the carrier.

### Fixed — what a list of runs left out is said once, and laid out (#440)

Seen in the 0.28.0 browser walkthrough, on the note under `digline view`'s list
of runs. Two findings come first, because neither was in the issue:
- **Under `Not shown:`, a piece of advice read as the thing not shown.** The
  page framed the whole note with `Not shown: {note}.`, and since #339 the note
  can carry *run `digline migrate` to bring them up to date* or *upgrade
  digline to read the newer ones*. Under that frame, the advice reads as
  something hidden. That sentence was false, not only redundant. *The
  baseline could not be read* was not a thing not shown either.
- **In Italian, `Non mostrate:` did not agree with what followed it.** It is
  feminine plural and stood before *file illeggibili* and *la baseline …*.

And what the issue reported:
- **Two prefixes, one inside the other.** The doubling dates from the first
  commit and held for every part, not only the misfiled one seen in Safari:
  `Not shown: ignored:`, `Not shown: refused:`, `Not shown: left out without a
  name:`, `Not shown: left out for their name:`. **The page's frame is gone, in
  both languages, and each part keeps its own lead.** On a terminal, in
  `--json`, in MCP and in `resolve`'s errors nothing frames the note, so the
  lead is all that says what a part is.
- **One key three times in one sentence.** A copy was said as `'<key> copy'
  holds run <key>, already filed as <key>.json`. *Holds run `<key>`* added
  nothing: when the name is taken, the run held is the one filed there. Now
  `'<key> copy' holds a run already filed as <key>.json`. The rename and the
  two-files sentences said the key twice and now say it once: `'<stem>' holds
  a run not among the listed runs: rename it to <key>.json`, and `'<stem>': N
  files hold the same run, and none is named <key>.json`. These are the
  store's sentences, so `digline list`, `--json`, MCP and the errors of
  `--run latest` change too. The `note` **string** changes. No key is added or
  moved, so `OUTPUT_VERSION` does not move, as with #339.
- **All on one line.** The page wraps the line as a terminal does. What
  neither had was a break **between the parts**. That structure was always
  there, in the parts the line is built from, and the join flattened it. The
  page now shows each part as an item, and each file a misfiled part names as
  a sub-item.

**Added**, and nothing removed:
- `digline.host.left_out_parts(listed, *, locale)`, the parts before the join.
- `digline.report.LeftOutPart(lead, items)`, the value it returns.
- `runs_page` and `case_page` accept either form in `ignored`.

`left_out` keeps its signature and still returns the one line: it is public
since 0.26.0, and callers outside this repository may use it.

**Not changed:** in clear, the store's sentences stay in English on an Italian
page, as #440 left them.

### Changed — an artifact has two boundaries, and a file from the store or `.git` does not cross (#432, ADR 0042)

A suite could declare any UTF-8 file as an artifact, and under
`Disclosure(artifacts=True)` its whole text crossed: the suite's cases file, a
run under `.digline/`, the name table, `.git/config` with a token in a remote
URL. `Disclosure(artifacts=True)` is still needed for an artifact to cross, but
it is no longer enough on its own.

- **Read.** A declared file outside the perimeter is refused before it is read,
  for every suite format and for what a target names through `HasArtifacts`.
  Until now only the TOML form was checked. A `.py` suite declaring
  `../outside.txt` now fails at `run` with exit 64, naming the resolved path.
- **Exit.** A file under `.digline` or `.git` is still recorded in the complete
  run on your disk, and refused where its text would leave it:
  `report --redacted` and the MCP refuse when the suite discloses artifacts,
  and `promote` refuses **whatever the `Disclosure`**, because a baseline
  carries every artifact's text into a versioned file. Any segment of the path
  counts, compared without regard to case, and so does a key that is absolute
  or climbs out with `..`. The command exits 64 with the path. The document is
  never narrowed instead.

**Added:** `digline.core.barred_from_crossing(key)`, the one predicate all
three exits apply, `digline.core.crossing_refusal(run, going=...)`, and
`CrossingRefusedError`, a `RefusedError`. It is the ninth promotion condition.
It is in `PromotionRefusal` and answered first by `refusals_for`: an artifact
that must not cross is refused until the suite changes, so it is named before a
configuration that moved, which may have been meant.

**What a path cannot see:** a committed `cases.json` beside its suite still
crosses, because the question there is content and not path. So do files git
ignores, such as `.env`. ADR 0042 names both limits.

### Fixed — `compare` and `explain` name the run they read (#448)

`compare --json` named its reference, `baseline_key`, and **not the run it held
against it**. An agent that called `compare(run="latest")` learned whether the
run got worse, and against which baseline, but not which run. To quote it, or
recommend it for promotion, it had to call `get_run` again, and a run landing
in between made that second `latest` a different run. `explain --json` was
worse: the CLI named neither document, MCP's `explain` named the run only
because the server added `key` beside the document, and **neither surface named
the reference**, even in the `comparison` scope, where `explain` holds the run
against the same baseline `compare` does.

- **`compare --json` and MCP's `compare` carry `run_key`**, beside
  `baseline_key`, in both shapes.
- **`explain --json` and MCP's `explain` carry `run_key`, and `baseline_key` in
  the `comparison` scope.** In the `run` scope no reference was read, and the
  key is absent rather than `null`.
- **Derived from the documents read, never copied from the caller.** A key
  typed by hand comes back as a confirmation of the run digline used. Today
  the file store already refuses a file whose name is not its run's key, so
  the two agree; derived in `digline.wire`, the guarantee no longer depends on
  which `ResultStore` is behind it.
- **Added keys under `OUTPUT_VERSION = 2`, in `_ADDED`**, built by
  `digline.wire` and not added by the server. They are optional in the
  contract: `compare_json` and `explain_json` take the documents as new
  keyword arguments with a default, so `digline-mcp` 0.4.4, which passes none,
  keeps working and emits neither.
- **MCP's `explain` keeps its `key`**, which now names the same run as
  `run_key`. Removing a key an agent reads is a change, not an addition, and
  waits for the next `OUTPUT_VERSION` bump.

### Fixed — `latest`'s note reaches an agent and a pytest session (#433)

`--run latest` resolves to the newest run this store can read, and says what
it stepped over: runs at another schema, files left out for their name, and a
baseline or register line that names a newer run nobody can read here. **Only
the CLI said it**, on stderr. `digline-mcp` dropped it in `get_run`,
`compare`, `diff` and `explain`, and `pytest-digline` dropped it after
resolving its own `latest`.

The case that made it matter: the baseline was promoted from the newest run,
and that run's file is gone. `latest` is then an older run, and `compare`
holds it against a newer reference. A `worse` there describes the past
measured against the reference, not a regression. It is a false red, the twin
of the vacuous green, and nothing on those surfaces said so.

- **`compare --json`, `diff --json` and `explain --json` carry `note`**, the
  sentence the terminal prints, and empty for a key typed by hand. `diff` has
  one per side, beside each key (`runs.left.note`, `runs.right.note`). stderr
  still says it. These are added keys under `OUTPUT_VERSION = 2`, in `_ADDED`.
- **MCP's `get_run`, `compare`, `diff` and `explain` carry it too**, because
  those tools return the same object as the `--json`s. `get_baseline` does
  not: a baseline is never resolved, and an empty note there would claim a
  resolution that did not happen.
- **It is the sentence, not its facts**, as `list_runs`'s `note` already is.
  The run it names cannot, by construction, be read here, and a key in a field
  of its own would invite the `get_run` that fails.
- **What an agent should do with it is in the tool descriptions and in
  `AGENTS.md` rule 6:** say it beside the result. Do not pass the run it
  names back. **Do not run the suite to make the note go away**: a newer run
  silences it, finds nothing that was missing, and costs a run.
- **`list_runs`'s description was wrong, and is corrected.** It said a
  non-empty `note` meant runs at an older schema, and told the agent to
  propose `digline migrate`. Since #429 the note also names files left out
  for their name, and that is not a migration (ADR 0040 §5.3). The
  description had to be true before the same note reached four more tools.
- **`AGENTS.md` rule 8 was wrong in the same way, and is corrected.** It said
  `--run latest` starts failing when stored runs are at an older schema. It
  has stepped over them since the scan learned to: it resolves to the newest
  run it can read, says in its note what it skipped, and fails only when no
  readable run is left. The two copies of the `operating-digline` skill carry
  the same correction.
- **`docs/api.md` said the same thing about a renamed run**, under
  `suite_runs`: that `--run latest` fails on a renamed newest run, that the
  page repaired it and not the store, and that an ADR was owed. ADR 0040 is
  accepted and shipped in 0.28.0. A file named otherwise is left out by the
  scan on both lists and counted in `misfiled`, and `latest` resolves past it
  and says so. The paragraph now says that.
- **`pytest-digline` prints it** under the suite's headline in the `digline`
  section of the terminal summary, as `note: …`. It is not a warning, because
  under `-W error` a warning fails the session and a note is not a verdict.

**Added:** `note=` on `compare_json`, `explain_json` and `run_document`, and
`notes=` on `diff_json`. Each is keyword-only with a default, so a caller
written before them still works. A `digline-mcp` released before this one,
run against this core, answers with an empty note, and with none on `get_run`.

**Owed at the cut:** `digline-mcp` passes the new arguments, so its floor
rises to this release, in its own release after the core's. The row is in
`RELEASING.md`'s table. `pytest-digline` reads only `Resolved.note`, public
since 0.6.0, so its floor does not move. It needs a release of its own to
ship this.

### Seen working in a browser — the walkthrough, run though not owed

- **The walkthrough in `RELEASING.md` ran on 2026-10-05, before the tag,**
  between about 13:47 and 13:55 UTC, in Safari on macOS, on the bumped tree
  (#463), in one browser engine, by Alessandro. **By the rule it was not
  owed:** the launch key, the hand-over and the promote form did not change.
  `view.py` moved by two lines, `left_out` to `left_out_parts`, and the
  `/promote` form is outside every hunk #444 changed. It was run for two
  reasons the rule does not see. ADR 0042's ninth promotion condition now
  answers under *Make baseline*, and the walkthrough as written does not
  exercise it. And #440's new layout of the note had never been seen in a
  browser.
  - **Which digline ran:** `digline.__file__` resolved to the bump checkout's
    `src/digline/`, and the promoted document says `digline_version` 0.29.0.
  - **The store.** It is the quickstart, with the baseline on the oldest run
    and committed. It holds a run moved by hand to a name that is not its key,
    a Finder copy (`<key> copy.json`), and a run that records
    `.digline/walk-notes.md` as an artifact. The page listed four runs, and
    that run's row showed `prompt 056885e586b0` beside its date.
  - **#440's note, seen in a browser for the first time.** The doubled frame
    is gone, the two misfiled files are separate items, and each key appears
    once. It reads.
  - **Three presses of *Make baseline*, outside the refusal steps:**
    - on the run that records `.digline/walk-notes.md`: **refused from the
      button by ADR 0042**, naming the run, the artifact, why a baseline is
      different, and what to do. Until then it had been seen only from the
      command line;
    - on the newest listed run: promoted, and `git diff .digline/*/baselines/`
      showed it;
    - on the oldest run, to put the store back as it was: promoted, from the
      normal tab with its valid cookie, at 13:51:31 UTC, between the
      promotion above and the private window below. The first account left this
      press out. The baseline file showed it, holding the oldest run again with
      a new `promoted_at`, and Alessandro confirmed it. It is written here so a
      reader finds three presses and two promotions, not one.
  - **Four refusals, each a 403 with its own cause:**
    - no cookie, in a private window (*carries no cookie*);
    - a cookie from an earlier start, after a restart (*not issued by this
      start … from an earlier start*);
    - an address already opened, reopened in a private window (*already been
      opened*);
    - the button behind that address, with no cookie (*carries no cookie*).

    `git diff` showed nothing new after any of the four.
  - **Checked by the session, on a copy of the store**, once the file and the
    account disagreed: each row's form posts its own run, and the newest
    row's form promotes that run (`Baseline set to …`, the baseline then
    holding its `created_at`). The button does not promote another run.
  - **Found, recorded and not repaired here:** ADR 0042's refusal says
    *whatever the suite discloses* in two sentences in a row, and the second
    generalises what the first has already said of this run. It is the same
    kind of thing as #440's doubled note.
  - **Not tried:** a second browser engine.

## pytest-digline 0.2.2 — 2026-10-05

Published by `v0.29.0`, with digline 0.29.0. Its floor stays `digline>=0.20.0`.

- **`latest`'s note is printed under the suite's headline**, as `note: …`, in
  the `digline` section of the terminal summary: what resolving `latest`
  stepped over, such as a renamed run left out. Its sharpest case is a
  baseline promoted from a run newer than the one compared, where every row is
  an older run held against a newer reference and a red is not a regression.
  It is not a warning, because under `-W error` a warning fails the session and
  a note is not a verdict (#433).
- **The floor does not move.** The plugin reads `Resolved.note`, which every
  release from 0.20.0 carries, checked tag by tag at the cut rather than
  assumed.

## digline-mcp 0.4.4 — 2026-10-05

Published by its own tag, `digline-mcp-v0.4.4`, after digline 0.28.0 was on
PyPI.

- **Code digline runs that calls `sys.exit()` no longer ends the server.**
  That means the suite while it loads, and a target, a check, a judge or a
  `preflight` once it has. Before this, the `SystemExit` passed through the
  SDK's worker thread. The call never answered, the server ended at the next
  request, and the agent read an EOF. Now the tool stops, as asked, and
  answers with the refusal: the exit code asked for and where it was raised.
  The session goes on (#414, ADR 0041 §4.3). This is the MCP half of
  0.28.0's entry.
- **The floor is `digline>=0.28.0`.** `errors.translated` imports
  `refused_exit`, which first ships in 0.28.0. A floor may not name a release
  that does not exist yet, so it was raised here, after the core.
- **0.4.3 keeps working against digline 0.28.0.** It never imports
  `refused_exit`. What it does not have is the answer to a suite's
  `SystemExit`.

## digline-anthropic 0.6.1 — 2026-10-03

Published by its own tag, `digline-anthropic-v0.6.1`. The core does not move.
A patch: nothing that ran on 0.6.0 stops running.

### Fixed — a US-only reply is priced at 1.1x, not at the global rate (#392)

- **A reply served with `inference_geo: "us"` was priced at the global
  rate.** For Claude 4.6 and later models, Anthropic bills US-only inference
  at 1.1x on every token category: input, output, cache writes and cache
  reads. So the run's cost and the judge's `spent_usd` were 10% under, which a
  `CostBudget` reads as good news.
- **It reached `AnthropicTarget`'s own requests**, though the target never
  sends `inference_geo`. A workspace's `default_inference_geo` decides when the
  request does not, and Anthropic configured every workspace that had opted
  out of global routing with `default_inference_geo: "us"`.
- **The cost now follows what the reply reports.** `"us"` is priced at 1.1x,
  and `"global"` or no field at the listed rate. The token counts are not
  touched, only the cost. Anthropic documents only those two geographies, so
  any other value is refused with `UnknownModelError` rather than priced at the
  global rate, as the 1-hour cache write is (#368).
- Read on 2026-10-03 from Anthropic's pricing page, *Data residency pricing*,
  and its data-residency page. `GEO_MULTIPLIERS` in `digline_anthropic.client`
  carries the figures, and a test holds them to what was read.
- **How it is applied, stated because it is a workaround.** The core prices a
  call from the model and the token counts, and neither says where inference
  ran. So the target and the judge hold a view of their price list that
  multiplies each call's cost by the factor the reply reported. The view keeps
  the list's fields, so the declared price and `config_hash` do not move. The
  factor is handed over from the method that reads the reply, which is correct
  because calls to one target or judge are sequential. Neither the call nor
  the parse is overridden: the core's stay the only ones.

## 0.28.0 — 2026-10-05

digline **0.28.0**. **A minor, not a patch.** The exit code contract gains a
value. A consumer that enumerated `0`, `1`, `2` and `64` now receives `70`,
and `examples/operator/loop.py` stops where it used to carry on. That is an
improvement, and it is still a change somebody upgrading can see. The
criterion is whether something a user relies on stops working, not whether
the old behaviour was right (ADR 0041).

### Fixed — a run has one key, and the store refuses a file named otherwise (#332, #429, ADR 0040)

- **One file whose name was not a safe segment stopped `--run latest` for the
  whole suite.** A Finder copy, `<key> copy.json`, was enough: `compare` and
  `explain` exited 64 with `PathRefusedError`, measured. Every other caller of
  `latest` fails the same way by the code, `digline-mcp` and
  `pytest-digline` included, deduced and not driven. `digline list` already
  stepped over it (#429).
- **And the store answered *what is a run's key* two ways**, by the file's
  name and by `key_of(created_at, config_hash)`. A run renamed by hand was
  listed under one and remembered by the other: `latest` named a key the store
  did not answer to, and `list` marked the baseline's row and said, below the
  table, that the baseline's run was not among the runs read (#332).
- **Now one key, enforced by the store.** The scan leaves out a file whose
  name is not its run's key, before it looks at the schema, and `read_run`
  refuses it by that name with `MisfiledRunError`, a `DocumentRefusedError`
  (exit 64). The note says each file and what to do:
  - a renamed file: *rename it to `<key>.json`*;
  - a copy: the name is already taken, and nobody is told to rename it;
  - two files that hold one run, neither under its key: both are named, and
    neither is told to take the name;
  - a key that is not a safe file name: said, and no name proposed.

  The note never says the left-out run was newer. That would rest on a
  `created_at` read from a document nobody validated.
- **What a consumer sees.** A run file renamed by hand is no longer listed,
  read or compared under its file name. Renaming it back to its key restores
  it. MCP's `list_runs` gains `misfiled`, a count, as an added key with no
  bump of `OUTPUT_VERSION`. `log --json` does not carry it, and ADR 0040 §6.5
  says why that is a gap and not an oversight. A document with no
  `created_at` or `config_hash` is not checked, and is refused by the read as
  before (§6.1).
- **The projected page's local guard (#333) stays.** Its branch for a
  readable run under another name can no longer be reached on the file store.
  Its branch for a refused file is still live.

### Fixed — `digline log` reads a projected baseline, and says only what is true of it (#402)

- **On a projected baseline, `digline log` ended in a Python traceback,
  `KeyError: 'provider'`, and exited 1.** In digline's table, 1 is
  `EXIT_WORSE`, and `log` is never a gate. The MCP `log` tool failed the same
  way, as an unexpected error rather than a refusal. A projected reference
  carries its configuration keys as tokens, and the reading looked
  `provider` up by its text. It happened whenever either side of the
  reference carried configuration values.
- **A repair that only stopped the crash would have printed a false
  sentence**, and it was measured before anything was repaired. Make the
  lookup tolerant, and both a reference that reported its model and one that
  withheld it read *"no answering model was reported"*. The lines after the
  crash have #275's shape.
- **The reference now reads *"the configuration is projected, so who was asked
  and what answered are tokens that only the name table can read"***. It is
  the eighth absence of ADR 0020 §3, amended. *Declared no configuration* and
  *several judges* stay true on a projection and still come first. No token is
  printed. On `--json` the sighting has row 2's shape, with `absence:
  "projected"`.
- **Behind the crash, a second defect: a flip against a projected reference
  was missed, and a range was printed.** The spread found the reference's
  aggregate by name, which a projection tokenises. On a projected reference no
  range is read, and the reading says why (ADR 0024 §7.5, amended).
  `spread_absence` gains the key `projected`. This also reached output where
  neither side of the reference carries configuration values, because there
  the crash did not come first.

### Changed — a new word in a map's key vocabulary is an added key

- **`spread_absence` gains `projected` without a bump of `OUTPUT_VERSION`.**
  The JSON contract counted a map's closed key vocabulary as part of its type,
  so a new word moved `_BASE` and, by its rule, was a bump. Ruled now: a new
  key met in a map is what a consumer meets when a key is added to an object.
  The word is recorded in `_ADDED_WORDS` in `wire/contract.py`, beside
  `_ADDED`.

### Fixed — a failure nobody anticipated exits 70, not 1 (#412, ADR 0041)

- **An exception the command line did not translate exited 1, `EXIT_WORSE`**,
  on every command. That was Python's default. A gate that measured nothing
  reported a regression, and readings that never gate (`log`, `diff`, `list`
  and the others) did too. #402 was one such failure.
- **It now exits 70**, a fifth code, `EXIT_INTERNAL`, exported beside the
  others. It prints the traceback, through the same sanitiser as every other
  line, and then *"the failure above was not anticipated. It is not a verdict
  on the suite (exit 70)."* `exit_code()` never returns it. 70 is
  `EX_SOFTWARE` in `sysexits.h`. Nothing here had ever declared 64 a
  `sysexits.h` value, so the pairing is a choice.
- **Three refusals that reached the same path now exit 64**, each like its
  precedent:
  - a custom assertion that is not a dataclass, and the two `by_group`
    mistakes, raise `AssertionShapeError`, a `TypeError` listed in
    `REFUSALS`;
  - a file that cannot be read (`PermissionError`, `IsADirectoryError`) is
    refused like a directory that cannot be listed already was;
  - a suite that raises while it loads is refused like one that does not
    parse or cannot import a module already was. The refusal names the type,
    the message, the line that raised and the suite's own line, and ends with
    the command that prints the full traceback. This reverses 27bc37e, which
    kept such a failure unexpected so that a sentence would not hide where it
    happened. The location keeps that promise. Something raised inside digline
    itself while a suite loads still exits 70 (ADR 0041 §4.1).

  Measured before the change, from the CLI: an unreadable baseline made
  `compare` exit 1.
- **What a consumer sees.** A script that stops on any non-zero code behaves as
  before. A script matching `1` no longer reads these failures as a
  regression. `AGENTS.md` §6 and the `operating-digline` skill name `70`.
  `examples/operator/loop.py` already stopped on any code outside `(0, 1, 2)`.
  Until now such a failure read 1 there, and the operator carried on hunting a
  regression that did not exist.

### Fixed — a refusal reaches an agent as its sentence, and a bare `ValueError` is not a refusal (#415, ADR 0041 §4.2)

- **On the MCP server, most of digline's written refusals reached an agent as
  *"Error executing tool"*.** `Contains(needle="")`, a `Suite` naming a check it
  does not have, an endpoint that does not answer at preflight: each raised a
  bare `ValueError` with a sentence written for its reader. The server
  translates `REFUSALS` and nothing else, so the sentence went to stderr, where
  no client reads it. The loader's comment said the front ends translated
  these, and on the MCP server they did not. They now arrive as their sentence.
- **They are `RefusedError`**, a new class exported from `digline.core` and
  listed in `REFUSALS`. It subclasses `ValueError`, so `except ValueError` and
  `pytest.raises(ValueError)` still catch them. 86 sites raise it.
- **And a bare `ValueError` that reaches a front end now exits 70.** Before,
  the command line exited 64 on every `ValueError`, *"your request was
  wrong"*, so a `ValueError` raised by a mistake inside digline blamed the
  user. A deliberate refusal and a bug both start inside digline, so the frame
  cannot tell them apart. The type is what says *on purpose*.
- **On the command line, a refusal's line names `RefusedError` where it named
  `ValueError`, and the exit stays 64.** A `ValueError` the suite raises
  itself while it loads is now refused with its location, like any other
  exception from the suite's code. It still exits 64: the sentence changes, not
  the verdict.
- **A file that is not UTF-8 is refused where it is read**: a Python suite, a
  TOML suite's cases file, a run, a baseline, a declared artifact. Before, each
  exited 64 by accident, on the codec's own `UnicodeDecodeError`.
- **Deliberately unchanged: the value types keep their bare `ValueError`.**
  That is `Score`, `Verdict`, `Usage`, `JudgeReply`, `ClaimReply` and the `Run`
  family. Digline builds them in its own computation too, so a `RefusedError`
  there would make digline's bug read as the user's again. The parsers inside a
  target's or a judge's call keep it too. Their type name is written into an
  errored verdict's `reason`, which a baseline commits, and nothing in a
  committed document changes.
- **What it leaves.** A bug in a document reader still reads as a refused
  document, because the reader converts a bare `ValueError` into one: a
  document whose score is out of range is the document's fault. A `Score` built
  at module level in a suite exits 70.
- **`digline view`'s page after a promotion shows the outcome, whatever the
  list of runs under it raises.** That page has a different requirement from
  a refusal. The baseline has already moved, and a page that has changed state
  must say so. A command that has changed nothing can refuse and stop.
  Friction 59 was a promotion that looked failed and was not.

### Fixed — a check of the wrong shape is refused before anything is paid, with where it is written (#420)

- **A check missing `name`, `identity`, `threshold` or `tolerance` exited 70**,
  *"not anticipated"*, on what is the user's mistake. The protocol is
  duck-typed, so nothing asked for them until the first reader did:
  `config_hash`, or the step that prepares the run, as an `AttributeError`.
  A class that does not inherit `AssertionBase` was the ordinary way to get
  there. A run assertion of the wrong shape failed the same way while the
  suite loaded.
- **A check that cannot be called exited 0**, with an errored verdict on every
  case, after every call to the target had been paid for.
- **Both are now `AssertionShapeError` when the `Suite` is built**, exit 64,
  before any call. The sentence names the missing members and where the class
  is written. `AssertionShapeError` itself improves too. It was raised lazily,
  inside `config_hash`, and named no location. A class that is not a dataclass
  is now refused at the same moment, with the same location.

### Fixed — a judge that returns the wrong type is named, not the check (#423)

- **A judge that returned something other than its reply was reported as the
  check's defect.** A `dict` from an `LlmRubric` judge errored every case with
  *"assertion raised AttributeError: 'dict' object has no attribute
  'score'"*. The reply was read outside the `try` that catches the judge, so
  the driver's catch named the check, the one component that was innocent.
  `Faithfulness` did the same with `total`.
- **The reason now names the judge**: *"the judge returned a value of type
  dict, not a JudgeReply"*, or *"… not a ClaimReply"* for `Faithfulness`. It is still an
  errored verdict, because a reply exists only once the judge has answered.

### Fixed — a judge of the wrong shape is refused before anything is paid (#423)

- **`LlmRubric(judge="nope")` exited 0**, with an errored verdict on every
  case, after the target had been paid for every one. The judge is first
  called after the target answers, so nothing noticed sooner.
- **`LlmRubric` and `Faithfulness` now refuse a judge that cannot be called**
  with `AssertionShapeError` when they are built, exit 64, before any call.
  This is the shape check above, carried to the one field of a check that is
  called after the target.
- **A judge whose `config` is not a mapping of scalars exited 70**, as a bare
  `ValueError`, while the run was prepared. Nothing had been paid yet. It is
  now `AssertionShapeError`, exit 64, and the sentence names the judge's class.

### Fixed — a target's `price_digest` no longer moves the run's identity without a word (#423)

- **A `price_digest` that `pricing_digest` did not produce was taken into the
  run's identity as it was.** The digest enters `config_hash` unchanged, so
  `3`, `"3"` and `"anything"` gave three different run keys, and none of them
  was the key with no price declared. The key moved for a reason nobody reading
  the run could see, and a baseline promoted that way matched nothing else. A
  falsy value other than `""`, such as `0` or `None`, dropped out of the hash
  without a word. The run exited 0.
- **It is now refused with `TargetShapeError`, exit 64, before any call.** That
  applies to a value that is not a string, and to a string that is not the
  shape `pricing_digest` produces: 16 lowercase hexadecimal characters. Only
  `ProviderTarget` produces a digest, from a price the suite declared, so a
  digest written by hand is a price declaration that goes round ADR 0022. `""`
  still means nothing was declared. `price_digest_of` makes the check, and
  every command that reads the digest reads it there: `run`, `promote`,
  `view`, `rejudge`, the journal.

### Fixed — a target of the wrong shape is refused, or named as the target's code (#423)

- **`preflight = 3` and `config = "x"` exited 70**, *"not anticipated"*, as a
  bare `TypeError` and a bare `ValueError`. A `config` whose values are not
  scalars did the same, from `SystemConfig`. They were found before any call,
  so nothing was paid, but the sentence said digline had failed. All three are
  now `TargetShapeError`, a refusal, exit 64.
- **`check_target` makes the check**, and both entry points call it.
  `execute()` calls it for a library caller, and `load_target` as the target
  is picked, so `promote --target` refuses a target it never runs.
- **A target that returned a `str`, `None` or a `dict` exited 70 after the
  first paid call.** `response.usage` was read outside the target's `try`. It
  is now an errored case, the way a target that raises already is, with the
  reason *"the target returned a value of type str, not a Response: that is the
  target's code, not the endpoint"*. Every case is attempted, because a target
  can return `None` on one path and a `Response` on every other. The call is on
  the bill, with no counts. Under redaction that reason does not cross, so the
  run there does not tell this case from an endpoint that failed. That is #425.

### Changed — a `Suite`'s `assertions` and `cases` are tuples

- **`Suite.assertions` and `Suite.cases` are tuples once the suite is built**,
  whatever sequence was passed. `run_assertions` already was one.
- **Why.** Every check in the `Suite`'s construction is made once. A list
  appended to afterwards, with `suite.assertions.append(...)`, skipped all of
  them: the shape above, a case id already declared, an aggregate over a name
  now shared.
- **Who sees it.** Code that appends to or edits those lists now gets an
  `AttributeError` or a `TypeError` on its own line. In a suite file, that is
  refused with the location, exit 64. Build a new suite instead, with
  `dataclasses.replace(suite, assertions=[*suite.assertions, check])`, which
  runs the checks again. No page, example or plugin in this repository did
  this. One test fixture did, and it was rewritten that way.

### Fixed — code digline runs no longer chooses its exit code (#414, ADR 0041 §4.3)

- **`digline run && digline compare --run latest` passed having measured
  nothing.** A target that called `sys.exit(0)` made `run` exit 0. It printed
  nothing and wrote no run. `compare --run latest` then read the latest stored
  run, which was the baseline, compared it with itself, and exited 0.
- **On the MCP server, one tool call ended the session.** A suite that called
  `sys.exit` while it loaded left the call unanswered. The server ended at the
  next request, and the agent read an EOF. That was measured with a client in
  another process, because a test in the server's own process cannot see it.
- **While a suite loaded, `sys.exit(n)` made `n` digline's exit code** on every
  command, with nothing printed. `1` read as *worse* and `2` as *unjudged*, and
  `0` or a bare `raise SystemExit` made `compare`, `report` and `explain` pass.
  An application module that calls `parse_args()` when it is imported reads
  digline's own arguments, and exited 2.
- **Now the request to stop is honoured, and the code is not.** The person or
  pipeline that invoked digline owns the process.
  - While a suite loads, the exit is refused with its location and the code
    that was asked for, exit 64, like any other failure of the suite's own code.
  - Once it has loaded, the command stops and refuses the same way. That covers
    a target, a check, a judge, a `preflight`.
  - A run in progress keeps its journal, and `digline run --resume` continues
    it.
  - On the MCP server the call answers with the sentence, and the session goes
    on. That half ships with the digline-mcp release that follows this one,
    because the server needs a name new in this core.
- **Not changed.** `execute()` and `measure()` still propagate a `SystemExit` to
  a library caller, which owns its own process. Ctrl-C still exits 130 and keeps
  the journal. A frame cannot tell a real one from code that raises
  `KeyboardInterrupt`, so the two are not told apart. `pytest-digline` is not
  touched.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough in `RELEASING.md` ran on 2026-10-05, before the tag,**
  between about 08:05 and 08:15 UTC, in Safari on macOS, on the release
  branch (#439), in one browser engine. It was owed for 0.27.0's reason. The
  page that carries the promote form reads through a store that now leaves out
  and refuses a run file named other than its key (#435, ADR 0040). And
  `view`'s answer after a promotion changed (ADR 0041 §4.2). The launch key,
  the hand-over and the form did not change.
  - **Which digline ran:** `digline.__file__` resolved to the release
    checkout's `src/digline/`, and the promoted document says
    `digline_version` 0.28.0.
  - **The store carried #435's two cases.** One was a run moved by hand to a
    name that is not its key. The other was a Finder copy, `<key> copy.json`.
    The page listed three runs, with the baseline on the oldest. Neither file
    was listed, and the note under the list named both.
  - **The promotion worked.** *Make baseline*, pressed on the top row, moved
    the baseline to the 08:03:44 run, with `promoted_at` in microseconds and
    `projected: false`.
  - **Four refusals, each a 403 with its own cause:**
    - no cookie, in a private window (*carries no cookie*);
    - a cookie from an earlier start, after a restart (*not issued by this
      start … from an earlier start*);
    - an address already opened, reopened in a private window (*already been
      opened*);
    - the button behind that address, with no cookie (*carries no cookie*).

    `git diff` showed nothing new after any of the four.
  - **Found: the note is true and complete, and badly written (#440).** It
    does not block this release.
    - The page puts *Not shown:* in front of a note that begins *left out for
      their name:*, so two prefixes say the same thing.
    - One key appears three times in one sentence, on a single line.
  - **Not tried: #374's refusal. This is a hole in the walkthrough's store,
    not a case that was missed.** The store is built from the quickstart, and
    the quickstart suite declares no aggregate. So it can never hold a run
    whose run-level verdict is in `error`, and no walkthrough run as written
    can show `view`'s promote button refused on one. 0.27.0 hit the same hole,
    so this is the second release running. Closing it means a walkthrough
    store with an aggregate, and `RELEASING.md` does not have one yet. The
    refusal is covered by `tests/test_promotion_refusals.py`, and `view`
    catches `REFUSALS` whole. That was read in the code, not seen in a
    browser.
  - **Not tried:** a second browser engine.

## digline-bedrock 0.6.1 — 2026-10-02

Published by its own tag, `digline-bedrock-v0.6.1`. The core does not move.
A patch: nothing that ran on 0.6.0 stops running.

### Security — an AWS account no longer reaches the verdicts through a refused reply

- **Two refusals of a reply quoted the model, and were never scrubbed.** One
  is the 1-hour cache write, new in 0.6.0. The other is a reply with no usage
  block, there since the plugin's first release. When the model is an
  application inference profile, it is an ARN carrying the customer's AWS
  account. The plugin scrubs ARNs and accounts out of every error the API
  raises, and these two are raised after that. **So the account reached every
  verdict's `reason`, the run file and the HTML report in clear.** It did not
  reach a redacted document, the wire's run document, or a committed baseline,
  which a run with a refused case cannot become.
- **Both refusals are now scrubbed the same way**, and keep their class:
  `UnknownModelError` and `ValueError`. A test drives both through the driver
  and fails against 0.6.0.
- Found by the delta-pass over 0.6.0, the day 0.6.0 was published.
  `SECURITY.md` declares it, under *Defects in a released package, declared*.

## digline-bedrock 0.6.0 — 2026-10-02

Published by the tag `digline-bedrock-v0.6.0`, **together with digline-anthropic
0.6.0**: both versions moved in one pull request (#395), and a tag publishes
every workspace package the index lacks, so one tag carries both and its
annotation names both. The core does not move.
**A minor, for two reasons.** A suite whose calls write to the 1-hour cache is
refused where it ran before. And the public name `BASE_PRICES` is gone:
`SEEDED_PRICES` replaces it, a table by region, because one price per model
cannot say what Bedrock bills.

### Fixed — the price list, read again against AWS (#369)

- **The list priced models in regions where AWS does not sell them, and its
  own docstring forbade exactly that.** Claude Opus 4.1 and Claude 3.5 Haiku
  were priced in eu-west-1, eu-central-1 and eu-west-3, and AWS's Price List
  has no row for either there. Claude 3.5 Sonnet v2 was priced in all three:
  the Price List has no row for it in eu-central-1, rows without cache rates
  in the other two, and the pricing page sells it in the US only. The same
  file said *"a figure invented for a region nobody checked is worse than no
  figure at all"*. It cost nothing, because a call to a model AWS does not
  serve fails. **The claim was false all the same.** They are no longer priced
  there, and a test holds the rule for every seeded region.
- **Claude Haiku 4.5 was priced 10% under on every `us.` and `eu.` call.**
  From Haiku 4.5 on, AWS bills a geographic profile at the *Standard* price
  and only `global.` at about 10% less. The list priced the geographic profiles
  at the global rate, which is the direction a `CostBudget` reads as good news.
  **That is the reason for this release.** Haiku 4.5 is now $1.10 / $5.50
  through `us.` and `eu.`, and $1.00 / $5.00 through `global.`.
- **Claude 3.5 Sonnet v2: the two AWS sources disagree, and the list takes the
  higher.** The pricing page lists it under *"Public Extended Access,
  Effective 1 Dec 2025"* at **$6 / $30**, cache writes $7.50 and reads $0.60,
  in US East and US West only. The Price List API still says $3 / $15, and so
  did this list. If the page is right, the list was 50% under. It now carries
  the page's figure, and the module says why.
- **The three current models are priced: Claude Fable 5.1, Opus 5.5 and
  Sonnet 5.5**, under `anthropic.claude-fable-5-1`, `anthropic.claude-opus-5-5`
  and `anthropic.claude-sonnet-5-5`. AWS takes none of the three by its bare id
  in the seeded regions, so each is priced through its profiles. Fable 5.1 has
  a `us.` profile and, in the EU, `global.` only. Without a price, `preflight`
  refused every suite that named one.
- **`global.` profiles are priced** wherever the source lists a global price.
  Before this, the cheapest profile failed `preflight`.
- Opus 4.1, Sonnet 4 and 3.5 Haiku were right where AWS sells them, and are
  unchanged there.
- `PRICES_READ_ON` is `2026-10-02`. The module names the source: AWS's Price
  List API, offer `AmazonBedrockFoundationModels`, publication
  2026-09-30T00:19:12Z.

### Fixed — a 1-hour cache write is refused, not priced low (#368)

- **`cacheDetails` splits a reply's cache writes by TTL**, and AWS bills the
  1-hour write at 1.6x the 5-minute one. `usage_of` read only
  `cacheWriteInputTokens` and priced all of it at the 5-minute rate. A reply
  that reports 1-hour writes, or writes at a TTL this plugin does not know, is
  now refused with `UnknownModelError`. That is the class that already refuses
  a cached read with no rate. **Pricing it properly needs a second write rate
  and a split count on `Usage`**, a core change, and is not done here.
- `BedrockTarget` sends no `cachePoint`, so this reaches an injected client or
  a request field. Sonnet 5.5 and Opus 5.5 also list *implicit* prompt
  caching. Whether that writes to the cache without a request, and at which
  TTL, was not measured.

### What you will see

- **A Haiku 4.5 suite on a geographic profile costs ×1.1 against its
  baseline, and nothing in the system changed.** A 3.5 Sonnet v2 suite costs
  ×2. A shipped price does not enter `config_hash` (ADR 0022 §3), so **the
  comparison will not say the rules changed**. A `CostBudget` calibrated on the
  old figures was calibrated on costs that were too low. Read it again before
  trusting its verdict.
- A suite that names Opus 4.1, 3.5 Haiku or 3.5 Sonnet v2 in an EU region now
  fails at `preflight`. Its calls were failing anyway.
- A suite that imported `BASE_PRICES` reads `SEEDED_PRICES[region]` instead.
- A suite that already corrected a price with `Pricing.override` is
  unaffected: a declared price wins.

## digline-anthropic 0.6.0 — 2026-10-02

Published by the tag `digline-bedrock-v0.6.0`, **together with digline-bedrock
0.6.0**. There is no `digline-anthropic-v0.6.0`, and that is not a mistake:
both versions moved in one pull request (#395), and a tag publishes every
workspace package the index lacks, so the first tag would have published both
and a second would have published nothing. One tag carries both, and its
annotation names both. The core does not move.
**A minor, because a suite that ran on 0.5.4 can be refused now**: one whose
calls write to the 1-hour cache.

### Fixed — a 1-hour cache write is refused, not priced low (#368)

- **Anthropic bills a 1-hour cache write at 2x the input rate. This plugin
  priced it at 1.25x**, the 5-minute rate, because `Usage` has one write count
  with one rate behind it. That is 37.5% under on every such token, the same
  silent direction as Fable 5 in 0.5.4: a `CostBudget` could pass on spend that
  exceeded it.
- **A reply that reports 1-hour writes is now refused** with
  `UnknownModelError`, the class that already refuses a cached read with no
  rate. The split is read from `usage.cache_creation`, which the pinned SDK
  (1.8.0) carries. A reply without it is read as before.
- **Pricing it properly needs a second write rate and a split count on
  `Usage`.** That is a core change, and it is not done here.
- `AnthropicTarget` sets no `cache_control`, so nothing it sends asks for a
  1-hour cache. This reaches an injected client.

### Not here

- A reply served with `inference_geo: "us"` costs 1.1x on Claude 4.6 and later
  models, and is priced at the global rate (#392).

## 0.27.0 — 2026-10-02

digline **0.27.0**. **A minor, because a suite that passed on 0.26.0 can
error now**: a check declared with a tolerance that is not finite, such as
`tolerance=math.inf`, produces an `error` verdict where it produced a pass.
Such a check could never report a score that moved, and decision 3 forbids
it. But the rule for the number measures what stops working for whoever
upgrades, and this does. Read that entry before upgrading.

The rest is about documents: what a run file declares is read as declared, or
refused, and never converted into something else. A plain run flagged redacted
was read as redacted, and promoting it committed a baseline that said redacted
and still held the run's metadata. Every document refused for that is one no
released digline wrote. A store directory that cannot be opened is refused
rather than read as empty, and every directory refused for that is one no
released digline could read. Nothing to migrate, no schema change,
`OUTPUT_VERSION` unchanged, and no public name removed. Four are added:
`DirectoryUnreadableError`, and `tolerance_is_blind`, `blind_tolerances` and
`BlindTolerance` for the line `run` now prints about a tolerance that switches
its check off.

Four more say what is true where they said something else. Text that is not
JSON is refused as `DocumentRefusedError`, which `digline-mcp` translates,
rather than escaping as a bare `JSONDecodeError` (#353). A comparison no longer
calls a configuration the same when a withheld field moved behind it, and
calls a token's field *recorded* (#275). Every `--json` document's keys and
types are a table a test reads, so a key that moves without a bump of
`OUTPUT_VERSION` fails the suite (#312). And ADR 0015 §5 no longer calls a
promoted baseline *payload-free*: it holds no recorded answer and keeps every
reason (#391).

### Changed — a tolerance that is not finite is refused, from a file and from code (#379)

- **A run file whose verdict said `"tolerance": true` or `Infinity` compared
  a drop from 0.95 to 0.6 as *unchanged*, and `compare` stayed green.**
  `float()` read `true` as 1.0, and `Infinity` is a literal Python's JSON
  parser accepts although JSON has no such number. A tolerance at least as
  wide as the scale holds every score movement, so the gate passed a
  regression it was there to catch.
- **The reader now refuses both**, along with `NaN`, by field and JSON type.
- **`Verdict` itself now refuses a tolerance that is not finite.** `inf < 0.0`
  is false, so the one check it had let `Infinity` and `NaN` through when a
  verdict was built in code. **This is what can break a suite**: an assertion
  declared with `tolerance=math.inf` now raises when it builds its verdict,
  and the run records that check as `error`.
- **What this does not close.** A finite tolerance can hold every score
  movement in the same way, from a file or from code, and nothing refuses it.
  This entry first said *of 1 or more*, and that was wrong: blindness starts
  at 0.5, see the next entry. It is a vacuous green by declaration, not a
  conversion. Neither one hides an outcome that changes: a flip from `pass` to
  `fail` is a regression at any tolerance.

### Added — `run` says when a tolerance switches its check off (#386)

- **A tolerance at least as wide as the wider side of its threshold holds
  every movement a score can make, and the check then speaks only when it
  flips.** `compare` reads a flip before the tolerance, so the tolerance only
  judges a score that stayed on one side: at most `1 - threshold` on the
  passing side, just under `threshold` on the failing one. At `threshold=0.5`
  a tolerance of `0.5` is already blind. #386 had put the start at 1.0, and
  measured through `compare` the drop from 1.0 to 0.5 is *unchanged* at
  tolerance 0.5 and *regressed* at 0.49.
- **Said, never refused.** A tolerance is the suite's choice, and digline does
  not say how much movement matters. `digline run` prints one line per such
  check on stderr, before the first call, beside the note about a check that
  declares no `KIND`. The exit code does not move.
- **`tolerance_is_blind(threshold, tolerance)`** in `digline.core` is the
  rule, and **`blind_tolerances(suite)`** in `digline.run` returns a
  `BlindTolerance` for each check it names, per case and over the run. A test
  holds the rule against `compare()` itself, at the widest move on each side,
  so a change to `compare()`'s order or precision reddens it.
- **Silence is not a clean bill**, and four blind checks pass it, none
  visible from a declaration:
  - a tolerance wide for how the scores actually move, such as `0.9` on scores
    that move by `0.2`;
  - scores on a grid, such as `examples/classifier`'s `0.4` over five binary
    samples at `threshold=0.5`, blind on purpose;
  - the noise floor, a second way to *unchanged*, measured and never
    declared, which blinds the check the same way when a baseline's samples
    spanned 0 to 1;
  - a threshold that moved between the baseline and the run.
- **Not here: MCP and `pytest-digline`.** The MCP `run` tool has no stderr
  and carries neither this line nor the `KIND` note. `pytest --digline-run`
  prints neither, by the rule `docs/pytest.md` records: a line on stderr is
  not worth raising the plugin's `digline` floor for, and the cost would fall
  on whoever uses the plugin. Whoever writes a suite in pytest may never run
  `digline run`, and is the one these notes are for, so #396 covers both
  notes on both surfaces.

### Fixed — numbers, counts and flags in a run file are read as declared (#379)

- **Usage counts and the bill line were truncated or invented.** `int()` read
  `5.9` as 5, `0.9` as 0, `true` as 1 and `"5"` as 5, and `or 0` read a `null`
  cache count as 0. They are now read by `declared_integer`.
- **Every other number went through `float()`**: `threshold`, `spent_usd`, a
  score, its samples and their interval, a calibration band's ends, and a
  recorded answer's `cost_usd` and `latency_ms`. That read `"0.5"` as 0.5 and
  `true` as 1.0. `cost_usd` and `latency_ms` took `NaN` and `Infinity`, and
  samples written as the string `"01"` read as two samples, one per
  character. They are now read by `declared_number`: a JSON number, finite,
  never a boolean. **An integer is accepted where a number is declared,**
  because JSON does not tell `1` from `1.0` and another program's serializer
  may write either.
- **`canary`, `judged`, `withheld`, `oversize` and the journal header's
  `record_responses` went through `bool()`.** `"false"` read a plain case as a
  canary and a deterministic check as judged, and `null` read a canary as a
  plain case. They are now read by `declared_boolean`.
- **Absent still means what it meant.** No cost, no cache count, no flag:
  `None`, 0 and false, as before. What changed is `null`, which is now
  refused wherever the history shows no writer ever put one. Every writer of
  `cost_usd` and `latency_ms` was guarded by `is not None`, the cache counts
  are written only when not zero, the flags only when true, and no migration
  writes any of them.
- Each refusal names the record, the field and the JSON type, never the value.
  `int()`'s own message used to echo the file's text.

### Fixed — a plain run could be promoted as redacted, and three flags were read through `bool()` (#379)

- **A plain run whose file said `"redacted": true` was promoted into a
  baseline that declared itself redacted and still carried the run's
  payload.** The reader does not read a reason it believes was removed, so it
  dropped every reason and suspension reason, and kept the metadata beside
  them. Promoting that run wrote the misreading into `baselines/`: no reason
  left, `"customer": "Mario Rossi"` still there, under a flag that says
  redacted. Nothing was refused at any step. The flag did not even have to be
  `true`: `bool()` read `"false"`, `1` and `[0]` the same way.
- **A document that declares itself redacted and still carries a `reason` or
  a `suspended_reason` is now refused.** Decision 9 already says those fields
  are absent in a redacted document, and every digline that ever wrote one
  omitted them. **What it cannot check is metadata and artifact text**: a
  `Disclosure` may let them cross, so under `"redacted": true` they are a
  legal shape that nothing in the file tells apart from a plain run's.
  A plain run with no reason anywhere, flagged `true`, is still read as
  redacted.
- **`suspended` lost content the other way.** `0`, `""` and `null` read a
  suspended case as one that was not, and its reason was never read.
- **All three are now read by `declared_boolean`**: a JSON boolean, and
  anything else refused naming the field and the JSON type, never the value.
  The refusals that did happen before named something else: a missing
  `reason`, a `config_hash` that is not a digest, a configuration with no
  model.
- No released digline wrote anything but `true` or `false` in these three
  fields, no migration does, and none wrote a reason into a redacted
  document. So a document this refuses was edited by hand or written by
  another program.

### Fixed — a store directory that cannot be opened read as empty (#365)

- **With a suite's run directory at mode `000`, `digline list`, `log` and
  `migrate` said there was nothing and exited 0.** `compare --run latest` said
  to run the suite first. `Path.glob` catches the error that opening the
  directory raises and returns no matches, on Python 3.12, 3.13 and 3.14 alike,
  so "there are no runs" and "the runs could not be read" printed the same.
  Measured on 3.14.5, macOS; `view` and `digline-mcp` list the same way and
  were not run.
- **A journal directory that cannot be opened read as nothing pending**, so
  `--resume` answered `pending: none`. Inside an unreadable run directory it
  did so on 3.14 only, through an `is_dir()` that answers `False` there.
- **The baselines and register directories were not silent on 3.12 or 3.13,
  and were on 3.14.** A baseline and a register are read by name, not listed,
  and their `exists()` check raised a bare `PermissionError` on 3.12 and 3.13,
  a traceback at the command line. Python 3.14 answers `False` instead, so
  `read_baseline` returned no baseline and `read_register` an empty register.
  3.14 is a classifier in `pyproject.toml`, and CI runs 3.12 and 3.13 only.
- **Each is now refused as `DirectoryUnreadableError`**, naming the path and
  the operating system's reason, on every version. A directory or file that is
  absent is still an empty list, no baseline or an empty register, as before.
  It is a refusal, not a count in the listing's note: the note counts files
  that were opened and could not be placed, and here nothing was opened, so no
  count would be true.
- **Not measured on Linux or Windows.** The `glob` that swallows the error is
  the standard library's own Python, the same on every platform, so the
  refusal is expected wherever `os.scandir` refuses. Root is expected to read
  a mode-`000` directory on Linux, and then there is nothing to refuse.

### Fixed — text that is not JSON is refused as `DocumentRefusedError` (#353)

- **`run_from_json` let `json.JSONDecodeError` through bare.** It is a
  `ValueError` that is not in `REFUSALS`, the types `digline-mcp` translates.
  The route certain to reach it is a program outside digline reading a
  committed projection; whether a store read reaches it was not checked. The
  0.21.0 conversion of a bare `ValueError` could not see it: that conversion
  is in `run_from_dict`, and the text is parsed one call earlier.
- **It is now refused as `DocumentRefusedError`**, with the `JSONDecodeError`
  chained as its cause. The message is a description and a position, never a
  part of the document.
- **The limit 0.26.0 wrote on the API page is gone**, because it is no longer
  true. 0.26.0's own entry still states it, and of 0.26.0 it is true.

### Fixed — a withheld field no longer reads as the same configuration, and a token's field is "recorded" (#275)

- **On a comparison of two projections, a model that changed behind a named
  endpoint read as *"the same configuration as the reference"*.** The
  headline chose its sentence by finding a withheld field in
  `OBSERVED_FIELDS`. On a projected document every configuration key is a
  token, so the lookup missed. That falsely confirmed an identity, the same
  defect 0.12.1 had repaired in clear.
- **The same lookup was wrong in clear, twice.** A `base_url` that moved is
  withheld and is not in the set, so the endpoint moved and the headline
  said *"the same configuration"*. A withheld `fingerprint` is in the set, so
  the headline said *"the answering model is withheld"* while the answering
  model was in clear beside it.
- **The headline now counts the withheld fields and names none**: *"the same
  declared configuration; 2 of its fields are withheld, so whether they
  changed is not known"*. That is true in clear and projected alike. **The
  price**, in clear at a named endpoint: a count stands where the answering
  model used to be named.
- **On a projected document, the report and `explain` said a field the
  provider reported was *"not sent for the reference"* or *"configured
  with"*.** Where the key is a token, the verb is now *"recorded"*, which is
  true of a sent field and of a reported one. In clear, a reported field
  still says *reported* and a sent one *sent* or *configured*, as ADR 0005
  §9 and ADR 0020 ruled. The verb depends on the regime because one verb
  everywhere would lose that distinction, and every branch is true.
- **Not changed:** on a projection, the *"echoed"* clause still drops
  without a word, because the key it looks up is a token. Nothing false is
  said there, and what a reader at the software house loses is ADR 0034
  §15's question.

### Changed — the JSON contract is a table a test reads (#312)

- **Until now one `--json` builder of twenty-three had its keys pinned**:
  `compare`, through `COMPARE_KEYS`. In the others a key could be renamed,
  removed or given another type with the suite green and no bump of
  `OUTPUT_VERSION`. Measured before this change: 31 of the 297 literal keys in
  `src/digline/wire/` were quoted in no test, and of sixteen changes made to
  them (eight keys renamed, a key added to eight builders), fifteen left the
  whole suite green.
- **`contract.py` now holds every document's shape as a table**: each object
  the builders emit, its keys, and the JSON types each value may take, with
  `bool` and `int` told apart. `tests/test_wire_keys.py` builds every document
  under fixtures that reach every shape and key, and fails on a key the table
  does not name, a key it names and the document lacks, and a value of another
  type. The same sixteen changes, plus four type changes, now fail it, twenty
  of twenty.
- **An addition and a change are told apart.** The table as it stands today is
  `_BASE`, pinned by a digest beside `OUTPUT_VERSION`. A key added from now on
  is an entry in `_ADDED`, and a release lists its new keys by diffing `_ADDED`
  between two tags (`RELEASING.md`). Editing `_BASE` fails the test, and what
  it asks for is a bump.
- **What it does not catch, written beside the table:** a vocabulary value
  that becomes another word, a number that changes meaning, bytes inside a
  string, and a type on a branch no fixture reaches.
- **`run_document`'s docstring promised a test that did not exist.** It said
  *"a field added here without a decision fails a test"*, and named
  `tests/test_wire_boundary.py`, which tests what must be absent. A key added
  to the document that crosses the boundary left the suite green. It names the
  test that now holds it, and says what it said before.
- Nothing a consumer reads moved: no key, no type, `OUTPUT_VERSION` unchanged.
  The table and the test are private, and no public name was added.

### Documented — a promoted baseline holds no recorded answer, and keeps every reason (#391)

- **ADR 0015 §5 called the committed baseline *payload-free*.** Promotion
  strips the recorded answers, and that holds. It keeps every verdict's
  `reason`, which ADR 0002 §2 names as payload: a plain run promoted on
  `8db9602` committed `"redacted": false` with its reason intact. §5 now has a
  dated note beside the sentence, which is kept as written, saying what it
  claimed, what is true and what is not.
- **ADR 0018 §2 repeated the sentence**, and has the same note. A search of the
  ADRs, `CLAUDE.md`, `docs/`, the READMEs and the code found no other place
  that says it; *payload-free* appears in no docstring.
- Nothing in the code moved. In world 1 the baseline stays inside the
  developer's perimeter, and ADR 0034 already closes the software house's shape
  by committing a projection of the reference.

## digline-anthropic 0.5.4 — 2026-10-02

Published by its own tag, `digline-anthropic-v0.5.4`. The core does not move.

### Fixed — the price list, against Anthropic's published rates (#293)

- **Three of the four models were priced wrong.** The rates were read again
  from Anthropic's pricing page on 2026-10-02:
  - **Fable 5** was priced at $3 / $15 against a published **$10 / $50**. Its
    cost was under-counted by ×0.3, so a `CostBudget` on it could **pass on
    spend that exceeded it**. That is the reason for this release.
  - **Opus 5** was priced at $15 / $75 against $5 / $25, over-counted ×3.
  - **Sonnet 5** was priced at $3 / $15 against $2 / $10, over-counted ×1.5.
    Anthropic's page says $2 / $10, introductory until 2026-08-31, is now the
    standard price, and the increase to $3 / $15 will not occur.
  - **Haiku 4.5** was right, and is unchanged.

  Cache rates move with each model.
- **The three current models are priced: Fable 5.1, Opus 5.5 and Sonnet 5.5.**
  Without a price, `preflight` refused every suite that named one, and the
  only way through was `Pricing.override`. Fable 5.1 and Opus 5.5 read the
  cache at 0.025x and 0.05x the input rate, not the usual 0.1x, and the list
  carries those rates.
- `PRICES_READ_ON` is `2026-10-02`, and the module names the page it was read
  from. The page it named before now redirects to another one.
- **The module's rule on releases now depends on the error's direction.** It
  said a moved price never earns a release. It now says a list that prices
  below cost is repaired with a release, because it lets a budget pass in
  silence, and one that prices above can wait.

### What you will see

- **On a run made after upgrading, a Fable 5 suite costs ×3.3 against its
  baseline, and nothing in the system changed.** Opus 5 reads ×0.33 and
  Sonnet 5 ×0.67. A shipped price does not enter `config_hash` (ADR 0022 §3),
  so **the comparison will not say the rules changed**. The baseline is still
  promotable, and its cost was read on the old list. A `CostBudget` calibrated
  on those figures was calibrated on false costs. Read it again before trusting
  its verdict, or re-promote once a run on the new prices is green.
- A suite that already corrected a price with `Pricing.override` is
  unaffected: a declared price wins.

### Not here

- A 1-hour cache write is still priced at the 5-minute rate (#368).
- `digline-bedrock`'s list has not been checked (#369).
- Nothing yet notices a stale list. A scheduled comparison with the source is
  proposed and not built (#370).

## 0.26.0 — 2026-10-02

digline **0.26.0**, with **`digline-mcp` 0.4.3** on the same tag. **A minor,
because a run that could be promoted on 0.25.3 can be refused now**: a run
whose run-level verdict is in `error` is refused promotion (#374). Under
`by_group` a small group errors routinely, so a suite with one promoted its
runs until this release and cannot from it. Read that entry before upgrading.

The rest leaves existing suites, scripts and documents working. A projected
list of runs no longer carries the store's file names, in a field or in its
`repr` (#362). One run the store refuses no longer fails a whole list, in
`list`, `log`, `view` and MCP (#314). A version a file declares is read as
declared, never through `int()` (#350), and so is a replay's judge count
(#367). And the line under a list says what was left out in the page's
language (#339). Nothing to migrate, no schema change, `OUTPUT_VERSION`
unchanged with two added keys, and no public name removed. One name is added,
`digline.host.left_out`, and `SuiteRuns` gains `skipped`, `unreadable_count`
and `advice()`. `SuiteRuns.listing` is still there, deprecated, and `None` on
a projected list.

- **A program that builds a `SuiteRuns` itself must pass the two new
  fields.** `skipped` and `unreadable_count` have no default, and `listing` is
  now the last field, typed `Listing | None`. Nothing in this repository or in
  `digline-ward` builds one: `suite_runs` is how a `SuiteRuns` is made.
- **Where `list` or `log` exited 64 over one file the store refuses, they now
  list the rest and exit 0**, naming what they left out (#314). And a file
  digline did not write that declares `18.0` or `"18"` as its version, read
  before, is refused now (#350).
- **The examples' caps move to `<0.27`**, as on every minor.

### Fixed — a replay's judge count is read as declared, never through `int()` (#367)

- **`Run.judge_samples` was read with `int(raw.get("judge_samples") or 0)`**,
  the coercion #350 removed from `schema_version`, applied to a count. `5.9`
  read as 5, a count the replay did not use. `0.9`, `false`, `""`, `0.0` and
  `null` read as 0, a replay that never measured the judge's range, so the
  report said the range was not measured. `"5"` read as 5.
- **It is now read by `declared_integer`**: an `int` that is not a `bool`,
  and anything else refused naming the field and the JSON type, never the
  value. Two refusals were wrong before: `true` was refused with a sentence
  about `1`, a value the file does not hold, and `"x"` with `int()`'s
  message, which echoed the file's text.
- **What did not move.** An absent key is still 0, which is how a run that
  did not measure is written. An explicit `0` is still accepted, and so is
  any integer. Whether a count is allowed (0, or at least 2) is still
  `Run`'s own rule.
- No released digline wrote a non-integer here: `run_to_dict` writes an `int`,
  and only when it is not 0. So the document this refuses was edited by hand
  or written by another program.

### Changed — a run-level verdict in `error` refuses promotion (#374)

- **`promote` refused a run with an errored case, and promoted one whose only
  error was a run-level figure.** ADR 0002 §8's condition 3 says *"one or more
  verdicts are in `error`"*; `refusals_for` read case verdicts only. An
  aggregate over an empty denominator (a `Recall` over a group with no
  positive case, or every case suspended) is `error`, and that run became a
  baseline without a word. It is now refused with `ErroredRunError`, and the
  message names the check: *"could not judge 1 run-level check(s)
  (recall[group=travel])"*.
- **What it costs.** Under `by_group`, small groups error routinely (ADR 0010
  §8). A suite with one could promote its runs until now and cannot after
  this. The remedy is the one ADR 0010 §8 names, in the suite: the group is
  too small, or the aggregate is the wrong question for it.
- **What did not move.** No exit code: an errored aggregate still exits 0,
  as ADR 0010 §8 rules. ADR 0027 says it should not, and the two records
  disagree; that half is open on #374. `digline view` still offers the
  promote button on such a row, and the store refuses the click, as it
  already did for a calibration case outside its band.

### Fixed — a projected list of runs no longer carries the file names (#362)

- **`SuiteRuns.listing` is `None` on a projected list.** #333 kept file names
  out of `note()`, `runs` and `refused`, and counted them in `unnamed`. The
  same `SuiteRuns` still carried the store's scan in `listing`, unchanged.
  Its `runs` held every file the scan kept, including the ones `unnamed`
  counts so as not to name them, and its `unreadable` held each file's
  name, control characters included. That is the delta-pass F-1 loss, by a
  door #333 did not close. Only a caller passing a minter met it: every call
  in this repository passes `mint=None`.
- **And it did not have to be read to leak.** `SuiteRuns` had the generated
  `repr`, which printed `listing`. So any log line, f-string or traceback
  that printed a projected list put the names back. The `repr` is now
  written by hand. It shows the keys of `runs` and `refused` and the counts,
  in both regimes, and never the scan or a `Run` in full.
- **The scan's counts are on `SuiteRuns` now**, in both regimes:
  `skipped` (by schema version), `unreadable_count` and `advice()`. Before,
  they existed only inside `listing`. No reader, here or in `digline-ward`,
  ever read `listing.runs` or the names in `unreadable`, and every reader
  read the counts. `unreadable_count` is not called `unreadable`, because
  `Listing.unreadable`, one attribute away, is names.
- **`listing` is deprecated in clear too, and stays for now.** The published
  `digline-mcp` passes `listed.listing` to `runs_json`, and removing it
  would break that published caller. It goes in a step of its own, with
  `runs_json` taking the counts.
- **This is a change you can see** only from a program that passes a minter
  and read `listing`. It now gets `None` and reads the counts.

### Changed — what a list of runs left out, in the page's language and at a bounded length (#339)

- **`digline view` says what the read left out in the page's language.** The
  line under the list was English inside an Italian sentence on `?locale=it`.
  It is now built by **`digline.host.left_out(listed, *, locale)`**, new and
  public, with the locale mandatory as on `render_html`. In clear, a refusal's
  own sentence is the store's and stays in English.
- **A case's history shows the line too.** `docs/api.md` says whoever shows a
  history shows it beside it, and `view`'s case page did not. `case_page` takes
  it as `ignored`, which defaults to empty.
- **The line names at most three refused runs** and counts the rest: `and 2
  more`. Every refused run is still in `SuiteRuns.refused`. This changes the
  `note` string in `list`, `--json` and MCP's `list_runs`, not its key, so
  there is no `OUTPUT_VERSION` bump.
- **The baseline's part says only what is true beside a history.** It said
  *"the baseline was promoted from run …, which is not in this list, so no run
  is compared with it"*. It now says *"the run the baseline was promoted from,
  …, is not among the runs read"*. On the list, the missing `*` says the rest.
- **`view` no longer advises `digline migrate` for every line.** Since #314 the
  line also names refused runs and an unreadable baseline, which no migration
  recovers. The advice now comes with the schema skips it is about, in the
  direction the numbers say.
- **`SuiteRuns.note()` keeps its signature.** It stays the English line for a
  terminal and for `--json`.
- Not here: on a projected list, `SuiteRuns.listing` still carries file names
  (#362).

### Fixed — a version is read as declared, never through `int()` (#350)

- **A run declaring `18.9` or `"18"` was read as a current run.** The reader
  turned `schema_version` into an integer with `int()`, so `18.0`, `18.9` and
  `"18"` all read as schema 18, and the file could be listed, compared and
  promoted as a run this version understands. Nothing said so. It is refused
  now, by the reader itself, and `read_run` names why.
- **One such file no longer fails every list of its suite.** `scan_runs` read
  the version outside its handler: `"x"` raised `ValueError`, and `null` or a
  list raised `TypeError`. With `null`, `digline list` exited **1** with a
  traceback. `1` is `EXIT_WORSE`, so a crash read as a verdict. `digline view`
  closed the connection. `log`, MCP and `--run latest` failed the same way,
  which was read from their code and not run: each calls `scan_runs` first.
  The scan now counts the file as **unreadable**:
  `ignored: 1 unreadable file(s)`, and the rest of the list stands.
- **`1.5` and `true` are no longer counted under schema 1.** `int()` made them
  1, so the listing said *1 run(s) at schema 1* and advised `digline migrate`,
  which then refused by naming what schema 1 lacks. They are unreadable too,
  and no advice is given, because nothing recovers them.
- **Why *unreadable* and not *skipped*.** `skipped` counts by a schema the file
  declares, and `advice()` points at `migrate` or at an upgrade. Neither
  recovers a version that is not an integer, so either sentence would be false.
  A third count would have moved `OUTPUT_VERSION` to tell apart two things
  nobody can act on differently.
- **The rule is one function, read in four places.** `declared_integer` and
  `declared_version` in `digline.core.run` (not in `__all__`) accept an `int`
  that is not a `bool` and refuse anything else. They are read by the reader,
  `migrate`, the scan, and the journal header's `journal_version` and `leg`,
  where `int()` read `"3"` and `3.9` as journal format 3. The refusal names the
  field and the value's JSON type, **never the value**, because the value is
  text from a file and would reach a terminal and a page.
- **This is a change you can see** only on a file digline did not write.
  digline has always written the version as an integer. A file edited by hand
  or written by another tool, run or baseline, that declares `18.0` was read
  before and is refused now.
- **`view`'s fallback after a promotion has no store-made trigger left.** Its
  two tests broke the list with this defect. They now inject the fault into
  the server's process and assert that the injected sentence reaches the page.
  The fallback stays: it is for a list that raises after a write *anyway*.
  **Declared, not ruled:** it catches `REFUSALS` and `ValueError`, which is
  narrower than its docstring's *whatever the list does*. That narrower catch
  is why `null` closed the connection.

### Documented — the tenant directory gives addressing, not access (#140); the resolver's row (#354)

- **Five more places said the filesystem enforces the *separation* between
  tenants.** It enforces **addressing**: filing or reading one client's history
  as another's is refused. It is not access control, because one OS user reads
  every tenant. They say so now: `store/file_store.py`'s module docstring,
  `ResultStore`'s class docstring, `tests/test_store.py`, ADR 0011 §8 under a
  dated note, and `examples/operator/journal.py`. ADR 0002 §1 and fixed
  decision 8 were corrected on 2026-09-26; these repeated the old claim. The
  dated note under ADR 0002 §1 says how the last two escaped the sweep that
  listed the others.
- **ADR 0002's bridge bullet says its generated `case_id` is owed to ADR
  0023**, the way the line above it already says its anonymisation was
  corrected. The words stay until ADR 0023 is accepted.
- **`docs/api.md`'s import table no longer counts the resolver's refusals.** It
  said five, and the section lists seven: two arrived in #291 and the row was
  not updated. It now says *its refusals* and points at the section, which is
  the one place that names them.
- Nothing in the code moved. Every change is a docstring or a document.

### Changed — one run the store refuses no longer fails the whole list (#314)

- **`digline list`, `digline log`, `digline view`, and MCP's `list_runs` and
  `log` now show the rest of the list** when one stored file is at the current
  schema but is not a run the store will read: a mandatory field missing, or a
  document filed under another suite or tenant. The scan reads only
  `schema_version`, so it passed such a file, and the bare read after it raised
  for the whole list. `list` and `log` exited 64, `view` answered 400 on its
  first screen and on every case page, and the two MCP tools returned an error.
  - **This is a change you can see**: where you got a refusal you now get a
    list with a row missing, and the missing row named. `list` and `view` print
    `refused: N run(s): <key> (<why>)` beside what the scan skipped. `log`
    counts them: `N run(s) were refused by the store and not read`.
  - **A baseline the store cannot read no longer fails `list`, `view` or
    `list_runs` either.** They say *the baseline could not be read*, and do not
    mark a run as the baseline. `log` still refuses on it: its reading needs the
    baseline's run, not only its key.
  - All four read through `suite_runs` (0.25.2), which already did this.
    **No run is opened that was not opened before**: every one of them already
    read every stored run in full. What is added is one read of the baseline,
    a single file, on `view`'s case page and on `log`. The case page never
    read it before, and `log` now reads it twice, because its reading needs
    the baseline's run and `suite_runs` keeps only its key.
- **Two added keys, and no `OUTPUT_VERSION` bump.** `refused`, a count, on
  `log --json` and on `list_runs`; `baseline_unreadable` on `list_runs`, so
  that `baseline_key: null` cannot read as *no baseline yet*. They are added
  keys, the rule `digline.wire.contract` has followed since version 1. Wherever
  either would have been non-zero, the response used to be an error.
- **`--run latest` did not change, on purpose.** It still refuses when such a
  file is in the store. A document that cannot be read has no `created_at` to
  trust, so nothing can say whether it was newer than the run `latest` would
  pick. Picking past it could compare or promote the wrong run without saying
  so.
- **`digline-mcp` needs this core.** `list_runs` passes the new arguments to
  `runs_json`. Its floor reads `>=0.25.2` until the cut, because a floor may not
  name a release that does not exist yet. The release that carries this raises
  it to its own number and ships `digline-mcp` beside it. A `digline-mcp`
  already published keeps working against this core: the three new arguments
  have defaults, and for a caller that predates them the defaults are true.

### Fixed — the suspension line parses whatever the case id and reason hold (#352)

- **`suspension_snippet` writes both strings through `repr`.** It used to
  escape backslashes and double quotes in the reason, and nothing in the case
  id. So a case id with a double quote, or a reason with a line break, gave a
  line that did not parse. #279 put the function on the API page so that
  nobody would copy that quoting by hand, and the original had the same
  defect. `digline view`'s `/suspend/<id>` serves the same line, so it is
  fixed there too.
  - **What you see changes**: the line now reads
    `Case(id='a', suspended='...')`, in single quotes, which is how `repr`
    writes a string. A formatter such as `ruff format` turns them into double
    quotes once the line is in your suite.

### Documented — the fields of a case's history, and of a listed run (#336)

- **`CaseHistory` and `CaseEntry` now have their fields on the API page.**
  `case_history` was documented in 0.25.2, and the page named one field of
  what it returns, `present`. A dataclass is its fields, so the rest were
  public without being on the page. They are named now: `case_id` and
  `entries`, then `run_key`, `created_at`, `environment`, `config_hash`,
  `git_commit`, `verdicts` and `suspended`.
  - **`run_key` is what ties a row to its run.** Without it on the page, a
    program had to call `case_history` once per run to know which run a row
    came from.
- **The four fields of `Run` a list of runs reads** are named beside
  `SuiteRuns`: `created_at`, `environment`, `results` and `aggregate`.
- **Nothing in the code moved.** Every field was already there, on classes
  `digline.report` and `digline.core` already export. `CaseHistory.scores` and
  `CaseHistory.assertion_names` stay off the page: each is computed from
  `verdicts`, and a program that has `verdicts` does not need either.

### Documented — three names a program outside digline already used (#279, #322, #347)

- **`run_to_json` and `run_from_json` are on the API page.** They are the
  only way between a projection and the file the software house commits:
  `project` returns a `Run`, `resolve_tokens` takes one, and the page named
  them only in an example's import. Reading the file with them is what keeps
  `projected` verified on the way back in.
  - **Text that is not JSON** raises `json.JSONDecodeError`, which is not in
    `REFUSALS`. The page says so where the function is described.
- **`suspension_snippet` is on the API page**, with its limit written beside
  it:
  - **On a projected document the line carries a token**, so it is usable as
    it stands only where the store is in clear.
  - `suspend_page` stays internal, because its navigation is `digline view`'s.
- **`Score`'s fields are on the API page**, as #336 did for a case's history:
  `name` and `score`, which every table of results reads, and `sample_means`.
  `Verdict.judged` is named beside them.
- **Nothing in the code moved.** Every name was already exported.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough in `RELEASING.md` ran on 2026-10-02, before the tag,**
  between about 09:17 and 09:25 UTC, in Safari on macOS, on `a453844`, in one
  browser engine. It was owed because the page that carries the promote form
  now reads its rows and its baseline through `suite_runs` (#314), and the
  store refuses a promotion it allowed before (#374). The launch key, the
  hand-over and the form did not change.
  - **Which digline ran:** `digline.__file__` resolved to the release
    checkout's `src/digline/`, and the promoted document says
    `digline_version` 0.26.0.
  - **The page read through `suite_runs` showed what was there:** three runs,
    the baseline on the oldest, and no line under the list, which is right
    for a store where nothing was left out.
  - **The promotion worked.** *Make baseline*, pressed on the newest row,
    moved the baseline to it. `git diff` on the committed baseline showed the
    move, with `promoted_at` in microseconds and `projected: false`.
  - **Four refusals, each a 403 with its own cause:**
    - no cookie, in a private window;
    - a cookie from an earlier start, after a restart;
    - an address already opened, reopened in a private window;
    - the button behind that address, with no cookie.

    The baseline did not move after any of the four.
  - **Not tried: #374's refusal, which is what is new in this release.** The
    store had no run with a run-level verdict in `error`, because the
    quickstart suite declares no aggregate. So no browser has seen `view`'s
    promote button refused on such a row. The refusal is the store's, and
    `tests/test_promotion_refusals.py` covers it. `ErroredRunError` is in
    `digline.host.REFUSALS`, which `view` catches whole and shows as a
    refusal, and that was read in the code, not seen in a browser.
  - **Not tried:** a second browser engine.

## digline-mcp 0.4.3 — 2026-10-02

Published by digline's `v0.26.0` tag, with the core.

- **`list_runs` reads through `suite_runs`**, so one run the store refuses is
  left out and counted instead of failing the tool for every run beside it
  (#314). The response carries the two keys the core added: `refused`, the
  count of runs the store would not read, and `baseline_unreadable`, so that
  `baseline_key: null` cannot read as a suite with no baseline. Its `note`
  names what was left out.
- **The floor is `digline>=0.26.0`.** `list_runs` passes `note`, `refused` and
  `baseline_unreadable` to `runs_json`, which first take them in 0.26.0, and
  against 0.25.2 or 0.25.3 the call raises `TypeError`. A floor may not name a
  release that does not exist yet, so it was raised at the cut.
- **0.4.2 keeps working against this core**, and is not broken by it: it
  never calls `suite_runs`, and `runs_json`'s three new arguments have
  defaults that are true for a caller written before them. What 0.4.2 does not
  have is the list that survives a refused run.

## 0.25.3 — 2026-10-01

digline **0.25.3**. The last two things a page served where the data is
needed from documented names. A projected list of runs no longer shows a file
name that names somebody (F-1 of the delta-pass over 0.25.2). And a program
can compute the exit code of a run, a first round included, with
`run_exit_code`: before this, the rule behind `digline report` and
`digline explain` existed only as two inline copies. Nothing to migrate, no
schema change, `OUTPUT_VERSION` unchanged, and nothing public removed.

**Two additions to the public surface, not one:** the function
`digline.wire.run_exit_code`, and the field `SuiteRuns.unnamed`. A dataclass is
its fields, so a field added to a public class is new surface as much as a new
name. This entry first counted only the name: a diff of the `__all__`s cannot
see a field. `RELEASING.md` now lists the fields of a listed dataclass as a
third kind of surface, with `tools/public_fields.py` to find them. Only the
core moves.

**The browser walkthrough was not owed.** Nothing in the launch key, the
hand-over or the promote form changed since 0.25.2: `src/digline/cli/` and
`src/digline/report/pages.py` are unchanged between `v0.25.2` and this tag.

### Fixed — a sentence that promised what `suite_runs` does not do

- **`docs/api.md` and the docstring of `suite_runs` said a run's key "crosses
  a projection as it is".** That is true only of a file digline named. A key
  is the stored file's name, and nothing checks it against the document, so a
  file named after a person keeps that name on a projected list. Both now say
  so. The behaviour is unchanged, and its repair is not ruled: this corrects
  the claim, not the code. Found by the delta-pass over 0.25.2.

### Fixed — a projected list no longer shows a file name that is not a run key

- **`suite_runs` with a minter shows a file name only where it names
  nothing.** A readable run is listed only if its file name is its
  `key_of(created_at, config_hash)`. A refused file is named only if its name
  has a run key's form. Anything else is counted in the new
  **`SuiteRuns.unnamed`** and named nowhere. Before this, a run filed as
  `rossi-mario-….json` was listed under that name, in clear, on a list where
  every other name was a token, and a hostile file name put raw control
  characters into `note()`. Found by the delta-pass over 0.25.2 (F-1).
- **A list in clear is unchanged.** It shows the file name, because that is
  what `read_run` needs.
- **The cause is not repaired here.** The store answers *what is a run's key*
  two ways, the file's name and `key_of`, and `--run latest` fails on a
  renamed newest run for the same reason. That is #332, and an ADR is owed.

### Added — the exit code, for a program (#318)

- **`digline.wire.run_exit_code(run)`** gives the exit code of a first round,
  with no baseline: `2` for a case that could not be judged or a calibration
  case outside its band, and `0` otherwise. It never gives `1`, because
  *worse* needs a reference.
  - **It was a rule written twice**, inline, behind `digline report` and
    `digline explain`. The two agreed only because neither had moved yet. Both
    now call this one function, and a test holds it to `exit_code`: for any
    run, it equals `exit_code` of the run compared with itself.
- **`digline.wire.exit_code(head)` is now on the API page**, beside it. It was
  exported, and the page said only that `digline.wire` holds *"the exit codes"*
  and that *"nothing but a front end needs"* it. That sentence is corrected: a
  program that has to say whether a run passes needs it too.
- **Nothing moves for the CLI or MCP.** Their codes are the same numbers,
  computed through the same function. No JSON key changes, and
  `OUTPUT_VERSION` does not move.

## 0.25.2 — 2026-10-01

digline **0.25.2**. A page served where the data is can now be built from
documented names. There is a projection of a run nobody promoted
(`project_served`, ADR 0038). There is a read that lists a suite's runs
(`suite_runs`), a history of one case across them (`case_history`), and the
document of a first round (`render_run_html`). A projected report now says in
its header that its names were replaced. Nothing to migrate, no schema change,
and no public name removed. Only the core moves, and every plugin stays at the
version the index serves.

**A patch and not a minor, by the rule in `RELEASING.md`:** nothing that worked
on 0.25.1 stops working. The entry was first opened as 0.26.0 with no reason
recorded. Whether a capability opened where it was refused before should move
the minor is an open question there, not ruled by this release.

**The browser walkthrough was not owed.** Nothing in the launch key, the
hand-over or the promote form changed since 0.25.1: `src/digline/cli/` and
`src/digline/report/pages.py` are unchanged between `v0.25.1` and this tag.

### Added — a projection for a page (ADR 0038)

- **`digline.core.project_served(run, mint)`** projects a run for a page
  served at the data owner's side, **promoted or not**. ADR 0038 §1 narrowed
  ADR 0034 §2's refusal to the committed file, and this is the way in that
  record required.
  - It is `project` without the two refusals that belong to the reference.
    A run nobody promoted is projected, and recorded answers become withheld
    placeholders, so their count crosses, as every number crosses a projection
    today. Promotion's refusals are not applied.
  - Everything else `project` refuses, it refuses: a run already projected, a
    target-side identity, a readable `assertion_id`, a minter that answers
    wrong.
  - **`project` is now those two refusals in front of `project_served`**, so
    for a reference both give the same document, and a test holds that.
  - **Both renderers read a projected document**, in both locales:
    `render_run_html` and `render_html` show tokens and no name. Nothing had
    measured that before, and now tests hold it.
- **`NotAReferenceError`**, from `read_baseline`, and in `host.REFUSALS`. A
  projected baseline with no `promoted_at`, or with answers, is a served
  projection standing where a reference belongs, and comparing against it
  would hold a run against a document nobody approved. A baseline in clear
  without a stamp is read as before.

### Added — a documented read that lists a suite's runs (#276)

- **`digline.host.suite_runs(store, tenant, suite, *, mint)`** returns every
  readable run of a suite with its key, and the key of its baseline, as a
  **`SuiteRuns`**. That is the list `digline view` opens on, for a program that
  shows it elsewhere. Until now nothing on the API page listed runs, and the
  baseline's key could only be spelt by hand.
  - **`mint` is mandatory.** `None` lists in clear. A minter lists projected,
    with every run through `project_served` and one check on the minter across
    the whole list, so one name is one token on every row.
  - **One unreadable run is left out and named**, and the others are listed.
    A run that cannot be projected is never shown in clear. A baseline that
    cannot be read is said to be unreadable, not reported as absent.
  - **The four callers that build this list by hand do not use it yet**, and
    still fail the whole list on one run the store refuses. That is #314.

### Added — one case across runs, documented (#278)

- **`digline.report.case_history`, `CaseHistory` and `CaseEntry`** are now on
  the API page. They were exported and undocumented, so they were internal by
  the page's own rule. Their input is `suite_runs(...).runs`.
- **It refuses, as `DifferentRegimesError`**, runs of which some are projected
  and some are not, and **projected runs asked for a case id that is not a
  token**. Until now the second returned a history in which the case was
  absent from every run, a wrong answer with no error. Runs in clear with an id
  that looks like a token are not refused, because a case id is free text.
- **The history covers only the runs it was given.** Its docstring and the API
  page now say that whoever shows it shows `SuiteRuns.note()` beside it.
  `digline view`'s case screen still drops that note, which is #314.

### Added — the first round, documented (#277)

- **`digline.report.render_run_html(run, *, locale)`** is now on the API
  page. It renders one run on its own, which is what `digline report` writes
  when the suite has no baseline yet. A program outside digline had a
  documented `None` from `read_baseline`, and no documented way to render the
  run behind it.
  - A test holds the documented chain to the document `digline report`
    writes, in both locales, and a projected first round to naming nothing.
  - **What a program cannot do yet** is compute the first round's exit code:
    the names it comes from are not public. That is #318.

### Fixed — a projected document says that its names were replaced (#313)

- **The header of both reports reads `projected` as well as `redacted`.**
  Until now a projected page said only *"produced from redacted data"*, which
  is true of a document in clear too, and the 22-character strings on it were
  explained nowhere.
  - A projected document now carries a second line, **beside** the redacted
    one, in both locales: its names stand replaced by strings, numbers,
    outcomes and dates are as measured, and the names are kept by the data
    owner, who is the one to ask.
  - It does not say that one name is one string across documents. That holds
    only while the data owner keeps one table, and nothing checks it.
- **Still open:** a configuration parameter withheld at the perimeter shows a
  string and *not included*, even when it is one of digline's own words. That
  touches fixed decision 9, and it is #323.

## pytest-digline 0.2.1 — 2026-10-01

Published by its own tag, `pytest-digline-v0.2.1`. The core does not move.

### Fixed — a refusal from digline is a usage error, not a crash

- **Every refusal in `digline.host.REFUSALS` now stops the session as
  pytest's usage error, exit 4**, the way a missing baseline always did. The
  plugin translated `UsageError` alone, so every other refusal reached pytest
  as `INTERNALERROR` and exit **3**, which reads as a crash of pytest or of
  this plugin. That covers a document the store refuses, a comparison across
  tenants, and a comparison across the projection. Two were measured:
  0.25.1's `DifferentRegimesError`, with a projected baseline, and 0.25.0's
  `UnidentifiedVerdictError`, with a baseline whose verdict carries an empty
  `assertion_id`. The message names the class, as `digline compare` does:
  *digline: DifferentRegimesError: …*. Found by the delta-pass over 0.25.1.
- **The floor moves to `digline>=0.20.0`**, where `digline.host.REFUSALS`
  arrived. `tests/test_plugin_floors.py` computes it from the imports and
  refuses `>=0.19.0`.
- **Rides along: a change that alters nothing that runs.** `plugin.py` has
  imported `ResultStore` under `TYPE_CHECKING`, and annotated one private
  function with it, since `1653ce6`. The module has `from __future__ import
  annotations`, so 0.2.0 on PyPI and this tree behaved the same. It was
  carried in `RELEASING.md`'s list until this real release.

## 0.25.1 — 2026-09-30

digline **0.25.1**. Repairs, and no new surface. Six come from the delta-pass
over 0.25.0: its five findings on the projection, and the tenant's refusal
beside them. Three are live defects that did not need a projection to hit:
`--run latest` moved to an older run without a note, a library caller
following `execute()`'s docstring could stamp two runs with one key, and `log`
asserted a history that did not happen. Nothing to migrate. **One name is removed:**
`digline.store.utc_now_iso`, which the API reference never listed. Import it
from `digline.host`, as the reference always said.

```sh
uv add --upgrade digline
```

### Fixed — `latest` says when a newer run is on record and not read (#286)

- **`--run latest` used to fall back to an older run without a word** when the
  newest run's file was gone. `promote --run latest` and `register --run latest`
  then acted on a run nobody may have read, and the printed key was the only
  sign. Now the note on stderr says so wherever this store's committed
  artifacts remember a run newer than the one picked: *"the baseline was
  promoted from run …, newer than …, and that run was not read here"*, and the
  same sentence for a register line. A baseline or register that cannot be
  read is named in the note, and `latest` still resolves.
- **What it cannot see, and does not claim to.** A scan finds what is there,
  not what was. With no baseline and no register line newer than the pick,
  nothing in the store records that a newer run existed, and the note stays
  empty. **An empty note does not mean nothing is missing.** The one record
  that would know is the deletion ledger, which does not exist yet: ADR 0035
  proposes it, and keeps it off every read path (§10).
  `resolve_key`'s docstring says the same, for whoever wants to widen it.
- Over MCP nothing changes: the read tools already drop this note by design,
  and MCP has no tool that promotes or registers.

### Fixed — a comparison across the projection hid a regression (delta-pass over 0.25.0)

- **`compare()` refuses a pair in which one run is projected and the other is
  not**, as **`DifferentRegimesError`**, new in `digline.core` and in
  `host.REFUSALS`. The CLI exits 64 on it, as on two tenants. Across the
  regime, one side names its cases by token and the other by text, so every
  case read as `new` plus `missing`. A clear run with a real regression,
  compared with a projected reference, exited **0** with *Nothing got worse*.
  The same run against the clear reference exits 1, and still does. The store
  reached it too: nothing refuses promoting a projection (ADR 0034 §9 is not
  built), and a clear run then compared green against it.
- **Not closed: two projections minted from different tables.** Both declare
  `projected`, and nothing in a document says which table minted it, so a
  rebuilt table still turns a regression into `new` plus `missing`. That is an
  open question of ADR 0036, and a test holds it as an expected failure that
  turns red the day it is answered.

### Fixed — the resolver named every refusal, read two rows for one name, and asked twice

The first two are reached through a table whose rows disagree with each other:
edited by hand, or merged from two. A table the owning process wrote itself
does neither.

- **`IncoherentRowsError`**, new in `digline.core` and in `host.REFUSALS`.
  `resolve_tokens` checked each row on its own, then rebuilt the `Run`. When
  the rows passed one by one and not together, the `Run` refused them as a
  bare `ValueError`, which `REFUSALS` does not name. Examples are a judge
  identity that is not its `provider/model`, a perimeter key read back in
  clear, or an empty model. A caller catching `REFUSALS` got a traceback.
- **`DuplicateNameError`**, new in `digline.core` and in `host.REFUSALS`. Two
  tokens of one kind that resolve to the same text are refused. They used to
  be read, as a run with two cases of one id. It is the mirror of the refusal
  `project` already makes of one name given two tokens. Equal text in two
  kinds is still two names, and is read.
- **`resolve_tokens` asks the lookup once per token**, as its comment said.
  It asked once per place: 25 questions for 22 tokens on the test fixture, and
  the last answer won. (Delta-pass over 0.25.0, F-5)

### Fixed — one clock, and `execute()` names it (#285)

- **`execute()`'s docstring sent a library caller to a clock that lost runs.**
  It named `store.utc_now_iso()`, which truncated to the second. A run's key is
  built from `created_at`, so two runs of one suite stamped in the same second
  shared a key, and the second silently replaced the first. Measured: two runs
  2 ms apart, one file on disk. The docstring now names
  `digline.host.utc_now_iso()`, which keeps microseconds. The CLI, the MCP
  server and pytest-digline always used that one, so no run they wrote was
  affected.
- **`digline.store.utc_now_iso` is removed.** It was never in the public API
  (`docs/api.md` lists `utc_now_iso` under `digline.host` only), and nothing in
  this repository's plugins or examples imports it. If your code does, import
  it from `digline.host` instead: same name, microseconds kept. No reason for
  the truncation was found. It predates the collision, and no reader parses a
  stamp to the second.
- **`digline view` now stamps `promoted_at` with microseconds**, like
  `digline promote` always did. It was the one caller of the removed function.
- **`digline.host` is now the only layer that reads the clock, with no
  exception.** `store/` was allowed one for the removed function, and
  `tests/test_layering.py` no longer grants it.

### Fixed — the tenant's refusal has a name

- **`DifferentTenantsError`**, new in `digline.core` and in `host.REFUSALS`.
  `compare()` and `diff()` refused two tenants (fixed decision 8) with a bare
  `ValueError`, which `REFUSALS` does not name, so a front end translating
  refusals by name passed it on as a crash. It is still a `ValueError`, so a
  caller that caught the builtin keeps working. `DifferentRegimesError` had
  copied the refusal from one line above it in `compare()`, and had been given
  its own name when it was copied.

### Fixed — `log` said a model never changed when a run was missing (#287)

- **A missing run folded away, and the reading stated something false.**
  - With A, B, A and the B run's file gone, `log` showed one A span and no
    roll: the model never changed.
  - With the first B gone, B's first sighting moved to the next run.
  - At either end of the history a roll disappeared, with nothing on the other
    side to compare against.
  - No delete is needed for any of this: a clone with the runs gitignored, or
    one file removed by hand, is enough.
- **Now the reading names a missing run wherever the baseline or the register
  records it.** After the heading: *"N run(s) named by the baseline or the
  register were not read here: K before the first run read, M after the
  last."* On each span that encloses one, and under each roll whose window
  holds one, the count of those. `log --json` carries the same counts:
  `on_record_not_read` on the reading, and `unread_on_record` on each span and
  roll. Both are added keys, and `OUTPUT_VERSION` does not move. There is no
  new read: `log` already read both artifacts.
- **What it cannot see, and does not claim to.** A run neither the baseline nor
  the register names leaves no trace, and still folds away. An empty
  `on_record_not_read` does not mean nothing is missing. `silent_between`
  counts runs *read*, and its `0` never meant the window held no run: the
  docstrings and `docs/log.md` now say so.

### Fixed — a projected document let a name through seven fields (delta-pass over 0.25.0, F-4)

- **`Run.projected` now checks the form of every string it leaves in clear.**
  It refused a name in a case id or a verdict name, and accepted one in
  seven fields of digline's own vocabulary:
  - a verdict's `assertion_id`;
  - `config_hash`;
  - `digline_version`;
  - `rejudged_from`;
  - `created_at`, `promoted_at` and `resumed_at`.

  The name was read back and written out again. Each field is now checked for
  what digline writes there: a digest, a version, a run key or a time.
- **`project` itself carried one.** The `Assertion` protocol lets `identity`
  be any string, so a third-party assertion whose identity was readable text,
  `rossi-mario-account-check` in the test, crossed the projection in clear as
  its `assertion_id`. `project` now refuses that run as
  `ProjectionRefusedError`. The message says to derive the identity with
  `dataclass_identity`, as `AssertionBase` does. An assertion that is never
  projected is unaffected.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough in `RELEASING.md` ran on 2026-09-30, before the tag,** on
  `f5bd397`, in one browser engine. It was owed because `POST /promote`'s
  handler changed one line: it stamps `promoted_at` through
  `digline.host.utc_now_iso()`, which keeps microseconds, where it used the
  removed `digline.store.utc_now_iso()` (#285). The origin check, the cookie,
  the launch key and the form did not change.
  - **Which digline ran:** `digline.__file__` resolved to the release
    checkout's `src/digline/`, at 0.25.1.
  - **The promotion worked, and the line it was owed for is right.**
    *Make baseline*, pressed on the row that was not the baseline, moved the
    baseline to it. `git diff` on the committed baseline showed the move, with
    `promoted_at` at `2026-09-30T16:17:51.345982+00:00`: microseconds present.
    The document carries `projected: false`, at schema 18.
  - **What it proves, and what it does not.** The store was prepared with
    0.25.1, so the baseline it replaced had microseconds too, stamped by
    `digline promote`. There is no before and after on this page. It proves
    that the stamp `view` writes now is right, not that it changed.
  - **Four refusals, each with a different cause:**
    - no cookie;
    - a cookie from an earlier start;
    - a launch key from another start;
    - an address already opened.

    The baseline did not move after any of the four.
  - **Not tried:** a second browser engine.

## 0.25.0 — 2026-09-30

digline **0.25.0**. The projection: the reference a software house commits
when the end company keeps the store, with every name replaced by a token.
The resolver reads it back. Schema 18 comes with it, for one flag. Run
`digline migrate`. A third-party assertion that built its `Verdict` without
`assertion_id` must now pass one.

```sh
uv add --upgrade digline
digline migrate --suite suite.py
```

### Added — the projection (ADR 0034, ADR 0036)

- **`digline.core.project(run, mint)`** turns a promoted reference into a
  document that names nothing. It is called by the process that owns the name
  table, which is not digline's, and it is handed that process's minting
  function: `mint(kind, text)` returns the token for a name, minting one if
  there is none. digline never mints, stores or resolves a token.
  - **The order is part of what it is.** It redacts first, with no
    `Disclosure`, and only then replaces names. So the perimeter fields
    (`base_url`, `fingerprint`, and `resolved_model` at a named endpoint) are
    withheld while their keys are still text. The other order would carry them
    across under tokens, where no check can see them.
  - **What becomes a token**, by kind: case ids, verdict names and aggregate
    families, the group inside `family[group=…]` (still parseable), a
    calibration band's check, artifact paths and `pinned`, configuration keys
    (in `values` and `withheld`) and string values per side, and a judge's
    `provider/model` label. **`TokenKind`** names the ten kinds. Numbers stay
    as they are: ADR 0034 §4 has not decided them.
  - **What it refuses**, as `ProjectionRefusedError`, now in
    `host.REFUSALS`: a run already projected; a run that is not a promoted
    reference; a token without a token's form; one name given two tokens, or
    two names one token, within one call. Two of these are checks of what the
    document says, and the docstring says how far they reach: *not promoted*
    is read from `promoted_at` and the absence of answers, and a token is
    checked for its form.
- **`Run.projected`**, beside `redacted`, and verified rather than believed.
  A run that declares itself projected is refused if it is not redacted, if a
  case id, a verdict name, a group, a check, an artifact path or a
  configuration key or string value is not a token, if an artifact is not
  withheld, if it keeps run metadata, or if a verdict carries string
  metadata. The refusal of run metadata decides nothing about numbers:
  redaction with no `Disclosure` already removes every entry, so a projection
  never has any.
- **A projected configuration needs no `provider` or `model` in clear.** The
  two checks that read those keys by their text, the presence of both and
  the identity built from them, are relaxed together on a projected
  configuration, and nowhere else. The count check stays.

### Added — the resolver (ADR 0036 §3, §8)

- **`digline.core.resolve_tokens(run, lookup)`** reads a projected document
  back: each token is replaced by the text of its row, and the result is a
  `Run` with `projected` false and `redacted` still true. With every row
  present, it is the reference as redaction alone writes it, and a test holds
  the round trip. It is called by the process that owns the table, which
  hands it a **`Lookup`** (`Callable[[str], NameRow | None]`). **`NameRow`** is
  structural (`token`, `kind`, `text`), so the owner's own rows satisfy it
  with no import.
- **The projection and the resolver read one map** from place to kind, so the
  kind the resolver checks is the kind the projection wrote.
- **Five refusals**, all in `host.REFUSALS`:
  - `NothingResolvedError`: tokens are present and none resolves, which is
    the wrong table. A document with no token is read.
  - `WrongKindError`: a row of another kind than its place's.
  - `WrongRowError`: a row for another token, or something that is not a row.
  - `UnresolvedConfigError`: a configuration token with no row. A
    configuration resolves whole or not at all.
  - `NotProjectedError`: the run is not projected.

  A token of any other kind with no row stays in place.

### Changed — a verdict without an identity is refused (#263)

- **`Verdict.assertion_id` has no default, and an empty one is refused** with
  **`UnidentifiedVerdictError`**, new in `digline.core` and in
  `host.REFUSALS`. It used to default to the score's name. **A third-party
  assertion that builds its `Verdict` without `assertion_id` must now pass
  one**: its `identity`. One built on `AssertionBase` already does.
  - **A document carrying `"assertion_id": ""` is refused.** It used to be read
    with the name as its identity. On a projected document that put a verdict
    name's token in a field that crosses in clear. digline never writes `""`,
    so no document it wrote is affected, and nothing needs migrating.
  - **An assertion that omits it errors on its own line**, and the reason names
    the class. Before, its verdict was recorded as an unreconciled gap.
- **A guard on configuration keys read by their text in `digline.core`.** A
  projection turns those keys into tokens, so a check that reads one is blind
  on a projected document. A test lists every such read, with why it holds, and
  turns red on a new one. It proves that somebody looked, not that they were
  right.

### Changed — schema 18

- **`SCHEMA_VERSION` 17 → 18, with one passenger: `projected`.** Every
  document carries the key, like `redacted`. The step writes `false`, which is
  what every earlier document is. A 0.24.x reader refuses a schema-18 document,
  which is the point: it would otherwise read a projection as a document with
  names in it. A resume journal does not move.

### Not owed — the browser walkthrough

- **The walkthrough in `RELEASING.md` (ADR 0033 §8) was not owed for this
  release.** Nothing in the launch key, the hand-over or the promote form
  changed since 0.24.1, which ran it. The check was a diff between `v0.24.1`
  and this release's tree, not a recollection. Nothing under `cli/`,
  `report/` or `wire/` moved, and `host/promotion.py` is untouched. In
  `store/`, only `migrate.py` moved, for the step to 18. In `host/`, only
  `refusals.py` moved: `REFUSALS` gained seven classes, and `digline view`'s
  routes catch that tuple. None of the seven is newly raised on the promote
  path. Six belong to the projection and the resolver, which `view` does not
  call. The seventh, `UnidentifiedVerdictError`, refuses a stored verdict whose
  `assertion_id` is empty, which 0.24.1 read with the check's name. Only a
  document edited by hand carries one, and because the class is in the tuple,
  a promotion through the page refuses it by name.

## 0.24.1 — 2026-09-30

digline **0.24.1**. New surface for a program that drives digline, and one
function added to `digline.host`. Nothing that worked on 0.24.0 stops working,
and nothing to migrate.

### Added — reading and promoting from a program

A program that drives digline could build a store and could not read from it
or promote through it by any documented name (#256), nor catch digline's
refusals by the classification (#232). `docs/api.md` now names, in
*Reading and promoting from a program*:

- **`FileResultStore.read_run` and `read_baseline`**, with the refusals each
  raises. `scan_runs` stays internal: `resolve_key` already gives the newest
  run.
- **`digline.host.promote(store, loaded, key, *, target, replacing,
  promoted_at)`**, new. It computes the configuration hash from the suite and
  the target measured. `promote_baseline` took that hash as an argument, and
  the value in reach was the run's own, which passes every time. `promote` is
  what `digline promote` now calls. It refuses `latest`: resolve it with
  `resolve_key` first.
- **`Loaded`**, as an opaque value: what `load_suite` returns, passed back to
  `load_target` and `promote`. Its fields stay internal. `load_target` took it
  before it had a name on the page.
- **`REFUSALS`**, as a tuple to catch and not to extend. A class leaves it only
  with a changelog entry. `NOT_REFUSALS` stays internal.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough in `RELEASING.md` ran on 2026-09-30, before the tag,** on
  `c001f5c`, in one browser engine. It was owed because `POST /promote` now
  promotes through `promote_priced`, where it used to call `promote_baseline`
  directly. The hash and the `replacing` it passes are the same ones. The
  origin check, the cookie, the launch key and the form did not change.
  - **Which digline ran:** `digline.__file__` resolved to the release
    checkout's `src/digline/`, at 0.24.1.
  - **The promotion worked:** *Make baseline*, pressed on the row that was not
    the baseline, moved the baseline to it. This was the first time a real
    browser went through `host.promote`.
  - **Four refusals, each with a different cause and a different message.**
    - A private window with no cookie was refused with *carries no cookie from
      this server*.
    - After a restart, the old tab's cookie was refused as *not issued by this
      start … from an earlier start*.
    - The previous start's address, opened against the new server, was refused
      as *a launch key from another start*.
    - The new server's address, opened a second time, was refused as
      *already been opened*.

    The baseline did not move after any of the four.
  - **Read off the page, not off `git diff`.** The scratch store's `.digline/`
    was never committed, so `git status` showed it as `??` and the check step 3
    describes could not be run there. The setup in `RELEASING.md` now commits
    the baseline before step 3.
  - **Not tried:** a second browser engine, and the new refusal for `latest`,
    which the page never sends.

## 0.24.0 — 2026-09-30

digline **0.24.0**. One exit code moves, which is why this is a minor, and
one addition comes with it. Nothing to migrate.

- **The exit code.** A suite file whose import cannot be satisfied used to
  crash with a traceback, and Python's exit status for that is `1` — the value
  digline uses for *worse than the baseline*. It is now a refusal that names
  the module, and exits `64`, like every other usage error. The new value is
  the right one, and a pipeline that read `1` there reads something else now,
  which is what the rule makes a minor.
- **The addition is new surface, and on its own it would be a patch.**
  `FileResultStore.name_table_dir` and `NAME_TABLE_DIRNAME`, and a reserved
  `name-table/` directory in the tenant's layout. Nothing that worked on 0.23.0
  stops working.

### Added — the name table's directory

- **`FileResultStore.name_table_dir(tenant)`** returns
  `.digline/<tenant>/name-table/`, the directory ADR 0036 §2 reserves for the
  process that owns the name table. It is the documented way for a program
  outside digline to reach the tenant's directory. It checks the tenant and
  creates nothing. `NAME_TABLE_DIRNAME` is exported beside it.
- **A directory, not a file name**, so a table kept in SQLite has its
  `-journal`, `-wal` and `-shm` inside the reserved name too. digline writes
  nothing under it and reads nothing from it.
- **The generated `.gitignore` gains `*/name-table/`**, because the table is
  never committed. A `.gitignore` digline generated earlier is not rewritten:
  add the line by hand before the table is written.

### Fixed — a suite with a missing import reached an agent as five words

- **A suite file whose import cannot be satisfied is now a refusal that names
  the module.** The dotted form (`package.module`) always was one; the file
  form (`suite.py`) ran the file unguarded, so its `ModuleNotFoundError` was
  classified as nobody's refusal. The CLI printed a traceback, and the MCP
  server passed it on as *"Error executing tool list_runs"*, the same five
  words for every tool, with the module's name on stderr where no client reads
  it. That is the first thing a suite importing a provider plugin meets under
  `uvx digline-mcp`, where no plugin is installed.
- **Only an import.** Any other exception raised by a suite's own code is still
  the unexpected exception it was, because dressing a bug as a sentence hides
  it (ADR 0011 §10).

### Not owed — the browser walkthrough

- **The walkthrough in `RELEASING.md` (ADR 0033 §8) was not owed for this
  release.** Nothing in the launch key, the hand-over or the promote form
  changed since 0.22.0, which ran it, and 0.23.0 declared the same. The check
  was a diff between `v0.23.0` and this release's tree, not a recollection.
  Nothing under `cli/`, `report/` or `wire/` moved. In `store/`, the file store
  gained `name_table_dir`, its constant and one `.gitignore` line, and
  `promote_baseline` is untouched. In `host/`, only `loader.py` moved. It
  guards the suite's `exec` for a missing import, which fails before a server
  starts.

## 0.23.0 — 2026-09-29

digline **0.23.0**. One exit code moves, which is why this is a minor, and
one addition and one other fix come with it. Nothing to migrate.

- **The exit code is a minor although the new value is the right one.**
  `digline report --redacted` now exits `2` in the one case where its own
  document already said a pinned file moved. That is what the same report
  without `--redacted`, and `compare`, already gave for the same runs. Because
  the new value is correct, a pipeline that passed on 0.22.0 turns red on this
  release, and a build that passed going red is the reason the rule makes an
  exit-code change a minor.
- **The addition is new function, not a repair.** `digline view` now shows a
  run on its own before there is a baseline, where it answered 404. It
  replaces a refusal with content: nothing that worked on 0.22.0 stops working
  or changes meaning, and it adds one public name, `digline.report.run_page`.

### Added — `digline view` shows a run before there is a baseline

- **`/compare` with no baseline now serves the run on its own** instead of
  answering 404 *"this suite has no baseline yet"*. The page is
  `render_run_html` — what `digline report` has written in the same state since
  it stopped refusing — with the view's bar in front, and nothing else: take
  the bar away and it is byte for byte the report (`pages.run_page`, beside
  `compare_page`). On the run list, each row before the first promotion carries
  **`Open`** where it will later carry `Compare`.
- **Why, and it is not the 404.** Nothing linked to that 404 from the run list;
  the link was withheld on purpose. What the withheld link cost was the first
  promotion: the table carries aggregates only, so on day one `Make baseline`
  was pressed by somebody who had not seen one case. The view is where the
  first baseline is promoted from, and now it is also where the run behind it
  can be read.
- **The first promotion through the view is now tested end to end**: an empty
  store, one run, the flagged server, the row opened, and the form's own
  `replacing=none` posted. Every other promotion test started from a baseline
  already in place, so the one value only the first promotion sends had never
  reached the route.
- **What does not change:** against a baseline the page is the verdict, and
  against another run it is the diff, exactly as before. The view still serves
  the unredacted store.

### Fixed — an assertion could claim a refusal the driver never made

- **The driver now removes its own two markers from every verdict an
  assertion returns.** `misnamed` says the driver refused a verdict named
  otherwise than its assertion. `unreconciled` says a question went unanswered
  or was answered twice. Each names somebody as at fault, and each could be
  written by the assertion the driver is checking. On 0.22.0, an assertion that
  declined to score under its own name and set `misnamed: True` made the
  headline say it *"returned a verdict under a name that is not its
  assertion's, and it was refused … The assertion is at fault"*, about a
  misnaming that never happened. Nothing left the perimeter, and the exit code
  and the refusal to promote were the same either way. What was wrong was the
  blame. A marker anyone can write verifies nothing, so the barrier is now in
  the driver: `digline.core.unmarked` removes both keys (`DRIVER_MARKERS`)
  before the driver builds its own verdicts. The assertion's other metadata
  stays. (0.22.0 delta-pass, D-1)
  - **`unreconciled` is in the same repair on reading its code**, not on a
    measurement of a forged gap. The second 0.17.0 pass (F-6) had ruled that
    forgery harmless because it only makes a run less explicable. What that
    ruling did not weigh is that a gap sends a reader to look for a defect in
    the driver's bookkeeping.
  - **What does not change:** runs already written keep whatever their verdicts
    carry, and a resume reuses stored results as they are.

### Fixed — `report --redacted` exited 0 under a page that said a pinned file moved

- **The exit code of `digline report --redacted` now comes from the comparison
  the document is rendered from.** It used to come from a fresh `compare` over
  the redacted run. There, the digests are gone and a pinned file reads
  `unknown`, which ADR 0029 §8 keeps from moving the exit code. The page, by
  contrast, is rendered after the artifact outcomes are put back
  (`withhold_artifacts`, ADR 0029 §5). So with a pinned file that moved and a
  suite that does not disclose artifacts, the page said *"declared not to
  change"* while the process exited `0`. The same report without `--redacted`
  exited `2`. Each half had a test. The two together, through the command, had
  none, and now do.
- **What changes for a pipeline:** in exactly that case, `report --redacted`
  now exits `2`, like the unredacted report and like `compare`. Nothing else
  moves. `redact` keeps every other input the exit code reads: statuses,
  scores, canaries and calibration. A suite with `Disclosure(artifacts=True)`
  keeps its digests, so the two comparisons were already equal. A report with
  no baseline compares nothing, so it is unaffected.

### Not owed — the browser walkthrough

- **The walkthrough in `RELEASING.md` (ADR 0033 §8) was not owed for this
  release.** Nothing in the launch key, the hand-over or the promote form
  changed since 0.22.0, which ran it. The check was a diff between `v0.22.0` and
  this release's tree, not a recollection. `cli/view.py` moved in two places:
  a docstring, and the `GET /compare` branch that answered 404 without a
  baseline. `POST /promote`, the cookie and the key are untouched, and so is
  `store/`. On the run list, the promote form's markup is unchanged byte for
  byte. Before the first promotion an `Open` link now sits beside it in the
  same cell. That link is a `GET` to a page that carries no form.

## 0.22.0 — 2026-09-29

digline **0.22.0**. One refusal, which is why this is a minor: a verdict named
otherwise than its assertion now errors, and a suite with such an assertion
exits `2` where it exited `0`. No shipped assertion does this. New names in
`digline.core`, a new tally kind and an added key on the wire. And the readers
in `digline.host` are typed against the store protocol rather than the one
store that implements it. Nothing to migrate.

### Changed — a verdict named otherwise than its assertion is refused

- **A verdict now carries the name of the assertion that produced it, or it is
  refused** ([ADR 0027](docs/adr/0027-the-run-reconciles.md) §6, amended). A
  verdict's name crosses into every document, redacted ones included. So a
  third-party assertion that named its verdict from the answer carried the
  answer out, past the redaction of the reason beside it. That is route 4 of
  [ADR 0034](docs/adr/0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §7. The driver now compares every verdict with the name its assertion
  declared before the first case. It checks every sample and every judgement,
  before either fold can out-vote one. A mismatch errors **that one check on
  that case**, under the declared name, and the case's other checks stand. The
  run exits `2` and cannot be promoted.

  **Which command exits `2`, corrected after publication (2026-09-29).** *"The
  run exits `2`"* named the wrong command, in the sentence the summary above
  gives as the reason this release is a minor. `digline run` exits `0` on a run
  holding misnamed verdicts. It is **`digline compare`** that exits `2`, and
  `digline promote` that refuses the run. Measured on 0.22.0 with an assertion
  that renames its verdict from the answer: `run` `0`, `compare` `2`, `promote`
  refused with `ErroredRunError`. The minor still stands, because `compare`'s
  exit code is the one that moved. The `0` it replaced is this entry's claim
  about 0.21.2 and was not re-measured. (0.22.0 delta-pass, D-2)
- **The refusal is marked, so a redacted reader can see it.**
  `Score.metadata["misnamed"] = True` survives `redact()`, which the reason
  does not. Without the marker, a redacted document would show an assertion
  that raised. The headline gains a clause, placed directly before the one
  about cases that could not be judged. `explain` gains a tally kind,
  `misnamed`. `compare --json` gains `misnamed` on its headline. These are
  added keys: no `OUTPUT_VERSION` bump and no schema bump. `digline.core`
  exports `misnamed`, `misnamed_verdict`, `misnamings` and `MISNAMED`.
- **What changes for a suite that ran green.** Nothing, unless one of its
  assertions is third-party and names its verdicts otherwise than itself. No
  shipped assertion does. A suite that has one now exits `2` where it exited
  `0`, and every case of that check counts as could-not-be-judged. Before,
  those cases were counted under the other name. That tolerance, ADR 0027
  §6's, is what is withdrawn.
- **What it does not close.** An assertion *declared* with a name taken from
  client data matches its own verdicts, and passes. Runs and baselines already
  written keep their names. So do results reused by a resume and aggregate
  verdicts. An inner assertion under `Repeated` is renamed to `Repeated`'s own
  name before the check sees it.

### Changed — the readers take the protocol, not the file store

- **The readers in `digline.host` take any `ResultStore`.** `resolve_key`,
  `read_run`, `need_baseline` and `explained` were typed against
  `FileResultStore` and now against the protocol, as are the CLI's own
  resolution and `digline view`'s server. A caller passing a `FileResultStore`
  changes nothing. `history` is not among them yet: it reads the register, which
  is not on the protocol, and its signature changes with that. A store in memory
  under `tests/` is passed at every retyped site, which is what goes red if one
  narrows back — **it is not a second backend**, and it does not show that the
  protocol's five methods are enough for one.

### CI only

- **Every example lock now has to install before a pull request can merge.**
  `gates` gains a last step that runs `uv sync --locked` in each example that
  carries a `uv.lock`, found by the glob rather than from a list. Until now no
  pull request read those locks, so a dependabot bump to one was first
  installed by the post-release check of the release it rode in. It installs
  and runs nothing: a break between an example's code and the versions its lock
  pins is still green, and the step's comment in `ci.yml` says what else it does
  not prove. Nothing a user installs changed.

### Seen working in a browser — the walkthrough, owed and run

- **The walkthrough in `RELEASING.md` ran on 2026-09-29, before the tag,** on
  `3fb7233` in one browser engine. It was owed for a reason 0.21.2 missed: that
  release rewrote how `POST /promote` reads its body and put a 30-second
  timeout on every connection, and no browser had been through either (see
  0.21.2's corrected line below). A first attempt crossed its steps, so the
  store was reset and the run started again from scratch.
  - **Which digline ran:** `digline.__file__` resolved to the release
    checkout's `src/digline/__init__.py`, and `digline --version` said 0.22.0.
  - **The promotion worked:** *Make baseline* moved the baseline, and
    `git diff` showed the move. This was the first time a real browser went
    through the new body reader.
  - **Four refusals, each with a different cause and a different message, none
    of which claims another's cause.**
    - A private window with no cookie was refused with *carries no cookie from
      this server*.
    - After a restart, the old tab's cookie was refused as *not issued by this
      start of digline view: it is from an earlier start*.
    - The previous start's address, opened against the new server, was refused
      as *carries a launch key from another start*.
    - The new server's address, opened a second time, was refused as
      *already been opened*. This is GHSA-cf5q-xj23-cr2q's fix seen in a
      browser.

    After each of the four the baseline did not move, and `git diff` showed
    nothing new until a legitimate promotion from a window that had just done
    the hand-over.
  - **Beyond the steps:** the page was left idle for ten minutes, then *Make
    baseline* was pressed. It worked, with nothing visible. The timeout did not
    enter into it. The server speaks HTTP/1.0 and closes each connection after
    its response, so nothing was left open for it to close. The press opened a
    new connection.
  - **Not tried:** a second browser engine, and the write side of the timeout
    (a slow reader of a large page).

### Not republished — a package whose text moved under the same version

- **`pytest-digline` 0.2.0's source moved and its version did not, and it
  rides its next real release.** `pytest_digline/plugin.py` now imports
  `ResultStore` under `TYPE_CHECKING` and annotates one private function with
  it where it said `FileResultStore`. The module has `from __future__ import
  annotations`, so nothing is evaluated at runtime: the 0.2.0 that PyPI serves
  and the 0.2.0 in this tree behave the same. The other four plugins match
  their served wheels file for file. Their `WHEEL` metadata alone differs
  (hatchling 1.32.3 against 1.32.4), and metadata rides a package's next
  release rather than earning one.

## 0.21.2 — 2026-09-28

digline **0.21.2**, with `digline-mcp` 0.4.2, which this tag carries because
the core's one removal breaks the server's published version. One fix found
by 0.21.1's own delta-pass in the code 0.21.1 added, and two changes to
surfaces a library caller can reach: two functions added to `digline.store`,
one method removed from `FileResultStore`. And a bound on what one connection
can cost `digline view`. Nothing to migrate.

### Added — the promotion conditions are callable on their own

- **`digline.store.refusals_for(run, expected_config_hash)`** returns every
  refusal a run's own document carries — a moved configuration, a replay, a run
  that does not reconcile, an errored verdict, a calibration case outside its
  band — in the order they are owed, and an empty tuple when it carries none.
  The conditions were a method body inside `FileResultStore.promote_baseline`,
  so the only way to ask *could this be promoted?* was to try. Now anybody
  holding the document gets the same answer, including a second store: nothing
  restates them.
- **`digline.store.refusal_for_a_moved_baseline(...)`** writes the eighth
  condition's sentence. It is **not** in the tuple above, and the asymmetry is
  deliberate: that condition asks whether the baseline present *now* is still
  the one the run was compared against, which is a question about the store at
  this instant. Each backend reads the baseline inside whatever makes its write
  atomic — a lock, a transaction — and a single function taking the answer as a
  parameter would have looked like a complete check while reporting a fact one
  instant old ([ADR 0031](docs/adr/0031-the-reference-promote-replaces.md),
  *Not decided here*).
- **Nothing a person does changes.** Same conditions, same order, same
  sentences, same refusal raised first. What changed is that `promote_baseline`
  is now three gestures a second backend can follow — read, ask, write — and
  that `ResultStore` says which of the eight it must write for itself.
  `tests/test_promotion_conditions.py` fails if a store in this repository
  promotes without reaching the eighth.

### Changed — the key a run is known by is the document's, not the store's

- **`FileResultStore.key_for` is gone; call `digline.core.key_of` instead.** It
  was a `@staticmethod` that only ever returned
  `key_of(run.created_at, run.config_hash)`, and the wire and the report — which
  import nothing but the core — already called `key_of` directly. Ten callers in
  `digline` and its plugins went through the store for the same answer. A caller
  outside digline doing the same replaces `store.key_for(run)` with
  `key_of(run.created_at, run.config_hash)`; nothing else changes, and the string
  is identical. `key_of` has been the rule since 0.20.0.
  **One such caller was already published: `digline-mcp` 0.4.1**, which this
  release breaks and which `digline-mcp` 0.4.2, below, repairs. The removal is
  a patch under this project's own rule — `digline.store` is not one of the four
  modules whose public names make a minor — and the rule did not ask whether
  anything downstream already called the name.
- **`ResultStore.write_run` now states the invariant that makes it safe to
  call.** `write_run(run).key == key_of(run.created_at, run.config_hash)` —
  the backend chooses where a run is filed and not what it is named. Nothing
  checks it, so it is written where a second implementer will read it, and a
  test pins it for the one store that exists.

  Why now, and it is not a tidy-up: the readers are typed against
  `FileResultStore` rather than the protocol, and a method the protocol does not
  have is one of the three things stopping that. This removes the one of the
  three with a question in it — does the key rule belong to the store or to the
  document — and answers it: to the document, because a baseline has no `RunRef`
  at all and its own claim is the only key it has.

### Fixed — the object that holds the launch key printed it

- **`digline view --allow-promote` no longer keeps its two secrets in a
  printable form.** 0.21.1 moved the launch key and the session it is traded
  for into a small object. That object's default text form, the one an
  exception log or a `%r` shows, printed both of them. Nothing in
  digline prints it, so no release exposed either secret this way. But the
  first debug line anybody added would have. The launch key had no such
  exposure before 0.21.1, when it was a plain string: the fix for
  [GHSA-cf5q-xj23-cr2q](https://github.com/digline/digline/security/advisories/GHSA-cf5q-xj23-cr2q)
  closed a defect and opened this smaller one in the same change. Both fields
  are now left out of that form, and a test fails if either comes back. No
  advisory: it was never reachable.
  **What this does not cover, corrected after publication:** a **debugger** was
  named in that list and only half belongs there. It shows the repr, which no
  longer carries them — and, when the object is expanded, the attributes, which
  still do: `vars(launch)` returns `key` and `session` with their values, because
  `repr=False` touches the repr and nothing else and `Launch` has no `__slots__`.
  The fix is what its own next sentence says — *that form* — and nothing wider.
  (0.21.1 delta-pass, D-1; the debugger clause corrected by 0.21.2's own pass)
  - **The browser walkthrough (ADR 0033 §8) was not owed for this release.**
    The launch key, the hand-over and the promote form have not changed since
    0.21.1, the last release that ran it. This fix changes only the object's
    `repr`. The move under *Changed* is about the run key, which is another key.
    *Corrected 2026-09-29: this was incomplete.* The ruling looked at the
    `repr` and at the run key, and not at the fix just below: that fix rewrote
    how `POST /promote` reads its body (a 4 KiB cap, and a `400`, `413` or
    `408` where a body used to be read unbounded), and it put a 30-second
    timeout on every connection, including the page load and the hand-over.
    That is the promote form's own request, so the walkthrough was owed, and
    0.21.2 shipped without it. 0.22.0's walkthrough covers it.

### Fixed — one connection could hold a `digline view` thread for ever

- **`POST /promote` read whatever length the request declared, with no
  ceiling, and no connection ever timed out.** `ThreadingHTTPServer` gives
  every connection a thread. A caller that declared a gigabyte, or sent half a
  request and went quiet, kept its thread for as long as it liked, and each
  such caller added one more. The form is now read only when it declares at
  most 4096 bytes. Above that the answer is `413`, before a byte is read. A
  `Content-Length` that is not a count is a `400`, where it used to close the
  connection with a traceback on the server. So is a body that ends short of
  what it declared. Every connection now has 30 seconds to send its request
  and to take its answer: a body that stops arriving gets a `408`, and headers
  that stop arriving are dropped.
- **Not the transport.** `view` still serves plain HTTP on loopback. Whether a
  `view` served beyond the developer's machine must refuse plaintext is an
  open question, and this does not answer it.

## digline-mcp 0.4.2 — 2026-09-28

Published by digline's `v0.21.2` tag, with the core.

**Upgrade if you use this server. `digline-mcp` 0.4.1 is broken against
digline 0.21.2 and every later core.** 0.4.1 calls
`FileResultStore.key_for`, which 0.21.2 removes, in two of its eight tools:
`list_runs`, which reports the baseline's key beside the listing, and the
tool that returns the baseline document. Against a 0.21.2 core both raise
`AttributeError`. Its floor is `digline>=0.20.0`, which permits 0.21.2, so
nothing refuses the pair at install time — the failure arrives when the tool
is called. 0.4.2 calls `digline.core.key_of` instead and is the same server
otherwise: the same eight tools, the same read-only hints, the same text, and
still no way to promote a baseline.

0.4.1 stays on the index. With 0.4.2 there, `pip` takes 0.4.2; 0.4.1 is
reached only by pinning it, and this entry is what says why not to.

**The floor stays at `digline>=0.20.0`.** `key_of` has been in `digline.core`
since 0.20.0, so the replacement needs nothing newer, and raising the floor
would refuse cores this server works against. A floor cannot express the
constraint that actually bit here — it bounds the core from below, and what
0.4.1 needed was a bound from above, written before anybody knew it was owed.

This is the second release in a row where this package's shipped files moved
under a version the index already served, and the first where the result was
a break rather than stale text. `tools/tag_names.py` cannot see it — it asks
which *versions* the index lacks — and it exited 0 on this tree naming
`digline 0.21.2` alone. It was caught by RELEASING.md's *Not built: a package
whose text moved under a version the index serves*, whose check is a person
until the wheel comparison it proposes is built.

## 0.21.1 — 2026-09-27

digline **0.21.1**, a security release. **Upgrade before relying on `digline
view --allow-promote`.** On 0.21.0, the address that command prints could be
read back from the browser's history and used to promote by any process of the
same user, for as long as the server ran. That is the one caller the key exists
to refuse.

```sh
uv add --upgrade digline
```

### Security — the launch key worked more than once ([GHSA-cf5q-xj23-cr2q](https://github.com/digline/digline/security/advisories/GHSA-cf5q-xj23-cr2q), Medium)

- **The address `digline view --allow-promote` prints now works once.** In
  0.21.0 the key in that address was valid for the server's whole life, and the
  cookie a browser got for it *was* the key. A browser writes the pages it
  opened into its history file.
  - **Measured** with Chromium: the address was written, key included, into
    `History` (a plaintext SQLite file) and into the session files, when the
    browser exited.
  - A separate process, given nothing but that profile directory, read the
    address, opened it, and POSTed `/promote` with no `Origin`. The baseline
    moved.

  The mechanism exists for an agent on the same machine. That is exactly the
  caller it failed against, which is why this is an advisory and not a
  footnote: *"it is the same user"* is the case the key was built for, not a
  reason it does not matter.
  ([ADR 0033 §11](docs/adr/0033-the-server-that-promotes-for-one-browser.md),
  amended 2026-09-27)
  - **The key is spent on its first hand-over, and that works because of when
    the address reaches disk.** The same measurement found the key **not on
    disk at any point in the first 60 seconds** the browser ran; it was written
    at exit. The hand-over happens the moment the address is opened, so by the
    time a file holds the key, the key opens nothing.
  - **The cookie now carries a second secret, minted at the hand-over, and
    that is the other half of the fix, not a detail of it.** The defect had two
    halves: the key was reusable, and the cookie *was* the key. Spending the key
    closes only the first. A spent key read out of the history would still have
    promoted, one request shorter: skip the address and send it as the cookie.
  - **The spend happens under a lock**, so two openings of one address cannot
    both win.
  - **The 0.21.0 entry below is corrected in place.** Its sentence that the
    server *"promotes only from the browser that opens the address"* was false
    as published, and so was *"never written"*. A reader of that entry would
    have taken the browser for the wall.
  - **What breaks:** the printed address opened a second time, in any browser,
    is refused with a 403 saying *it has already been opened*. A second
    browser, or the right one after opening the address in the wrong one,
    needs a restart and the new address. The startup line now says *for the
    first browser that opens this address*.
  - **Still not covered, and ADR 0033 §5 says why:** reading the server's
    memory, or the browser's encrypted cookie store, is an attack on the user
    boundary. The cookie is also sent to every port on the same host, so a
    local server the person visits receives it (K-2 of the delta-pass).
  - **Seen refusing in a browser, before the tag.** A maintainer ran step 6 of
    the walkthrough in `RELEASING.md` between the merge of #153 and the tag.
    All three checks gave the expected refusal. The reopened address was
    refused. The button, pressed from a window that had no cookie from this
    server, was refused. `git diff` of the baselines was empty. *Recorded
    2026-09-28, after the release: until then this entry did not say it, and
    the exact date of the run is not known.*

### Fixed — a 403 that named the wrong cause

- **A promotion refused because of somebody else's cookie now says so, instead
  of telling you that you never opened the address.** The cookie was read with
  Python's `SimpleCookie`, which stops at the first value it cannot parse. A
  cookie another app on `127.0.0.1` had set, with a JSON value or a space in it,
  therefore hid digline's own cookie. The person who **had** opened the address
  was told the server promotes *"only from the browser that opened the
  address"*. That sentence asserted the one cause that was false, the same
  family as a control that answers the wrong question.
  - The header is now read pair by pair, and a pair that cannot be read is
    skipped.
  - The refusal now says what the request **carried**: *no cookie from this
    server*, or *a cookie this start did not issue*. It never says what the
    browser did, which the server cannot see.
  - **What breaks:** anything matching the old sentence.

### Fixed — an edited run document reached an agent as "Error executing tool"

- **A run document that fails a validator is now refused by a type every front
  end translates.** One stored run whose calibration band bound no verdict made
  `digline-mcp`'s `list_runs` answer *"Error executing tool list_runs"* with the
  reason on stderr. That is the defect class 0.20.0 closed for the store's
  refusals.
  - **Why the test that closed it did not catch this one.** The check that
    every refusal is classified walks the exception **classes digline defines**.
    This refusal was raised as Python's builtin `ValueError`, which digline does
    not define, so it was invisible to that test by construction. The CLI hid it
    too, because it maps any `ValueError` to exit 64, so on the command line it
    always looked handled.
  - **It was not one refusal.** `run_from_dict` already turned a `TypeError` or
    an `AttributeError` into `DocumentRefusedError`, and left `ValueError` out,
    because the CLI handled it. Every validator behind that call raises
    `ValueError`. An older one, a threshold outside `[0, 1]`, raised the same
    builtin type through the same call.
  - So the fix is at the boundary, not at the raise site. A bare `ValueError`
    raised while a document becomes a run is now `DocumentRefusedError`, with
    the validator's own sentence unchanged. A test asserts the type for both the
    new check and the old one, and fails with the boundary removed.
  - **Not fixed:** one such file still makes the whole suite's listing refuse,
    in `list`, in `view`'s run list and in `list_runs`. It fails closed, and
    each front end now says why, but it does not skip the file the way it skips
    one at an older schema.

## 0.21.0 — 2026-09-27

digline **0.21.0**. A calibration case now finds its verdict by identity, and
schema 17 comes with that. The migration can turn a stored green run red,
because the document had been saying something false about it. Read the first
section before you migrate. An HTTP suite can now also declare the
configuration it expects its application to report.

```sh
uv add --upgrade digline
digline migrate --suite suite.py
```

### Fixed — a calibration band that bound nothing read as one that held (schema 17)

- **A calibration case now finds its verdict by identity, not by name.** Until
  now a band found its verdict by comparing the check's declared name with the
  name on the verdict's score. A third-party check is free to name its `Score`
  something else. Then the band matched no verdict, and `scale_lost` returned
  nothing, the same answer it gives when every band held. So a run whose judge
  scored the calibration answer at an extreme **exited 0 and could be
  promoted**. That silently removed one of the three causes of exit 2 and
  promotion's fifth condition. You can reach it on 0.20.1 with no other change:
  the calibration case scored 1.0 against a band of 0.3–0.7, and the run exited
  0.
  ([ADR 0024 §4.7](docs/adr/0024-the-judge-as-an-instrument.md), amended
  2026-09-26)
  - **The band carries the `assertion_id` the suite resolved.** A run whose band
    matches none of its case's verdicts is **refused**, never read as held.
    digline cannot write one, so what meets the refusal is a document edited
    after it was written.
  - **`SCHEMA_VERSION` 16 → 17, with no other passenger.** Run `digline
    migrate`. The step takes the identity from the verdicts the calibration case
    already holds, never from the name. A file whose verdicts do not say which
    check the band is for is refused by name, and the others migrate.
  - **Migrating can turn a green run red.** If a stored run's band matched
    nothing under 16, its score is read after migrating, and **a run that exited
    0 can read as exit 2.** The migration does not change what happened; it
    corrects what the document said about it. That run's judge was already at
    an extreme when it ran. What changes is that its own record now says so.
  - **A baseline already promoted on such a run stays where it is.** The fifth
    condition is checked when a run is promoted, not afterwards. If a check of
    yours names its score otherwise than itself, re-read that suite's baseline
    after migrating: its calibration case can now read outside its band.
  - **A resume journal written by 0.20.x that holds a calibration case is
    refused**, and that run starts over. A journal is a work file and has no
    migration.

### Changed — an agent no longer runs `digline migrate` on its own

- **`migrate` is now a person's decision, and every agent-facing surface says
  so.** `AGENTS.md` §8, the shipped skill and the MCP playbook used to let an
  agent run it "for as long as every step is required to write nothing
  semantic". The 16 → 17 step above writes content, so the condition was met
  and the permission lapsed as it was written to. An agent now says the store
  needs migrating and proposes the command, and a person runs it or tells the
  agent to. The permission was never about `migrate`. It rested on a property
  of the steps, and that property is gone.
  ([ADR 0032 §4a](docs/adr/0032-the-second-path-to-an-absent-tool.md), amended
  2026-09-26)
  - **What enforces it is the wording.** Tests pin the sentence on all three
    surfaces and check that the old grant is gone. The Claude Code plugin's
    hook asks a person before `promote`, `register` and `view --allow-promote`,
    but not before `migrate`.
  - **The MCP playbook reaches PyPI as `digline-mcp` 0.4.1**, published by
    this tag. Its text changed after 0.4.0 was on the index, and the version
    had not, so an installed server still gave the old grant.

### Changed — the promoting `digline view` promotes for one browser

- **`digline view --allow-promote` now promotes only from the browser that
  opens the address it prints.** *Corrected in 0.21.1: this was false as
  published, and so was "never written" below.* The key worked more than once,
  and the browser writes the address it opens into its history file. A process
  that read that file could promote until the server stopped
  ([GHSA-cf5q-xj23-cr2q](https://github.com/digline/digline/security/advisories/GHSA-cf5q-xj23-cr2q)).
  0.21.1 spends the key on its first use. Before, once a person had started the flagged
  server, any process of the same user could move the baseline with one POST
  and no `Origin` header, the way `curl` sends one. That included an agent's
  shell, and the Claude Code plugin's hook never saw it, because nobody typed
  the flag in the agent's shell. The server now mints a launch key when it
  starts. The key is held in memory and never written, and the startup line
  prints it once, as `?launch=…` on the address. Opening that address trades
  it for an `HttpOnly`, `SameSite=Strict` cookie, and `POST /promote` without
  the cookie is refused with **403**.
  ([ADR 0033](docs/adr/0033-the-server-that-promotes-for-one-browser.md))
  - **There is nothing to configure**, on purpose: no `--token`, and no way to
    turn it off. A key that could be supplied would live where every process
    of the same user can read it. One that could be switched off would become
    the control nobody reads.
  - **What breaks:** a script that POSTs to a flagged server is refused.
    Scripts promote with `digline promote`. An open tab or a bookmark from an
    earlier start is refused with a sentence saying why, because each start
    has a new key. `localhost` and `127.0.0.1` are different hosts to a
    browser, so stay on the one the line printed.
  - **What does not change:** `digline view` without the flag still has no
    promote route at all, and still answers `404`. That is the same fact giving
    the other truthful answer: there nobody may promote, and here somebody may.
  - **Seen working in a browser on 2026-09-25, before the tag.** HTTP-level
    tests alone did not ship it. A maintainer ran the five steps in
    `RELEASING.md` against the unreleased code. They clicked the printed
    address, which loaded with the key gone from the address bar. They pressed
    *Make baseline*, and the baseline moved. **Both controls refused:** a
    private window on the bare address was answered 403, and so was the old
    tab after a restart, and in both cases the baseline did not move. The same
    walkthrough found that its steps did not say which digline to run. An
    example's own `.venv` resolves digline from PyPI, and a published
    `view --allow-promote` prints *promotion enabled* while testing nothing of
    this release. The steps now begin with that check.

### Added — an HTTP suite can declare the configuration it expects

- **`HttpTarget(expect_config=…)`, and `expect_config` in `[target]`, check
  what an application reports against what the suite declares.** Over HTTP the
  application writes every field of the configuration it reports, so the
  `provider` and `model` in a run were values nobody reviewed, and they cross a
  boundary in clear. Declare the ones you expect, and a reported value that
  contradicts the declaration **errors the case**, naming both values. The
  value in the record is then one a reviewer wrote in a file that went through
  a pull request, and the application's part is to agree with it. This is the
  gate half of [ADR 0030 §4](docs/adr/0030-the-configuration-an-application-reports.md),
  and only that half: see the last point.

  ```toml
  [target]
  type = "http"
  url = "http://localhost:8080/answer"
  output_path = "data"
  config_path = "config"
  expect_config = { provider = "gemini", model = "gemini-2.5-flash" }
  ```

  - **The keys you name are the keys checked.** Nothing is mandatory, and a
    key you leave out is not constrained. A key you name and the application
    never reports is a mismatch: absence is not agreement.
  - **Every answer is checked, not only the first**, and nothing earlier can
    check it: `preflight` sends a `HEAD`, and an HTTP target has no
    configuration until it has answered.
  - **Refused when the target is built**, because each would be a green run
    that reviewed nothing: `expect_config` without `config_path`, an empty
    `expect_config`, a key outside the configuration contract, and a value that
    is not a scalar or is an empty string.
  - **It stays outside `config_hash`.** Adding the key costs no re-promotion,
    and changing the declared model does not move the hash either
    ([ADR 0030 §7](docs/adr/0030-the-configuration-an-application-reports.md)).
  - **What is not built: the run does not record whether its configuration was
    reviewed.** §4 also rules that a suite which declares nothing has its
    configuration recorded as `unreviewed`. That field does not exist, and it
    is not in schema 17, which carries the calibration band alone. So a suite
    without `expect_config` is exactly where it was: its `provider` and `model`
    are the application's word, they travel in clear, and a reader of the run
    cannot tell it from one that declared. ADR 0030 §6 says what stays open
    until that field is written.

### Changed

- **CI: when the index disagrees with itself, the release now says which
  *snapshot*, not only which server.** That correction is the finding: the
  capture was specified around `X-Served-By`, and two different edge servers
  turns out to be the ordinary case — a pair of requests a tenth of a second
  apart, on a day nothing was wrong, was answered by two of them. So the field
  that decides is `X-PyPI-Last-Serial`, PyPI's own counter of a project's state,
  which says *older* rather than merely *different* and says it whichever server
  answered. Twice — v0.15.0 and v0.20.1 — the in-build wait printed `served
  digline==<version>` and `pip`, a second later in the same `RUN`, was handed a
  list ending at the previous version. The first cause was found and fixed: the
  two requests were reading two `Vary` variants of one URL. The second happened
  **after** that fix, which leaves one hypothesis, **per-server luck** — two
  cache servers of the same variant, one refreshed and one not — and no way to
  decide it after the fact. So both requests are now recorded. The wait prints an
  `index-capture` line for every request it makes, and `.github/await_index.py`
  is mounted a second time as `sitecustomize.py` on the `pip` command's own
  `PYTHONPATH`, where it prints the same line for each `/simple/` page `pip`
  resolves: the cache servers, the cache state, `X-PyPI-Last-Serial`, the `ETag`,
  and the time to the tenth of a second. One line shape for both, so a reading is
  a comparison of two lines. **It is always on**, because the observation that
  matters is the one *before* the failure and nothing knows a failure is coming
  when it is made; it costs 4 lines on a wait that finds the index ready and 33
  on `pip`'s side, with no extra request and no extra second. A local
  `docker build docker/` still waits for nothing and now also prints nothing.
  Nothing about `pip` changes: no proxy, no index URL, no headers, and its
  response body is never read — consuming that stream would break the install the
  capture is there to explain. How to read the two lines is in `RELEASING.md`,
  *The diagnostic, built* — named and not linked, because that file is not a
  site page and every other mention of it here is a bare code span for the same
  reason.

- **Tests: the rebinding guard on `view --allow-promote` is now told apart from
  the two refusals behind it.** Every refusal a promoting POST can meet is a
  403, so the test asserted a status that the origin check and the launch key
  also produce: with the `Host` check deleted, the rebound POST was still
  refused, by the origin check, and the POST test stayed green. It now asserts
  each refusal's sentence, and a request that differs only in `Host` and
  `Origin` is accepted, so a launch key that stopped matching cannot pass for a
  guard that held. No behaviour changed.

- **CI: a release is built only from a commit `main` contains.** `main` is
  protected — a pull request, and the two `gates` checks on the ref — and a tag
  was not: a tag pushed on an unmerged branch would have been built, uploaded,
  and would have spent its version number on code no gate had passed.
  `publish.yml` and `docker-publish.yml` now start with a job, *Is this commit
  on main?*, that asks `git merge-base --is-ancestor` of a fresh `origin/main`,
  and every job that builds or publishes waits for it. It does not refuse over
  a race: it fetches again before refusing, then asks GitHub which pull request
  carries the commit, and says one of three things — *not on main*; *head of
  open PR #N: merge it, then tag the merge commit or re-run*; *on merged PR #N
  but main does not show it yet: re-run*. A test reads both workflows and fails
  if a job that builds or publishes — recognised by what it does, so a job
  added later is covered too — does not wait for that check, or can run past
  its failure. A rebuild of the image by hand is held to the same rule: the
  commit it builds has to be on `main`. Nothing changes for a user of the
  packages. The rule a release follows, and the procedure for re-doing a tag
  now that release tags are protected, are in `RELEASING.md`.

### Fixed

- **`run`, `compare`, `list` and `promote` now name the tenant they acted
  on.** Until now not one line of their terminal output did. A suite copied
  from one customer to another keeps the first customer's `tenant=` line, and
  with both customers under one `--root` the copy's run was filed in the first
  customer's perimeter. It was then compared against that customer's reference
  (*"The suite is unchanged from the reference"*, exit 0) and promoted over it
  (exit 0). The only place the tenant appeared was the HTML report's header.
  ADR 0002 §1 says the tenant is a directory so that the filesystem enforces
  the separation. It does, but the filesystem cannot help when the string that
  names the directory is wrong, and nothing on the terminal showed that string.
  - **Where it goes: on the line each command is already read by, never on a
    line of its own.** A tenant on a line nobody reads is what the report
    header already was.
    - `run`: the tenant leads the stderr announcement read before anything is
      paid for (`digline: tenant 'acme' · 20 cases × 5 samples = 100 calls to
      the target`). stdout is still the key alone, so `KEY=$(digline run …)`
      is unchanged. The same sentence reaches `rejudge`, pytest-digline, and
      digline-mcp's refusal to start an unacknowledged run.
    - `compare`: the line under the verdict reads `tenant 'acme', against
      baseline <key>`. It uses a comma and not ` · `, because in `compare`'s
      output ` · ` separates the fields of a per-check line.
    - `promote`: `tenant 'acme' · support baseline set to <key>`, with the
      tenant read off the promoted run.
    - `list`: a line above the table, `tenant 'acme' · support`.
    - `log`: its first line gains the same prefix.
  - **What breaks:** anything matching those lines exactly. The key is still
    the last word of `promote`'s and `compare`'s lines. `compare --json` does
    not change. In `run --json`, the value of `sentence` gains the prefix
    because it is the same sentence; its `tenant` key was already there. No
    key is added or removed, so the shape is unchanged and `OUTPUT_VERSION`
    does not move. Its rule is about shape, and a reworded sentence is not a
    change of shape.
  - **What does not change:** `explain` and `diff` have no header line to
    extend. Both are read after a `compare` that now names the tenant.
  - **Why no line was believed missing:** `register` already printed
    `commit .digline/acme/register/…`. That is the tenant as a path segment,
    not a statement of it, and only on the command that writes the register.
    It is how somebody could believe this was already covered.

## digline-mcp 0.4.1 — 2026-09-27

Published by digline's `v0.21.0` tag, with the core.

A **patch**: the text an agent reads changed, and nothing else did. The
`list_runs` playbook no longer lets an agent run `digline migrate` on its own
initiative. It says to propose the command, and that a person runs it or tells
the agent to, because since schema 17 a migration can change what a stored run
says (ADR 0032 §4a, amended 2026-09-26). 0.4.0 shipped the old grant, and this
text reached `main` after 0.4.0 was on the index under the same number, so
without this version no install of the server would ever have carried it.

The floor stays at `digline>=0.20.0`: the server imports nothing new, and the
sentence is true against any core. The same eight tools, the same read-only
hints, and still no way to promote a baseline.

## 0.20.1 — 2026-09-25

digline **0.20.1**, the core alone, with the Claude Code plugin that moves with
it. It ships before 0.20.0 is announced, which is the ordering the delta-pass
exists for. Its three fixes are one pattern, recorded in ADR 0032 §8: **a
guard that keys on a name is defeated by another spelling of the same act.**
Two come from the delta-pass over 0.20.0. The third is ADR 0032 §4c's pair of
hook evasions, which that record said would ship with the plugin's next
release — and this is it. A patch: nothing a user relies on stops working.
The one narrowing is that `digline view`'s options must now be spelled in full.
That is the fix itself, and no other command changes. digline-mcp stays at
0.4.0.

### Fixed

- **An abbreviated `--allow-promote` started a promoting `digline view`, and
  the Claude Code plugin never asked.** argparse accepts any unambiguous prefix
  of an option, so `digline view --a`, `--allow` or `--allow-promot` all started
  the server that promotes. The plugin's hook recognises the flag by its whole
  word, so it stayed silent for every one of them. After that, a POST with no
  `Origin` header — the way `curl` sends one — promoted a baseline without
  anybody being asked. `digline view` now refuses abbreviated options, so the
  full word is the only spelling, and a test builds the real parser and tries
  every prefix of every flag the hook watches. **Only `view` changes:** `--loc`
  for `--locale` still works everywhere else. Every `view` option now has to be
  written in full: `--port`, not `--po`.
  - `promote --replacing` needed no change, and this says so rather than
    assuming it. `--rep` is accepted, but the check is on the key the store
    compares at write time, not on the flag's name. The option is mandatory, so
    no spelling can leave the key out. A test holds that too.
- **The plugin's hook now asks for `uv tool run digline promote`, `uv run
  python -m digline.cli promote` and `python -m digline.cli.main promote`.** It
  used to pass all three silently. ADR 0032 §4c found the first and the third,
  and closing them found the second. `uv tool run` is `uvx` spelled out, and the
  hook now recognises whatever `uv` runs by its own rules, not only by the word
  `digline`. The modules it accepts after `python -m` are held by a test to the
  modules that actually run: that list named `digline`, which cannot run, and
  missed `digline.cli.main`, which can. The hook's docstring and the plugin's
  README now state what the hook reads as a rule. Wrappers such as `env`,
  `time` or `sudo` in front of digline are still not read, and both say so.
- **The page that reports a promotion when the list of runs cannot be drawn
  wrote control characters raw.** It escaped with `html.escape`, which leaves
  C0, C1 and the bidi overrides alone. So a refusal quoting a committed
  baseline's `promoted_at` could reverse, with an RLO, the sentence that names
  which key was found. The page, and `view`'s plain error page with it, now go
  through the same escaping as every other page.
- Neither is an advisory: nothing crosses a boundary, and the default `view`
  still refuses to promote. What was defeated was the plugin's ask, which
  ADR 0032 calls friction and not a wall. Both were found by the delta-pass over
  0.20.0, before 0.20.0 was announced, and ADR 0032 §8 records the pattern they
  share with two earlier findings: **a guard that keys on a name is defeated by
  another spelling of the same act.**

## 0.20.0 — 2026-09-24

digline **0.20.0**, with **digline-mcp 0.4.0**. Both halves of this release
came from one reader, **kantorcodes1**, on the r/ClaudeCode thread about the
Claude Code plugin. They read `promote`'s code and found a lost update, then
classified what each command does and found a second way to promote that
digline's own guarantee said did not exist.

**A minor, checked against the rule rather than assumed.** Two things a user
relies on now work differently. `digline promote` requires `--replacing`, and
`digline view` no longer promotes unless it is started with `--allow-promote`.
A script that promoted, or a browser that did, stops with a sentence saying
what to add. No schema moves (`SCHEMA_VERSION` stays 16, `OUTPUT_VERSION`
stays 2), so no stored document needs `migrate` and no baseline needs promoting
again.

### Changed — `digline view` does not promote unless you say so

- **`digline view` now refuses promotion by default; `digline view
  --allow-promote` is the server that promotes.** The button a person clicked
  yesterday is gone until they pass the flag. This is a deliberate break, and
  it is here rather than in the list of fixes because it changes what an
  existing command does.
- **Why.** digline ships a guarantee, in `plugin.json`, `marketplace.json`,
  `README.md`, the MCP server's own tool descriptions and
  [ADR 0011](docs/adr/0011-the-mcp-server.md): this surface *cannot promote a
  baseline, because approval is a person's commit*. `digline view` served
  `POST /promote` — reachable with no browser, no `Origin` header and no
  credential of any kind, through a word none of the three defences watched.
  The three key on a command name; the act reached the store through a fourth.
  A baseline is an **approved reference**, and a rule about who decides is not
  satisfied by a surface that lets a non-person decide, whatever it is called.
- **The refusal is an absence, in both places a caller looks.** On the page no
  row carries a button — not a disabled one, not one that fails on click. On
  the wire `/promote` is not a route: a POST gets the `404 no such action` any
  unknown path gets, and deliberately not a `403`, which would say *you may
  not* and so imply a someone who may. Both come from one value, so the page
  and the dispatcher cannot drift apart.
- **How you find the flag.** The refusing server names it twice — in the
  startup line, and once in the page header beside the suite name. Once, not
  once per row: whether this server promotes is a fact about the server, and
  the per-run markers (`BASELINE`, `OLDER SUITE`, `N NOT JUDGED`) go on saying
  what they always said.
- **Upgrading.** Add `--allow-promote` where you promote from the browser.
  Nothing else changes: the store is untouched, `promote_baseline` and its
  refusals are unchanged, and a `.digline/` written before this release reads
  identically after it. `--allow-promote` is the server that existed before —
  this does not harden it, it stops being the default.
- **For library callers**, `report.runs_page` gains a mandatory
  `allow_promote: bool` keyword, and `cli.view.serve` an optional one
  defaulting to `False`. Mandatory on the page for the reason `config_hash` is:
  a default would answer, for a caller who never asked, a question the route
  answers differently.
- **The Claude Code plugin's hook** stays silent on `digline view` — it is a
  reading tool, and a hook that interrupts reading is one people learn to
  dismiss — and asks a person about `digline view --allow-promote`, which is
  not a smaller thing than `digline promote` but a larger one: the same
  decision, standing for every run in the store for as long as the server is
  up.
- **`digline migrate` is ruled at the same time**, because the sweep that found
  this found it too: the MCP playbook said *do not run it* and the shipped
  skill said *run it*, about a command that rewrites a committed baseline. The
  skill was right, and what ships is the condition rather than the verdict — an
  agent may run `migrate` for as long as every step is required to write
  nothing semantic; the day one has to change content, it becomes a decision
  and the answer flips.
- **Found by kantorcodes1**, by classifying what each digline command does to
  the world while writing a profile for HOL Guard — a reading that asks *is
  this a read or a write?*, which no per-surface review ever asks.
  [ADR 0032](docs/adr/0032-the-second-path-to-an-absent-tool.md) is the ruling.

### Changed — `promote` names the reference it replaces

- **`digline promote` now requires `--replacing KEY | none`, and refuses when
  the baseline moved after you compared.** Before this, `promote` rewrote the
  baseline without looking at the one it was replacing. Two people who
  compared two runs against one reference could both promote, and the second
  silently replaced the first's new reference with a run nobody had compared
  against it. Now the promotion names the reference it replaces: the key
  `compare` printed, or `none` for a suite's first baseline. If the baseline
  present is a different one, the promotion is refused with
  `BaselineMovedError`, which names both keys and says how to compare again.
  - **Where the key comes from.** `compare` prints `against baseline <key>`
    under its verdict. `compare --json` and the MCP `compare` tool gain
    `baseline_key`, an added key under `OUTPUT_VERSION` 2. The report header
    shows it as *Reference key*. The promote form in `digline view` carries
    the key of the baseline the page was drawn against.
  - **What it buys, and what it does not.** Replacing a reference that moved
    is never *silent*. It is still *possible*: the refusal names the key it
    found, and passing that key back without comparing again goes through.
    There is no force flag: to promote anyway, run the comparison again. It
    is offline and costs one command.
  - **For library callers**, `promote_baseline` gains a mandatory
    `expected_baseline: str | None` keyword. The key rule is now
    `digline.core.key_of`, which `FileResultStore.key_for` delegates to.
  - **Why it exists.** **kantorcodes1** read `promote`'s code after coming in
    from a post on r/ClaudeCode about the Claude Code plugin, which was about
    something else, and found the lost update.
    [ADR 0031](docs/adr/0031-the-reference-promote-replaces.md) is the ruling.
- **Upgrading.** Every `digline promote` needs the new flag. Use
  `--replacing none` where a suite has no baseline yet, and elsewhere use the
  key the comparison you read printed. A script that promoted blind now has to
  say what it replaces, and that is the point.

### Fixed

- **A promotion from `digline view` could write the baseline and then answer
  with a closed connection.** The page is drawn again after the write by
  re-reading every run in the store, and one unreadable run file anywhere made
  that read raise. The browser received nothing, and a promotion that had
  happened looked as if it had failed. The outcome is now said first: when
  the list cannot be drawn, the page still says *Baseline set to …* and adds
  why the list is missing.
- **Refusals that reached a person as a traceback now reach them as their
  sentence.** The route in `view` that writes caught six refusal types, named
  by hand. 0.19.2 added two that it never learned: `SuiteMismatchError` and
  `DocumentRefusedError`. A run file declaring another suite was accepted by
  0.19.1, correctly refused by the store from 0.19.2, and that refusal then
  arrived at the browser as a dropped connection. **So 0.19.2's fix introduced
  that one.** `digline view`, the CLI and `digline-mcp` now catch
  `digline.host.REFUSALS`, the classification of every refusal digline defines,
  and `tests/test_refusals.py` fails on any exception class that is not
  classified. The command line's last-resort handler was missing seven of
  them. Most are caught earlier by the command that raises them, but
  `UnknownModelError` was caught nowhere, so a model with no price printed a
  traceback. It now prints its sentence, and prints it as written rather than
  as `KeyError`'s quoted repr. It is not an advisory: nothing crosses a boundary,
  and the promotion that happens is the one the person asked for.
- **`digline-mcp` translates every refusal through that same classification**,
  so it needs a digline that has one. Its floor rises with this release.

## 0.19.2 — 2026-09-24

digline **0.19.2**, with **digline-mcp 0.3.0**. Seven findings from a pass over
the code that was already there — not over what a release added — and three of
them are published as advisories.

**A patch, checked against the rule rather than assumed.** `RELEASING.md` moves
the minor only when something a user relies on stops working as it did. These
are refusals of defects: a register that resolves inside the store still works,
a well-formed document still reads, and no schema, public name or CLI option
has moved. Four exception types are added, none removed. `digline-mcp` is the
exception and takes a **minor**, because its `digline>=` floor rose to 0.19.2
and a floor is a thing users rely on — a plugin claiming it is broken for
anyone still on 0.19.1. Install the core first; a floor may not name a release
the index does not serve.

### Security

Seven findings from a pass over digline's **standing** code on 2026-09-23 — not
a delta-pass. Sixteen delta-passes and five advisories had never reached any of
them, because a delta-pass looks at the delta by construction and every one of
these lived in code no release had touched. Three of the seven are published as
advisories; for the other four the line `SECURITY.md` draws is exposure, and it
is stated per entry rather than left to be inferred.

- **`digline register` could create and append to a file outside the store, on
  the write that creates the register** (advisory [GHSA-m9mw-rwqm-g38r](https://github.com/digline/digline/security/advisories/GHSA-m9mw-rwqm-g38r)). `append_register`
  reached its containment check only inside `if joined:`, where it had been
  called to read the last byte rather than to check anything, and `joined` needs
  the file to already exist; `read_register` returns early on the same
  `exists()`. Both guards hung off a predicate that follows a link, so a
  **dangling** symlink at `.digline/<tenant>/register/<suite>.jsonl` skipped
  both and the `O_CREAT` that follows created the file it named, anywhere the
  running user could write. The skip was exactly once per register, and that
  once is the ordinary first use. `register/` is committed by design, so the
  link travels in a pull request and the victim's action is reviewing it — **no
  contributor code runs.** Affected `>= 0.13.0`: there is no earlier version
  with the feature, and every version that has had it is affected.

- **`digline view` served the store, and promoted baselines, to any page that
  asked from a name it controlled** (advisory [GHSA-qjqq-hrq4-rfgh](https://github.com/digline/digline/security/advisories/GHSA-qjqq-hrq4-rfgh)). The origin check
  compared the request's `Origin` header against its own `Host` header — two
  values describing one request — so it established that a request was
  same-origin with itself, which every request is. A page served from a
  hostname its author controls that resolves to the loopback address is
  therefore same-origin with the server: one request read the whole unredacted
  store or moved the baseline. `Host` is now checked against the address the
  server actually bound to, on every route and not only the one that writes.
  Affected from **0.1.0**: the comparison is in the first commit of the project
  and was never different.

- **`digline migrate` wrote through a symlink committed in the store**
  (advisory [GHSA-3q9c-qq5w-ff5m](https://github.com/digline/digline/security/advisories/GHSA-3q9c-qq5w-ff5m)). Neither collector was containment-checked:
  `run_paths()` returned a glob where its sibling `scan_runs` guards the
  identical one, and the baseline path was appended behind nothing but an
  `exists()`. `migrate_file` ends in `write_text`, which follows a link. The
  route a pull request carries is `baselines/<suite>.json`, which is committed.
  A link under `runs/` is the same defect: `*/runs/` is gitignored, but an
  ignore rule keeps a path out of a plain `git add` only, and a link added with
  `git add -f` is committed and reaches every clone like any other file.
  Affected from **0.1.0**.

  *Corrected 2026-12-21.* The sentence above is corrected in place. It read
  *"a link under `runs/` is the same defect reached with local write access
  only, because `*/runs/` is gitignored."* A forced add commits a path the
  ignore rule names.

- **A malformed stored document exited 1, which means "worse".** `EXIT_WORSE`
  is the contract a CI job reads, and a crash exits 1 too, so a corrupt or
  hostile baseline was indistinguishable from a regression somebody should look
  at. `run_from_dict` now refuses anything that is not an object and re-raises
  any shape error as `DocumentRefusedError`, so the answer is exit 64 and a
  sentence; `migrate_file` does the same and lists the file as refused instead
  of ending the migration. **Not an advisory:** nothing is disclosed and no
  boundary moves — what was wrong was the verdict a reader drew from an exit
  code.

- **`promote` wrote the baseline of the suite the *document* named.** `read_run`
  validated the stored document's tenant and never its suite, and
  `promote_baseline` then wrote to the path that field chose: a run filed under
  `qa` declaring `"suite": "other"` overwrote another suite's committed
  baseline, exit 0, no output. Both readers now refuse a document whose suite
  differs from where it is filed. **Refused and never redirected, and the reason
  is the house rule and nothing else: digline does not repair documents.** (An
  argument that a redirect is unsafe because `read_baseline` would refuse what
  was just written is circular — before this fix `read_baseline` never looked at
  the suite.) **Not an advisory:** the tenant perimeter held throughout, so this
  misfiles within one tenant and crosses nothing.

- **Text that is never language is neutralised on every surface.**
  `report.visible()`, `core.json_visible()` and `report.escape()` now escape the
  bidi embeddings and overrides (U+202A–U+202E), the interlinear annotation
  characters (U+FFF9–U+FFFB) and the tag block (U+E0000–U+E007F), listed once in
  `core.NEVER_LANGUAGE`.

  The rest of `Cf` is deliberately untouched, and that is the fix rather than a
  caveat: U+200E/U+200F and U+061C set direction in Arabic and Hebrew, ZWNJ and
  ZWJ carry meaning in Indic scripts and hold emoji sequences together, and the
  isolates are what Unicode recommends instead of the overrides. Neutralising
  the category would corrupt a report rendered in a language this project
  exists to serve.

  `SECURITY.md` recorded this as open, on the argument that it *"is not a way
  in ... it changes what a human believes they are looking at"*. **That argument
  is withdrawn, not amended.** It holds for U+202E and never covered the tag
  block, which is invisible to every surface here and is an exact encoding of
  ASCII: the reader it addresses is an agent holding tools, on a surface
  `core/text.py` already declared untrusted. Measured: an invisible
  49-character instruction in a `case_id` survived `redact()` and reached all
  five surfaces, while a reviewer reading the committed baseline saw
  `capital-of-italy`.

  Not an advisory: no payload crosses a boundary and no file is read. What
  moved was an instruction, into the context of the one reader that acts on
  them.

- **The store's two refusals have types, so a boundary can tell them from a
  bug.** `_check_name` raised a bare `ValueError` and `read_run` a bare
  `FileNotFoundError`. `digline-mcp` translates the exceptions digline raises
  deliberately and lets everything else travel as a crash, so with no type to
  list, the two refusals an agent meets most often — an unsafe run key, and a
  run file that links out of the store — arrived as `Error executing tool
  get_run` with the reason on stderr where no client reads it. They are now
  `PathRefusedError` and `RunNotFoundError`, each subclassing what it already
  raised, so every existing handler is unchanged.

  Found by the standing-code security pass of 2026-09-23. Not an advisory:
  nothing was disclosed and no boundary moved — the refusal held, only its
  reason was lost.

  **And the half that is about the test.** The test guarding that path asserted
  `"exfiltrated" not in message`, which is true of the refusal and equally true
  of the crash string, a typo'd tool name and the empty string. It was green
  while the reason was being lost, so it could not fail for the reason it
  names. It now requires the sentence digline wrote.

## 0.19.1 — 2026-09-23

digline **0.19.1**, and on PyPI the core alone. An HTTP target can now report
what the agent called and what it spent, so an application in any language can
be measured the way a Python one is. And digline installs into Claude Code as a
plugin that ships the judgement layer: the `operating-digline` skill, and a
server that measures, reads and explains and cannot promote a baseline.

**A patch, checked against the rule rather than assumed.** `RELEASING.md` moves
the minor only when something a user relies on stops working as it did. Since
0.19.0 no schema, public name or CLI option has moved. Three optional
parameters and a plugin that did not exist before break nothing for anybody
already on 0.19.0, the same as 0.10.1, 0.12.1 and 0.13.3.

```sh
uv add --upgrade digline
```

### Added — an HTTP target can report its trajectory and its counts

`HttpTarget` takes `tools_path`, `tool_calls_path` and `usage_path`. Until now it
could read the answer and nothing else, so on a non-Python application
`tools_called` and `tool_called_with` **loaded from a TOML suite and then errored
on every case** — a check that cannot be answered rather than one that refuses,
which is the worse of the two. `Response.usage` was always `None`, so a run
against an application recorded no counts and no token totals.

All three reach a data suite with no change to the loader: the `[target]` table
is splatted and its allow-list is derived from the constructor's signature. A
typo is refused at load, by name.

**Declare `tool_calls_path` alone and the names are derived from it**, so the two
readings of one answer cannot disagree. Declare both and they must agree in the
same order, or the answer is refused rather than one reading chosen.

**The vocabularies are closed at this boundary**, not downstream: `status` is
mandatory on every call — `success`, `error` or `not_reported` — with no default,
because a tool that ran and failed must not be able to report as one that worked
by saying nothing. `usage_path` reads the counts by `Usage`'s own field names and
refuses any other key, and refuses a boolean or a fractional count, which keeps
F-1 of the 0.17.0 delta-pass unreachable: `Usage` accepts both, and an
application's JSON would have been the first path able to deliver one.

### Unchanged — and stated, because a reader will assume otherwise

**`resolved_model` stays closed over HTTP** (ADR 0005 §9, amended). And the
configuration an application reports is still not reviewed the way a suite is:
`model` travels in clear from it today. [ADR 0030](docs/adr/0030-the-configuration-an-application-reports.md)
rules what to do about that and **is accepted, not implemented** — these three
paths do not close it.

### Added — a Claude Code plugin, pinned to the release it describes

`claude plugin marketplace add digline/digline`, then `claude plugin install
digline@digline --scope project`, with `digline-mcp` in the project's `.venv`:
two lines plus one dependency. The dependency stays yours, because the server
imports your suite and its providers.

What it ships first is the judgement layer. The `operating-digline` skill had
reached nobody outside this repository, and now it loads in the repository that
uses digline. Beside it: the MCP server, which measures, reads and explains and
cannot promote a baseline, because approval is a person's commit; and a hook
that **asks** before `digline promote` and `digline register`, since both
commit a person's judgement. The hook is a preference, not a wall: the wall is
the reviewed diff under `.digline/<tenant>/`. It reads a command from its first
word, so a `grep` for `digline register` is a grep, and it is silent in a
project without `.digline/` at its root — which matters because `claude plugin
install` without `--scope` installs at user scope, in every repository.

The plugin's version is digline's, and the marketplace installs from the
release tag rather than from `main`. Both are gated in `test_versions.py`,
beside the other numbers written by hand. The launcher starts the server from
the project's `.venv` and from nowhere else, because `uv run` wrote a
`uv.lock` into a repository that lacked the dependency, and an activated
environment put another project's server in its place.

## pytest-digline 0.2.0 — 2026-09-23

Published by digline's `v0.19.0` tag, with `digline-mcp 0.2.0` and the core.

### Changed — the floor moves to `digline>=0.19.0`, and here is why

Not "compatibility". The plugin **imports `digline.host.read_pinned`**, which
arrived in digline 0.19.0 (ADR 0029). A user with an older core would install
this plugin and get an `ImportError` on their first run, which is the exact trap
`tests/test_plugin_floors.py` exists to catch, and it caught it.

It imports it because `execute()` refuses a suite that declares `pinned` while
being handed no resolved pin set. That refusal is deliberate — a run that
recorded no pin would compare green whatever the watched file did — so a front
end that did not read the pins would refuse every pinning suite instead of
silently mis-recording one. **A pinned suite therefore works under `pytest`
exactly as it does under the CLI**, which is the point: a control that works on
one interface is a promise that breaks where somebody tries it, and running
digline inside an existing pytest suite is the most natural way to use it.

**The floor is stated with its reason so that it can be lowered by somebody who
reads it.** If `read_pinned` is ever the only 0.19.0 name here, and a caller needs
an older core, the honest move is to drop the feature from this front end — not
to reach the name dynamically. `tests/test_plugin_floors.py`'s docstring argues
that at length.

## digline-mcp 0.4.0 — 2026-09-24

Published by digline's `v0.20.0` tag, with the core.

A **minor**, for the reason 0.3.0 was one: the `digline>=` floor rises, to
**0.20.0**. The server's list of refusals it translates is now digline's own
classification, `digline.host.REFUSALS`, and not a copy kept here. That name
does not exist in an older core. The copy had fallen behind the core twice.
Now every refusal digline defines reaches an agent as the sentence digline
wrote, and a test in digline fails on any refusal type that is not classified.

Two smaller things move with it. `compare` returns `baseline_key`, the
reference the comparison was made against, which is what `promote --replacing`
has to name. And the playbook's advice on `digline migrate` becomes a
condition rather than a ban (ADR 0032 §4). Nothing else about the surface
moves: the same eight tools, the same read-only hints, and still no way to
promote a baseline.

## digline-mcp 0.3.0 — 2026-09-24

Published by digline's `v0.19.2` tag, with the core.

A **minor** for one reason: the `digline>=` floor rises to **0.19.2**. The
server now translates four refusals the store and the reader raise — two from
0.19.2's security pass (`SuiteMismatchError`, `DocumentRefusedError`) beside the
two 0.19.2 gave the store — and those names do not exist in an older core, so
an older core would give this package an `ImportError` rather than a refusal.
Nothing else about the surface moves: the same eight tools, the same
read-only hints, and still no way to promote a baseline.

What changes for an agent driving it is what it is told when something is
refused. A run key that is not a safe name, a run that links out of the store,
a run that is simply absent, a stored document that is not a run, and one that
names a suite other than the one it is filed under each now arrive as the
sentence digline wrote. Before, each arrived as `Error executing tool get_run`
with the reason on stderr, where no client reads it — and an agent told only
that something failed retries, which is the one response that cannot help.

## digline-mcp 0.2.0 — 2026-09-23

Published by digline's `v0.19.0` tag, with `pytest-digline 0.2.0` and the core.

### Changed — the floor moves to `digline>=0.19.0`, and here is why

The same reason, and it is worth stating twice rather than cross-referencing:
this server **imports `digline.host.read_pinned`**, which arrived in digline
0.19.0 (ADR 0029). A user with an older core would get an `ImportError`, so the
floor names the version that carries the name.

`digline_run` reads the pins beside the artifacts and hands both to `measure()`.
Without that, `execute()`'s invariant would refuse every suite declaring `pinned`
over this surface — correctly, and uselessly. With it, a comparison over MCP
returns `pinned_drifted` and `pinned_unchecked` on the same headline the CLI
prints, which is what `digline.wire` is for.

## 0.19.0 — 2026-09-23

digline **0.19.0**, and the core alone. A suite can now declare that a file
**must not change**, and a run whose declared file drifted **exits 2** instead
of passing quietly.

**A tool description is not documentation.** It is text in the model's context
that decides when the model calls, with what, and instead of what — and a third
party can rewrite it under you without the tool's *name* changing, which is the
part a pinned version does not pin. EvalSeal measured 51 tool descriptions
rewritten under unchanged names across 10 published MCP servers. digline could
already record the dump and show the diff; what it could not do was fail.

```sh
uv add --upgrade digline
digline migrate --suite suite.py
```

### Added — the artifact that must not drift

- **`Suite.pinned` names the paths that must not drift**, beside the
  `artifacts` they are drawn from. `suite.toml` takes it too. A pinned path that
  names nothing the run recorded is **refused when the suite loads**, the way a
  declared artifact that is not a file already is — otherwise a typo would be a
  control that never runs and never says so.
- **Exit 2, not 1, and the distinction is not cosmetic.** A drifted artifact is
  **not a regression**: no score moved, the input did. Reporting it as one would
  make the report say something untrue in order to produce a tidier number, and
  a reader who went looking for the check that got worse would find none. So
  `pinned_drifted` is its own fact beside `worse`, exactly as a moved canary is,
  and `2` — which already means *the numbers beside this are not what they look
  like* — is what a pipeline sees.
- **A comparison that cannot answer says so, and does not pass.** This is the
  third state, and it is not a detail: redaction takes the digest with the text,
  so a withheld comparison has nothing to compare and **cannot** tell you
  whether a pinned file moved. That is not *it did not move*. `pinned_unchecked`
  counts those paths, in the headline sentence, in the report and in `--json`.
  **Silence there would be the worst outcome available** — a control that
  reports nothing when it could not run produces the same green as one that ran.
  The party holding both runs *can* answer, and `withhold_artifacts()` is how
  they answer it for the party holding neither.
- **Only `changed` fires.** A pinned path the reference never had is `new`, not
  drift — absent is not a change, which is the rule every outcome in
  `digline.core` is read by, and the one that stops a pin going red on the day
  you declare it.
- **It stays out of `config_hash`.** Declaring a pin unpromotes nothing.

### Schema 16 — one command, and nothing else

`SCHEMA_VERSION` moves to 16 for one field, `Run.pinned`: which declared files
the suite said must not change, recorded in the document the exit code is about,
so two archived runs answer the same way tomorrow as today.

**A schema bump reads as expensive, and this one costs one command.** The
migration step **writes nothing** — a run from before this release pinned
nothing, and an absent key already says exactly that. `digline migrate` rewrites
the `schema_version` line and touches nothing else. **Your baselines stay
promotable**: no re-promotion, no re-run, no configuration moved.

`OUTPUT_VERSION` does not move. `pinned_drifted` and `pinned_unchecked` are
added keys on the `--json` headline, which the contract's own rule has always
allowed.

### Unchanged on purpose

- **A prompt still does not gate, and must not.** For a prompt, changing the
  file *is* the experiment; gating on it would fail the run every time the work
  being measured was done. The difference between the two cases is something the
  author declares, which is why this is a declaration and not a default.
- **`digline diff` still never exits non-zero.** A verdict exists only against
  an approved reference, and neither side of a diff was approved by anybody. A
  drifted pin marks the row there and stops.
- **A pin is removable.** Deleting the line disarms the check, with nothing but
  code review in front of it — the price of keeping it out of `config_hash`,
  stated in ADR 0029 §9 rather than discovered.

The reasoning is [ADR 0029](docs/adr/0029-the-artifact-that-must-not-drift.md);
[`docs/tools.md`](docs/tools.md) is the guide, and it now describes this instead
of promising it. The gap was found while reading EvalSeal's work.

### Stopped twice by its own ritual

Recorded because a release that ships smoothly teaches nothing.

The delta-pass found the feature **inert**: `read_pinned` had no caller, so
`Run.pinned` was empty in every run digline wrote and no comparison could exit 2
— with **39 green tests** behind it, each constructing the record directly. Then
the floor gate found **two plugins** importing a 0.19.0 name while declaring
older floors, which would have broken for anyone resolving against PyPI.

**Neither was reachable by a test.** The first was a wire that was never
connected; the second a promise about versions not present. Both are checks now
rather than memories: `execute()` refuses a suite that pins while being handed no
pin set, and the floor table is what caught the second.

## digline-mcp 0.1.4 — 2026-09-22

`digline-mcp` alone, on its own version line. digline stays at **0.18.0**: the
defect is at this package's door and nothing in the core moves, so nothing in
the core earns a version.

```sh
uv add --upgrade digline-mcp
```

### Security — a refusal reached an MCP client with its control bytes intact

Found by the release delta-pass over 0.18.0, before the announcements. **A
`Security` entry and no advisory**, under the second rule in
`SECURITY.md`: our own process caught it, and the exposure is
the turnaround between a tag and its delta-pass. It is written here in full
rather than called a hardening.

`digline_mcp.errors.translated()` re-raised every deliberate refusal as
`ToolError(str(exc))` — *message intact*, which is what its own docstring
promised. A refusal's text is not all digline's own words: it interpolates
tenants, suite names, provider ids, and **since 0.18.0 the names of the rules
that moved**, which arrive inside a stored run document somebody else may have
written. So DEL and the C1 block — and U+009B *is* CSI, which opens on a
terminal what ESC `[` opens — reached the client raw. Both doors out of that
module, `translated()` and `refuse()`, now pass their message through
`json_visible`. C0 is not included and does not need to be: the SDK serialises
this message as JSON and a JSON encoder escapes C0, which is the division of
labour `json_visible` was written to.

**What makes it worth recording is not the string.** 0.15.1 moved this exact
rule out of `digline.cli` and into `digline.wire` *because* the CLI's approach
— escaping the finished JSON text — could not cover MCP, which hands
dictionaries to an SDK that serialises them itself. That fix was right and it
holds: every rendered document still goes through `wire`, and the twelve
reading sinks this release's pass walked are all clean. But an exception
message is **not a rendered document**, and it never entered `wire`. 0.18.0
then wrote free text into one for the first time.

So the defect is not that somebody forgot to escape. **It is that a new path to
the client was opened beside the one that was fixed** — the fifth time this
family has bitten, and the second at a door built after the rule was written.
The regression test is parametrized over the whole `TRANSLATED` surface rather
than over the message that was found to leak, because pinning
`DifferentSuitesError` would test the instance and leave the door: the next
refusal to interpolate somebody else's string will not come back to ask.
Whether that door can be made impossible to open — a type that carries the
guarantee, a chokepoint, a test that walks the error surface by construction —
is a question of its own and is not answered here.

## 0.18.0 — 2026-09-22

digline **0.18.0**, and the core alone. **No schema change** — it writes
schema 15 exactly as 0.17.0 and 0.17.1 did, so no `digline migrate`, no
re-promotion, and every baseline ever written is read by it — and **no
`OUTPUT_VERSION` bump**: three keys are added to `--json` documents, which the
contract's own rule has always allowed.

A minor rather than a patch because the first of the three is a feature, and
what the three have in common is the one thing this release is about: **a
reading that could not say which of several things it meant.** The comparison
said the rules changed without saying which way; the spread printed a range and
left the reader to guess whether being outside it meant anything; and a silent
spread printed a sentence about the suite whatever had actually silenced it.

### Added — the rules that moved are named, and so is the direction

- **A comparison whose suite changed now says which rule moved and which way.**
  Until now `config_hash` moving printed one boolean and one sentence — *the
  suite changed since the reference, so these numbers compare different rules* —
  so somebody who lowered a threshold from 0.6 to 0.5 and re-promoted produced a
  report indistinguishable from somebody who added a test case. The comparison
  carries `suite_deltas`: one row per moved value, with the rule named, both
  numbers, and **`loosened` or `tightened`** beside it.
- **The quietest edit is the one this was written for.** `compare()` judges
  movement against the *current run's* tolerance, so a raised tolerance never
  produces a flip — it turns a `regressed` into an `unchanged`. The one place a
  moved bar was named before this fired only on a flip, and so could not see it.
- **`samples` moves without a verb, deliberately.** More samples is a
  better-founded score *and* a wider measured interval that the noise floor then
  forgives more movement inside. Both are true, neither dominates, so the row
  prints both counts and stops (ADR 0028 §4).
- **Nothing was recorded to make this possible, and no schema moved.** Every
  verdict has always carried `assertion_id`, `threshold` and `tolerance` as
  mandatory fields, and the sample count rides the metadata — so the rows are
  *derived* from the two documents, and a baseline promoted a year ago is read
  as well as one promoted today. There is no migration and nothing to re-promote.
- **It reports and it never gates.** Where the bar sits is a person's
  declaration; the gate already exists and it is `promote_baseline` refusing
  across a changed `config_hash`. No exit code moves, no check is reclassified,
  and a run that was promotable still is.
- **A redacted run gets the complete table.** Nothing a rule is made of can be
  withheld, so the party holding the signal and none of the payload — the one
  least able to see a bar quietly lowered — sees all of it.
- **`digline diff` now says what differs** instead of only that something does.
  The refusal stands; it names up to five rules and counts the rest.
- **One thing it cannot say, and says so:** `min_agreement` is in `config_hash`
  and in no document. Where either side sampled and the fingerprint moved, one
  `unknown` row states that; it is never derived from the measured `agreement`.
- Reading: a `rules` line in the terminal with the loosened rules first, a
  *What the rules were* section in the report in both locales, a `"rule"` kind
  in `explain`, and `suite_deltas` under `compare --json full` and over MCP —
  added keys under `OUTPUT_VERSION = 2`'s rule, not a bump.

### Changed — the run-to-run spread says why it withholds its clause

`digline log`'s spread section has printed a range and declined to say whether
the latest score is inside it, on the grounds that the least N making *inside*
mean anything had not been measured yet. **It has now been measured, and there
is no such N.** A min–max range over a growing sample is monotone: it cannot
converge, so a score outside it names a value not seen before rather than a
change. On scout's first kept operator history — twelve runs over four days at
one `config_hash`, eight comparable — *outside* fired on 4 of 12 readings at
N≥6, and every firing above the high became the next reading's high.

So the clause is withheld **because the range describes and cannot gate**, and
the reading says that instead of promising a number:

> Whether the latest score is inside this spread is not stated: a range
> describes the runs it read and cannot carry that clause. A value under the
> low or over the high widens the range, so falling outside it names a score
> not seen before, not a change.

The range itself does not move — it is honest about what was seen, which is
what the reading is for. If a reading is ever to say *inside*, it needs a
statistic that converges, and that is its own decision. ADR 0024 §7.4 carries
the ruling, the measurement and three findings that would otherwise be
re-derived: a floor could not be one number across aggregates whose
denominators differ by 7×, the effective N grows at 67% of the cycle count, and
the between-run range is *narrower* than the latest run's own within-run
interval on three of four aggregates.

### Fixed — a reading that ended in a verbless fragment

The spread's exclusion clause carried its verb on a single one of its reasons,
so it read as a sentence only when *re-judged* happened to come first. On the store
the measurement was made from it did not: every exclusion there is *not fully
judged*, and the reading ended **"; 3 as not fully judged."** The verb is the
clause's now, once, with each reason a bare counted phrase after it — in both
locales, where the Italian fragment was the worse of the two.

    — the latest not among them; excluded: 3 not fully judged.

No schema change, no `OUTPUT_VERSION` bump, and no number in any reading moves:
the range, the count and the exclusion tallies are what they were.

### Fixed — four reasons the spread is empty, and one sentence for all four

`log.spread` comes out empty for four different reasons, and **only one of them
is a fact about the suite** — which was the sentence printed for all four. So a
fresh clone was told *"This suite declares no run-level check."*, and so was a
run whose every check had flipped against the reference. A checkable sentence
standing in for one that cannot be checked.

ADR 0024 §7.5 had ruled the spread *silent* on a flip without saying what
silence prints, and the section's heading is unconditional, so silence printed
whatever sentence was already there. Ruled, dated: **silent on a flip means do
not report a range, not print nothing** — naming the flip is not printing an
interval. Four sentences for four facts now:

- no run read in this store and window, *and* that whether the suite declares a
  run-level check is not something a reading of runs can say — which is the
  sentence every first reading on a new machine now gets:

  > No run was read in this store, in this window, so there is nothing to read
  > across runs. Whether this suite declares a run-level check is not something
  > this reading can say: it reads the runs, and there are none.

- the suite declares no run-level check — the one case that is about the suite,
  and its sentence is unchanged;
- how many checks changed status against the reference, and that a changed
  status carries no interval;
- how many checks recorded no score.

Counted by cause and never as a total, so a run with one flipped check and one
scoreless check prints both: picking one would be the substitution this
removes. `--json` gains `spread_absence` beside `spread`, an added key with
`OUTPUT_VERSION` unchanged — reading `[]` could not tell the four apart either.

### Documentation — the spread has a page at last

[`docs/log.md`](docs/log.md) documented every section of `digline log` except
the spread, which ADR 0024's *Turns into surface* line had promised: a record
promising something nobody could find. It now has the transcript, the exclusion
table by reason, the latest-run asymmetry, the two intervals and why the
sentence stops where it does.

Two claims on that page went stale when the spread shipped and are corrected
with it. `--json` said **"No score crosses"** — the spread's range makes that
false, so it now says no score crosses *beside an identity*, names `spread` in
the key list, and states the one direction the amendment permits. *It is never
a gate* now says the spread adds no exit path and no field to `compare`,
because a gitignored per-machine history must never decide whether a run
passed.

## 0.17.1 — 2026-09-21

digline **0.17.1**, the delta-pass patch over 0.17.0, and the core alone: every
plugin version in the workspace is already served by the index, so this tag
publishes nothing beside it. **No schema change** — it writes schema 15 exactly
as 0.17.0 did, so no `digline migrate` and no re-promotion — and no
`OUTPUT_VERSION` bump: one key is added to `compare --json` and one tally kind
to `explain --json`, which the contract's own rule has always allowed.

Five fixes, and what they have in common is the thing being fixed: **a sentence
a reader could act on that was not true.** Four came out of a second
adversarial pass over 0.17.0's own new surface, read back against the code
rather than against the report it produces; the fifth is the row a listing
printed for a replay. A run that reconciles, against a reference that
reconciles, reads exactly as it did.

### Fixed — four readings that said something false

The second delta-pass over 0.17.0, an internal adversarial review, read the
release's own new surface back against the code rather than against the report
it produces. Four findings — one of them in two parts — and each is a sentence
a reader could act on that was not true. No schema change, no `OUTPUT_VERSION` bump, and a run
that reconciles against a reference that reconciles reads exactly as it did.

- **A reference that does not reconcile is now named every time it is used, not
  only when it was promoted.** This is the one with the sharpest symptom: the
  report opened with *"Every case could be judged."* while its own reading said
  *"c2 · agrees could not be judged."* three lines below, and the comparison
  exited 0. ADR 0027 §3 refuses to promote a run that does not reconcile
  because *"a reference nobody can say that of is no reference"* — and that
  refusal fires once, on the machine that promoted. Every reader afterwards
  asked the run and none of them asked the baseline, so a reference admitting
  it did not know what it measured was compared against in silence. It matters
  more than the run's own case because `.digline/<tenant>/baselines/` is
  **versioned in git**: that document's surface is a pull request, and
  `config_hash` cannot catch it, because it hashes the suite and not the
  results. `compare()` now reads the baseline's gaps into
  `Comparison.reference_unreconciled`, the headline and `explain` both name
  them, and `compare --json` and `explain --json` carry the count as an added
  key. It moves **no exit code**: the run being compared may reconcile
  perfectly, and failing it for the state of a document promoted weeks ago
  would fail the wrong run — what the clause withdraws is the standing of the
  comparison, which is `config_changed`'s shape.

- **A token count that is not a number is refused where the number is made.**
  0.17.0 shipped exactly this guard for `CallTotals.spent_usd` and wrote the
  reason into the code — *"the honest place to stop a number that is not a
  number is where it is made"* — while `Usage` kept the `< 0` pattern that same
  comment calls *"written for the wrong half of the problem"*. `NaN` is not
  negative and no ordering comparison against it is true, so it passed both
  checks on all five counts, including the `thinking_tokens` the release had
  just added; `inf` was refused only by accident, for being more thinking than
  output. A `NaN` reaching a run file is worse than it was for the bill: the
  document is written carrying a bare `NaN`, which no strict parser reads, and
  `usage_from_dict` then refuses it through `int()` — so the run was written,
  listed, and unreadable for good, by its own reader. `Usage.__post_init__` now
  refuses a non-finite count by name. What a third-party target may hand us
  otherwise — a `bool`, a whole `float` — is unchanged and remains a separate
  question about the type's contract.

- **The fold raises instead of asserting.** `Usage.__add__` guarded its
  invariant with an `assert`, on the argument that only digline's own
  arithmetic could fire it. Both halves of that were wrong: `NaN` reached it
  from a reply, so the one value that did fire it told the user *"this fold is
  wrong, not the replies it added"*; and `python -O` strips an assert, so the
  release that could least afford the check had none at all and the `NaN` total
  went through in silence. It is a `ValueError` now, with a message that states
  the arithmetic and blames neither side.

- **An aggregate's denominator is checked against its own parts and against the
  run.** `compare()` decides whether two run-level figures are comparable by
  reading `considered` out of the verdict's metadata, and checked only its
  *type*. `as_metadata()` writes the four matrix cells beside it and
  `considered` is exactly their sum, so the document carries the total and the
  addition that produced it, and nothing compared the two. Three sentences came
  out of that: *"-5 of 2 cases counted"*, *"43 of 36 cases counted; -7 could
  not be judged."*, and — the one worth catching — *"All 20 cases counted."*
  over a run holding five cases nobody judged. A negative count is refused like
  a boolean, a total its own cells contradict is not read, and a figure is
  refused where the run disproves it: a whole-run aggregate saw every case the
  run holds, and no aggregate can have counted a suspended one. A **grouped**
  aggregate is exempt from the first of those, deliberately — it is computed
  over its own group's cases, so its count is meant to be smaller, and a stored
  run records no group per case. The report's per-delta sentence now reads the
  checked figure off the row rather than recomputing it, because a delta holds
  no run to check against and was the one of the three surfaces that could not.

  **This is a correctness fix and not an advisory.** The route to a
  mis-declared `considered` is a run-level assertion, which is suite code, and
  `SECURITY.md` already declares that writing `suite.py` is the capability to
  execute code. GHSA-8c38-f965-cgww's `I:L` bound is untouched and still
  correct: it rests on the excluded case being an **error**, which is what an
  endpoint can cause without touching the repository.

- **The unreconciled clause has a ceiling.** It named every gap, and that
  clause leads `Headline.sentence`, which `compare_json` copies whole and the
  MCP `compare` tool returns — so a run that gapped a whole suite put 20 131
  characters of names into the document a customer reads and into a model's
  context. ADR 0027 §3's argument for the names is right for the one to three
  gaps a dispatch defect produces and does not survive the thousand-gap run, so
  five are named and the count carries the rest, which is `calibration_fact`'s
  precedent one function above it. **A run with five gaps or fewer reads byte
  for byte what it did.**

### Documentation

- **Two docstrings claimed a barrier and a wire route the code does not have.**
  `UNRECONCILED` said the marker *"travels under `travels()` like every other
  measurement"*; `travels()` does admit a boolean, but the run projection never
  consults it — `_verdict_document` filters verdict metadata to the suite's
  `Disclosure` alone, which `wire/run.py` states in as many words. So a run read
  through MCP carries `status: "error"` and nothing telling a gap from a judge
  that failed, unless the suite discloses the key by name; the readings do carry
  the count. And `unreconciled()` said the marker *"counts only on an errored
  verdict"* as though that were a barrier — `Verdict` **forces** an errored
  status on any verdict with no score, so it is the shape any assertion that
  declines to score produces. The narrowing that does work is `is True`.
  Recorded rather than changed: widening a projection is a boundary decision,
  and not one a docstring gets to make by describing it.
- **ADR 0027's *Consequences* now says what §4 leaves open.** The check runs in
  the driver and nowhere else, by that section's own decision, so a stored run
  is never reconciled again and every reader reads back a marker the document
  carries about itself. Deleting the errored verdict that carries it removes
  the gap, the exit code and the promotion refusal together. That is the price
  of the decision rather than a defect in it, and the alternative stays
  rejected — what is written down is that **exit 2 is not tamper-evidence**, so
  that nobody reads a red exit as proof the file was not edited.

### Declared — `digline-bedrock` reports no thinking split

No version bump, and none is coming for this one: a declared absence does not
earn its own release. The sentence rides `digline-bedrock`'s next real one, and
is written now so the absence is on the record from the release that created
the field rather than from whenever the plugin next moves.

- **Bedrock Converse reports no thinking-token split, so `Usage.thinking_tokens`
  is `None` from this plugin — never `0`.** The model may well have thought: a
  reasoning budget goes in through `additionalModelRequestFields`, and the reply
  carries `reasoningContent` blocks. What the `usage` object does not carry is
  the count. 0.17.0's three states exist for exactly this — `None` is *not
  reported*, `0` is a provider that reported a split and a reply that did no
  thinking — and writing `0` here would report the absence of a field as the
  absence of thinking, on the provider where the thinking is most likely to have
  happened and least likely to be visible.
- Same shape as the model id: Converse's reply names no model, and the plugin
  leaves `resolved_model` unset rather than echoing the request back
  (ADR 0005 §9). A provider that says nothing is recorded as having said
  nothing.

### Changed — the verb on a reported identity, not the reading

ADR 0020 is **amended, not revised**: §3's doctrine stands. An id that differs
from the one we sent is a sighting, because no passthrough returns a string
nobody supplied, and distinguishing it from an echo is right. The verb was
wrong all the same.

- **`digline log` said a model "answered as" a snapshot.** Nothing attests
  that: a provider may report any string, and a proxy in front of it may
  rewrite the one it did. The same field sits in `OBSERVED_FIELDS` — what a
  provider **reported** rather than what the target **sent** — and the
  configuration surface has said *reported* about it since ADR 0005 §9, so one
  field was carrying two verbs in two renderings. `log.sighting.answered`,
  `log.roll` and `log.spread.excluded.identity` now say *reported*, in both
  locales.
- **`docs/log.md` told a reader "Two verified sightings out of thirteen".**
  Neither was verified. That line is now *reported*, and the paragraph under it
  says why the word was reached for: digline has a vocabulary for *we cannot
  identify what answered* — the seven absences — and **none at all for "we were
  told and could not check"**. Everything that was not an absence fell into one
  bucket and the bucket took the strongest available word. The amendment does
  not fill that gap; it stops the strongest word standing in for it. The same
  correction lands in ADR 0020's four prose locations.
- **The wire key stays `answered`** (`wire/log.py`). It is older than the
  distinction, and renaming it is an `OUTPUT_VERSION` bump for a word that
  would break every consumer parsing it to tell them what they already knew.
  The note saying so now sits beside the field, not only in the ADR, because
  that is where somebody would go to "fix" it.
- **`log.*` joins the `EXECUTION` gate.** It was held out when that gate landed
  because the decision had not been taken; the comment pointing at the missing
  decision is replaced by the decision. Headings are now checked **whole-string**
  against `EXECUTION_TITLE` rather than as substrings, because as a clause the
  identical words are how digline declines to claim: ADR 0020 §3 row 7 reads
  "so what answered is not identified", and a substring rule would have forced
  the most careful sentence in the product to be rewritten to satisfy a gate.

### Changed — four sentences the record could not support

- **`explain` said the system under test "answered with" a configuration
  field**, where that field is, outside `OBSERVED_FIELDS`, what the run
  *sent*. ADR 0020 §3 row 7 is the rule it broke: a sent id says what was
  asked for, not what answered. A sent parameter now reads *configured*, and
  the fields a provider reported read *reported* — the split `render.py`
  already made off the same set. `explain.setting.judge.missing` carried the
  same verb and was found by the new gate rather than by reading.
- **`config.title` was "What answered"** over a table of sent parameters, and
  `config.judge.title` "What judged". Both now name the set-up.
- **The Italian `log.rolls.none` said *no model change recorded*** where the
  English says "No roll recorded." — the reading `docs/log.md` explicitly
  refuses, because the sentence means *there was almost nothing to compare*
  and not *the provider held still*. Nothing compared the two locales, so the
  stronger one stood for as long as it was written.
- **The gate is `EXECUTION` in `tests/_vocabulary.py`**, over `explain.*`,
  `fact.*` and `config.*` in both locales. The last two were behind no prefix
  gate at all, which is where `config.title` sat. It is anchored to the
  placeholder because the object is what decides: *answered under a different
  configuration* is supportable and stays, *answered with `{name}`* is the
  claim itself. Both new gates ship with a control that must fail.
- **`log.*` is deliberately outside that gate.** "Answered as" there rests on
  ADR 0020's ruling that a *differing* reported id is a sighting — doctrine to
  amend, not prose to fix.
- **SECURITY.md said four published advisories and listed four.**
  [GHSA-8c38-f965-cgww][adv-5] — the denominator article, closed in 0.15.3 —
  is the fifth, and it was published. The page is the public security record,
  so the omission was that record saying something untrue about our own
  history.
- **`examples/rag` claimed a frozen retrieval it did not have.** The docstring
  and the README said the passages were frozen into the cases; `suite.py`
  called the retriever at every import. An edit to `corpus.py` moved every
  score with nothing in the run saying so — cases are outside `config_hash` by
  design, the example declared no artifact, and `case.context` never reaches
  the store. The passages are now written into `cases.json` and read from it,
  with `freeze.py` to re-retrieve as a deliberate act that leaves a diff.
- **The example `report.html` files still read the old headings, and that is
  not an oversight.** A committed example report records the run that produced
  it, at a commit somebody can reach; it is re-rendered with a release, under
  the full ritual, and never amended in place to match a string change. Four
  of them carry `What answered` until the next tag, where regenerating them is
  a named step.

[adv-5]: https://github.com/digline/digline/security/advisories/GHSA-8c38-f965-cgww

### Changed — a listing that showed a replay as a measurement

The same defect as the four above, on the surface a reader meets first. The
others were a verb over a field; this one is a whole row.

- **`digline list` did not mark a rejudged run as a replay.** `rejudge` writes
  a run like any other — its own key, a date, an environment, a commit, a case
  count — and the listing printed it like any other. Nothing in the row said
  the answers under it were replayed from a stored run rather than measured;
  only `rejudged_from`, inside the document, said so. A replay is also the
  *newest* thing in the store the moment it is written, so it sorts to the top
  of the listing and is what `--run latest` resolves to: the row most likely to
  be read and reused was the one making the strongest unsupported claim.
  Rejudged runs now carry `~`, with `~ = rejudged: another run's recorded
  answers judged again, not a measurement` under the table.
- **It shares the baseline's column rather than adding one.** The two markers
  cannot collide — `promote` refuses a run that declares `rejudged_from`
  (`ReplayedRunError`), so nothing listed is both the baseline and a replay —
  and a sixth field on a row that already carries five would push the line past
  a terminal, which is how a marker stops being read. That the baseline was
  given a marker and not a column is the precedent, and it is the right one.
- **The legend is built, not printed inline**, so the blank line above it
  appears once whichever markers a listing actually used. A store with no
  replay in it says nothing about replays, the same way it already said nothing
  about a baseline it did not have.
- **Found from outside.** A `rejudge --judge-samples` on another project's
  suite left a replay at the top of that store's listing, indistinguishable
  from the runs around it, and the reading that caught it was opening the JSON.
  The regression test lists a real run and a replay of it together and fails on
  the row, not on the legend: against 0.17.0 it fails saying *the rejudged run
  is listed as an ordinary run*, which is the defect in one sentence.

## 0.17.0 — 2026-09-20

### Added — the thinking a model charged for

digline **0.17.0** opens schema 15 with one passenger.

- **`Usage.thinking_tokens`**, the output tokens a model spent thinking where
  the provider reports the split. `SCHEMA_VERSION` moves to **15**; run
  `digline migrate` before comparing or promoting. `OUTPUT_VERSION` stays 2.
- **Three states, and `None` is not `0`.** `None` is *not reported* — a
  provider that says nothing, or an SDK too old to carry the field; `0` is a
  provider that reported a split and a reply that did no thinking. A `0`
  written for the first would report the absence of a field as the absence of
  thinking.
- **It is a breakdown, not a new billable quantity**, and that is the **inverse
  of the cache-write case**: both providers report it *inside* the output
  count, so `Pricing.cost` does not read it and nothing is added. Adding it
  would bill every reasoning call twice.
- **A reply claiming more thinking than output is refused by name**, never
  clamped: a clamp hides a provider whose accounting drifted and a plugin
  reading the wrong field into the right one, and both need somebody told.
- **The count is re-tokenised and therefore approximate** — derived after the
  fact rather than counted as the model emitted — so it may not reconcile to
  the digit, and nothing derives anything from it.
- **A total that folds an unreported split is unreported**, not the smaller
  number it could print: a call that said nothing did an unknown amount of
  thinking, not none. An empty line is the one exception — a line that counted
  nothing is *no* measurement rather than an unreported one — and the three
  folds that build a bill each apply that distinction.
- In a run total the field crosses a boundary; on a recorded response it does
  not. The same grain rule as the four counts beside it.

  The reasoning is
  [ADR 0026](docs/adr/0026-the-thinking-a-model-charged-for.md), which also
  records that this field was mistaken for shipped: the 0.16.0 reconnaissance
  proposed it, 0.16.0 shipped `Usage` with four counts, and the gap was found
  by somebody sitting down to write the plugin patch.

### Changed

- **A run now checks that it recorded an answer to every question it asked.**
  Before any aggregate is computed, the driver reads its own dispatch back. A
  suspended case is asked nothing, a calibration case is asked its one check,
  and every other case, canary included, is asked every assertion. The driver
  checks that each declared case has exactly one result and that each result
  holds exactly one verdict per question and none it was not asked. A gap
  becomes an errored verdict that **names the case and the check**. The run
  exits 2 and cannot be promoted, and the headline, `explain` and the report
  open with *"The run does not reconcile with what the suite asked, at 1
  check: c2 · agrees. This is not a regression: what the run measured is not
  known."* A run that reconciles, which is every run the shipped driver
  produced before this, reads exactly as it did. No schema change: the marker
  rides the errored verdict. `compare --json` gains an `unreconciled` count on
  the headline, and `explain --json` gains an `unreconciled` tally kind.
  - **Why it exists.** **nitish-kmr** pointed out, on the Reddit thread about
    the denominator article, what our refusal of errored runs rewards: wrapping
    the exception so that the run finishes, which turns the error into a skip
    inside the user's own code. That is the denominator defect again, and our
    own cure pushes people towards it. Nothing that counts verdicts can see an
    exception the user's code caught; [ADR 0027](docs/adr/0027-the-run-reconciles.md)
    §2 says so and says what can. This closes the losses digline could cause
    itself. It is the eighth defect this week in the same family: **a case that
    vanishes, rather than a number that fails to declare itself.**
  - **Two losses it found, both fixed.** An aggregate found its verdict by
    `score.name` while `Suite` resolves `over` by declared name. A third-party
    assertion that names its `Score` otherwise had its cases counted as
    *suspended* when nobody had suspended them, so a failing verdict named
    that way silently left the count. It is now found by identity. And a
    resumed journal entry with no verdict and no suspension was accepted and
    counted as suspended. It is now refused where the journal is read, before
    the first call, beside the refusal of case ids the suite does not declare.

- **The count of unjudged cases now comes with the number it is out of.** The
  headline that `compare` prints and the report opens with, the reading
  `explain` gives, and the single-run document all used to say *"7 cases could
  not be judged."* Now they say *"43 of 50 cases judged, 7 could not be."* Every
  run-level figure that left cases out also says how many and why, wherever
  that figure is named: *"43 of 50 cases counted; 7 could not be judged."* That
  applies to `compare`'s line for it, the report's "what happened" column and
  `explain`. Every exclusion is named, including the canary, the calibration
  case and the unlabelled case, so the two numbers always add up. The report's
  column of counts (*"43 counted · 0 suspended · 7 not judged"*) is now the same
  sentence, and it used to leave those last three out of the sum. The counts
  were always recorded. They just were not where people read. This is
  presentation only: no new fact, no schema change, and no field added to
  `--json` or MCP. The headline string they already carry is the new sentence. **A run that judged every case reads exactly as before.**
  The zero case keeps its sentence, *"Every case could be judged."*, and no
  figure gets a clause saying it left nothing out.
  Suggested by **nitish-kmr** on the Reddit thread about the denominator
  article.

### Fixed

- **A cost that was neither a number nor an error passed the guard beside it.**
  `CallTotals.spent_usd` was refused when negative, and `inf` and `NaN` are not
  negative — so a bill that is not a bill went through. Since 0.16.0 that figure
  flows into a run-level total, where two journal bill lines at `1e308` summed
  to `inf`, and the run document was then written carrying a bare `Infinity`.
  CPython's `json` reads that as an extension; **no strict parser does**, so the
  file round-tripped locally and was refused by the first conforming reader — a
  parser in another language, a linter, or an MCP client's JSON layer. Refused
  now where the number is made, which covers the sum as well as the literal,
  because `+` builds a new line and revalidates it. Found by the 0.16.0
  delta-pass (B-1).

### CI only

- The two merges after ADR 0026 changed nothing a user installs: `codeql.yml`
  and `scorecard.yml`, and a new `tools/actions.py` with the test that asserts
  every action is pinned to a commit. No file under `src/`, and no format
  version moved.

## digline-anthropic 0.5.3 — 2026-09-20

> Published by the **`v0.17.0`** tag rather than by a named tag of its own.
> `publish.yml` builds the whole workspace and uploads everything the index
> does not have, so a workspace tag releases a plugin whose version has moved.
> That is the combined release the workflow is written for; recorded here
> because the reader would otherwise look for a `digline-anthropic-v0.5.3` tag and find none.

- Reads `output_tokens_details.thinking_tokens` into `Usage.thinking_tokens`.
  An `anthropic` too old to carry the container, and a reply without the
  split, both record **not reported** rather than a zero. The old SDK is not a
  hypothesis: `anthropic` 0.40.0, the oldest this package admits, has a `Usage`
  of two fields and no container at all.
- Needs digline **0.17.0 or later**, which is where the field arrives.

## digline-openai 0.5.2 — 2026-09-20

> Published by the **`v0.17.0`** tag rather than by a named tag of its own.
> `publish.yml` builds the whole workspace and uploads everything the index
> does not have, so a workspace tag releases a plugin whose version has moved.
> That is the combined release the workflow is written for; recorded here
> because the reader would otherwise look for a `digline-openai-v0.5.2` tag and find none.

- Reads `completion_tokens_details.reasoning_tokens` into
  `Usage.thinking_tokens`, the same way.
- **Only that one of the type's five fields.** `audio_tokens`,
  `accepted_prediction_tokens`, `rejected_prediction_tokens` and `text_tokens`
  answer different questions and are left alone — named here so the next reader
  knows they were seen.
- `CACHE_WRITES_ARE_INSIDE_PROMPT_TOKENS` is **unchanged at `None`**. A user on
  a compatible endpoint confirmed `prompt_tokens_details.cache_write_tokens` is
  present in a live reply, and presence was never the open question: whether
  those tokens sit inside `prompt_tokens` still needs the committed three-call
  probe, so cache writes are still reported as 0 and still stated as a known
  undercount.
- Needs digline **0.17.0 or later**.

## digline-bedrock — no release, and this is why

- **Converse reports no reasoning split at all.** Its `TokenUsage` carries
  `inputTokens`, `outputTokens`, `cacheReadInputTokens` and
  `cacheWriteInputTokens`, and nothing else — so this plugin can only ever
  record `thinking_tokens` as **not reported**, which is what it does by
  writing nothing.
- It is **not bumped**, because a no-op is not a release: there would be
  nothing for a user to install. The absence is written down here rather than
  left silent, so the next reader learns it from the changelog instead of
  rediscovering it from the provider's API.

## 0.16.0 — 2026-09-19

**Four things a digline document could not say before this release, in the
order you meet them.** The document can say **what a run consumed and what it
cost** — both lines of it, the target's and the judge's. The judge can say
**when it could not answer**, instead of guessing a number or crashing. The
wire stops letting a model **read means as judgements**. And the instrument's
own **four measurements are complete**: the calibration case, repeatability,
the shape across the suite, and now the spread between runs.

**If judged scores move on this upgrade, it is neither your system nor your
model — it is our instruction to the judge.** `SCORE_SYSTEM` and `CLAIM_SYSTEM`
changed so a judge may decline, and a model told it may decline will sometimes
decline where it used to guess. Nothing records that: the judge's instruction
is in neither `config_hash` nor `judge_config`, so a comparison across this
upgrade reports `judge_config_changed` **false**. Read the movement, and
**re-promote if it is acceptable**.

**What a run consumed, written down.** digline **0.16.0** opens schema 14 with
one passenger: the bill. Until now digline recorded **no token count
anywhere**, for every provider: `ProviderTarget` priced the counts, kept
the money on `Response.cost_usd` and copied the four numbers into
`Response.metadata`, which is never persisted. `JudgeBase.spent_usd` reached no
document at all, so one of the two lines of the bill had never been written
down since the first release.

`SCHEMA_VERSION` moves to **14** and `JOURNAL_VERSION` to **2**. Run
`digline migrate` before comparing or promoting: a document at 13 is refused by
name until it is migrated, and a **journal** at format 1 is refused and left on
disk — start that run again rather than resuming it. The two versions moving in
one release is a coincidence of one train, not a coupling: they are independent
by design (ADR 0017 §2) and the journal stood still through schemas 11, 12 and
13.

### Added

- **`Run.usage`** — two lines of one bill, the **target's** and the **judge's**,
  on every run whether or not it records responses. Each carries `calls`,
  `counted`, the four token counts and `spent_usd`. `counted` below `calls` says
  the total covers only part of the run — a target that reports no counts, or a
  leg somebody resumed by hand without figures — and the CLI prints that
  parenthesis only when it is true.
- **`RecordedResponse.usage`** — the four counts of one call, beside the answer
  it belongs to, under the existing `record_responses`. A bill is a total and a
  discrepancy is found in the detail.
- The totals cross a boundary and the per-call counts do not: a run total is
  the software house's own invoice and names no case, while a per-call count is
  a fact about one of the end company's requests. `redact()` keeps the first and
  drops the second with its response; `--json` and MCP carry the first only.
- **The journal keeps a bill line per case**, written whatever the suite
  records, so a resumed run states the whole run's bill rather than the last
  leg's — and is still byte for byte the document the kill prevented
  (ADR 0017 §10).

### Changed

- **`Usage` moved to `digline.core`** and is re-exported from
  `digline.targets.pricing`. It is the same class object, so
  `from digline.targets.pricing import Usage` is unchanged and **no plugin needs
  a release**.
- `execute()` gained `spent=`, and refuses a non-empty `done` without it: a
  resumed run that could not say what its earlier legs cost would under-bill in
  silence.

### Added — the judge may say it cannot answer

- **A judge can now decline instead of inventing a number.** Asked to score an
  output it cannot score — a refusal, an empty answer, text the rubric does not
  apply to — a model used to have two ways out: guess, or crash. A guess is
  usually a `0`, and a `0` is a **fail**: the system under test marked down for
  the instrument's inability. A judge replies `{"abstain": true, "reason": "…"}`
  instead, and the check is *unjudged* carrying the judge's own sentence.
- **A judge that never abstains behaves exactly as today.** A missing `score`,
  a `"score": null` and an `"abstain": false` all stay broken replies. Declining
  is the thing a judge has to say on purpose: it is unreachable by omission, by
  a malformed value, and without a reason.
- **`Faithfulness` can tell its two zeros apart.** *"The judge found no claims"*
  used to cover both an output that asserts nothing and a judge that could not
  tell what it asserts. A judge that cannot decompose now declines, so the
  remaining zero says what it means: *the judge counted the claims in this
  output and found none*.
- It adds no status (`error` is already *a judgement that could not be given*),
  no field to any stored document, and no schema move.

  **If judged scores move on this upgrade, it is neither your system nor your
  model — it is our instruction to the judge.** `SCORE_SYSTEM` and
  `CLAIM_SYSTEM` changed, and a model told it may decline will sometimes decline
  where it used to guess. Nothing records that: the judge's instruction is in
  neither `config_hash` nor `judge_config`, so a comparison across this upgrade
  reports `judge_config_changed` **false**. Read the movement, and **re-promote
  if it is acceptable**.

  The reasoning is [ADR 0004 §7](docs/adr/0004-every-plugin-is-a-target-and-a-judge.md).

### Added — what `get_run` says about the instrument

- **The MCP run document follows the instrument's own flags.** `get_run` and
  `get_baseline` now mark a judged check (`judged`), a canary (`canary`), a
  calibration case (`calibration` with its band), a replay (`rejudged_from`, the
  key of the run whose answers were re-judged) and scores that are means of
  judgements rather than judgements (`sample_means`, beside `samples`). None of
  them was ever withheld: they were absent, and a caller reading **one run with
  no reference** could not get them anywhere — `compare` and `explain` need a
  baseline, and two of the five were carried by neither surface.
- `sample_means` is the one whose absence made a reader **misread** rather than
  miss: `samples: [0.5, 0.5]` is two judgements or two means of them, and the
  surface built for a model to read was shipping the misreading schema 13 was
  spent to stop.
- **`Run.judge_samples` deliberately does not travel**, and a test asserts its
  absence so this reads as a ruling: the numbers it qualifies live in verdict
  metadata, which crosses only by `Disclosure`, so the bare count would arrive
  with nothing to count against.
- `OUTPUT_VERSION` stays **2**. These are added keys, which this contract has
  admitted nine times; the bump to 2 was for a change *inside values a consumer
  already reads*, which is a different rule.

- **The two front ends had stopped answering the same way, and neither had
  shipped.** Between the change that put `usage` on a run and this one,
  `digline run --json` carried what the run consumed and the same tool over MCP
  did not — one fact, two answers, which is the thing `digline.wire` exists to
  make impossible. Nobody outside saw it because neither change was released,
  and it is recorded here rather than left in a commit message because the
  reason it survived three branches is worth more than the fix: the gate for it
  is this package's own parity test, and the narrowed `pytest tests/` that was
  being run does not collect it.

  The reasoning is [ADR 0011 §5](docs/adr/0011-the-mcp-server.md), amended.

### Added — how much the suite moves between runs

- **`digline log` reads the spread**, the fourth measurement of ADR 0024: for
  each run-level aggregate, the range it took across the **comparable** runs in
  this store and this window. Comparable is checked and never assumed — a run
  is excluded, counted and named where it re-judged, where a case could not be
  judged, where it lost its scale, or where its rules, its counted cases, its
  prompt, the system it asked or the instrument that graded were not the
  latest run's.
- **The latest run is never in its own range.** A spread that contained the
  value it is read against would answer *inside* by construction, which is an
  excuse promoted to a feature.
- **Whether the latest score is inside that spread is not said yet**, and the
  reading says that it is not saying it: a range over two runs is a single
  difference, and the least N that makes *inside* mean anything has to be
  measured on real history first — the same way the shape and calibration
  thresholds are declared to be measured rather than guessed.
- Where the latest run also carries the aggregate's per-sample interval, both
  are printed and **labelled apart**: they are different measurements, and the
  reading never sets one against the other.
- Silent on a flip, no new exit code, nothing in `compare`: `log` exits 0
  whenever it read the store, and this adds no path to any other number.
- `--json` gains `spread` beside `spans` and `rolls`, and the MCP `log` tool
  returns the same value. `OUTPUT_VERSION` stays **2**: an added key.

  The reasoning is [ADR 0024 §7](docs/adr/0024-the-judge-as-an-instrument.md),
  with the one sentence it needed from
  [ADR 0020 §4](docs/adr/0020-the-reading-across-runs.md) written there as a
  dated amendment.

### Added — an autoevals scorer says whether it asks a model

- **`FromAutoevals` was neither judged nor announced, and both halves are
  closed.** It declares `wrapper`, meaning *read my nature through what I
  wrap* — but it wraps an autoevals scorer, not a digline check, so there was
  nothing to read through. A scorer that calls a model was invisible to the
  shape reading, could not calibrate, was never repeated by `--judge-samples`,
  and nothing on your terminal said so.
- **The floor: an adapter that has not declared is named**, beside the
  planned-calls line, in the channel that already names a check declaring no
  `KIND`. `wrapper` is a declaration that *points*, and a pointer into a scorer
  digline cannot inspect is unresolvable rather than answered.
- **The declaration: `FromAutoevals(..., judged=True)`** puts the check in the
  shape reading, makes it eligible for a calibration case and lets
  `--judge-samples` repeat it. Three states: undeclared (the default) is named
  until somebody answers, `False` is an answer too and silences the line, and
  `True` is the one that changes the reading.
- **No baseline moves.** The declaration is excluded from the check's identity,
  beside `threshold` and `tolerance` and for their reason — it says *how* a
  result is judged, not *what* is checked. Without that, declaring would have
  changed `config_hash` and unpromoted every baseline of every suite using an
  autoevals check, for a declaration that changed no number.
- **What it still cannot do**, stated because it will not be closed by trying
  harder: a declared-judged autoevals check is **judged but unidentified**. The
  scorer holds its own client, so `judge_config` stays empty and *the instrument
  moved* cannot see it. A hand-written configuration is refused rather than
  offered — a second source of truth kept in sync by memory is confidently wrong
  the first time the two diverge.

  The reasoning is [ADR 0024 §6.4](docs/adr/0024-the-judge-as-an-instrument.md),
  amended.

### Fixed

- **A corrupt trajectory took the whole command down instead of refusing one
  file.** `tool_calls` had its *elements* shape-checked since 0.12.1 and its
  **container** not, so a document holding `"tool_calls": 5` reached a `for`
  loop and raised a bare `TypeError` — which is not a `ValueError`, and so was
  in none of the CLI's handler lists. `digline migrate` aborted the whole run
  rather than printing `refused <file>: <reason>` for that one file, and
  `digline view` unwound into `socketserver`: a traceback on the terminal and
  **no response at all** in the browser. The container is refused by name now,
  like its elements, and a string is refused rather than walked — iterating one
  yields characters, so the reader used to answer with six refusals about the
  letters of a tool name.
- **`"status": null` was read as `success` — and it is one family with
  `"usage": null`, not two incidents.** `.get()` plus `is None` made an absent
  key and an explicit null one value, so a document could forge a successful
  tool call by writing nothing into the field this project calls *the one field
  a fake cannot forge into vacuity*. `tool_absence`, on the same line of the
  same function, was already refused by name; the asymmetry was the finding.
  The same collapse appeared two days later on `"usage": null` while 0.16.0 was
  being built, and both are closed the same way: `in` decides whether a key is
  there, and its value is then read on its merits. `result_absence` and
  `tool_calls` are closed with them. An omitted `status` still means `success`,
  which is the convention the writer depends on.
- **A stripped `sample_means` on the run side made means read as judgements,
  unannounced.** The compensation that pairs an unstamped sampled verdict with
  a stamped one of the same identity was passed only on the *reference* branch:
  a stripped baseline stamp was recovered and a stripped run stamp was believed.
  Measured on a document with the run's stamp removed, the reading called four
  means four judgements at 0% at the extremes — the precise opposite of a judge
  alternating 0 and 1. The rule is one rule and applies to both sides now: err
  toward leaving a verdict out, never toward misreading one. Where **neither**
  side is stamped nothing can tell, which is the residue ADR 0024 §6.5 already
  declares and re-promotion closes.

- **A judging prompt that could not be composed was reported as the judge
  failing.** `LlmRubric` and `Faithfulness` built the prompt *inside* the `try`
  that catches the judge, so a mapper handing in a context with a non-string in
  it produced *the judge raised TypeError* — naming the one component that was
  innocent, in the sentence somebody reads to decide between re-running and
  investigating. The render now has its own site: *the judging prompt could not
  be composed from these inputs: …*, with the cause still in the sentence. A
  judge that really raises is still reported as the judge.

### Not moved

- `OUTPUT_VERSION` stays **2**: keys are added to `--json`, none removed.
- `config_hash` is untouched — what a run consumed cannot change what it was
  asked to do — so **no baseline needs re-promoting**, and the migration writes
  nothing: a run measured before this release consumed tokens nobody recorded,
  and `0` would state that it consumed none.
- No `TokenBudget`. This release records; a ceiling is a gate and would need its
  own threshold, tolerance and exit code.
- **Known, unchanged:** `ModelPrice` declares one `cache_write_per_mtok`, and a
  provider that bills short- and long-lived cache writes at different rates
  cannot be priced by one. Digline now records `cache_write_tokens`, so the
  count the money was computed from is visible.

The reasoning is [ADR 0025](docs/adr/0025-the-tokens-and-the-bill.md).

## pytest-digline 0.1.6 — 2026-09-18

**The plugin failed a row that `digline compare` calls incomparable.** The
drift was opened by digline 0.15.2 rather than by this plugin:
`Comparison.counts` stopped counting these deltas, so `exit_code()` cannot read
one, while `_failing()` still read `outcome == "regressed"` straight off the
row. A run-level gate that dropped
over a denominator that moved therefore passed `digline compare` and failed
`pytest` — one fact answered twice, which that function's own docstring exists
to forbid.

The row passes and nothing is swallowed: the suite's headline, which this
plugin prints once verbatim, has carried *"N run-level checks were measured
over a different number of cases"* since 0.15.2. A case that could not be
judged is still an ERROR row, and a check that really got worse still fails.
Needs digline **0.15.2 or later**, which is where the flag it reads arrives.

## 0.15.3 — 2026-09-18

**The gate the advisory is about, which two releases had gone past.**
digline **0.15.3**, the delta-pass patch over 0.15.2, alongside pytest-digline
**0.1.6**.
`OUTPUT_VERSION` stays **2** and `SCHEMA_VERSION` stays **13**: no key is added
to or removed from any `--json` document, no stored document changes, nothing
needs migrating and no baseline needs re-promoting.

### Security

- **A gate raised from `fail` to `pass` was still reported as an improvement.**
  [GHSA-8c38-f965-cgww][adv] describes one sentence: a run-level aggregate whose
  denominator shrank because an endpoint made a case unjudgeable, read against a
  reference that counted more cases. 0.15.1 gave that pair a name — an
  incomparability — and 0.15.2 stopped it counting. **Both went past the case in
  the advisory's own table**, because `compare()` classifies a *flip* before a
  denominator is compared at all, on the argument that a flip is each side
  measured against its own threshold.

  That argument holds downward only as an asymmetry, and is wrong upward.
  `pass` to `fail` stays a regression, red and exit 1, because withdrawing it
  would make a run greener — not because it needs no reference: below a
  threshold of 1.0 a case that passed can leave the count and turn the gate red
  on its own, a false alarm this release accepts. `fail` to `pass`
  is also the sentence *"the gate got better"* — a claim about the pair, and the
  pair was never a comparison. So a reference reading `recall fail 0.750000 =
  3/4`, held against a run reading `pass 1.000000 = 3/3` because the case it was
  failing errored, was counted under `improved`, filed in the report under *"What
  got better"* and read by `explain` as a rise. It now carries
  `denominator_moved`, leaves `counts` like every other incomparability, and
  states both numbers of cases: *"the whole run · recall: measured over 3 cases
  here and 4 in the reference, so 0.750000 and 1.000000 are not a movement of one
  another."*

  No new sentence was written for it, in either locale: an incomparable flip
  prints what an incomparable movement already printed. The advisory's range
  moves to `< 0.15.3` and it now carries the fix history of all three releases.
  Found by the delta-pass over 0.15.2. (ADR 0012 §3, amended again)

[adv]: https://github.com/digline/digline/security/advisories/GHSA-8c38-f965-cgww

### What deliberately did not move

- **No exit code changes, and that is the honest measure of this fix.**
  `improved` has never made a run red, so what was corrupted was the reading and
  only the reading — the count, the section of the report, the sentence. The run
  in the advisory's table still exits **2**, because the case the endpoint broke
  is still unjudged. This is the same `I:L` the advisory scores and the reason it
  scores it.

- **`digline diff` still reads two such scores as `same`**, unchanged from
  0.15.2's note: it has its own closed vocabulary, does not read `considered`,
  and teaching it this rule is a decision rather than a patch. The register's
  line is unchanged too, so `digline log` still does not mention an incomparable
  gate; it remains the first passenger on the next `REGISTER_VERSION` move.

## 0.15.2 — 2026-09-18

**The reading a gate gets when it was never compared.** digline **0.15.2**, the
delta-pass patch over 0.15.1. `OUTPUT_VERSION` stays **2** and `SCHEMA_VERSION`
stays **13**: no key is added to or removed from any `--json` document, no stored
document changes, nothing needs migrating and no baseline needs re-promoting.

0.15.1 closed a gate that could be raised from `fail` to `pass` by the operator
of an endpoint ([GHSA-8c38-f965-cgww][adv]) and **did not say so in this file** —
the fix is in that release's commit message and in `tests/test_denominator.py`,
and the entry above it names only the escape work. This release finishes the fix
and records both halves.

[adv]: https://github.com/digline/digline/security/advisories/GHSA-8c38-f965-cgww

### Security

- **A run-level gate that was never compared could still be read as a verdict,
  in either direction.** A run-level aggregate — `recall`, `precision`,
  `accuracy` — is computed over the cases that entered its denominator, and a
  case leaves for five reasons: it errored, it was suspended, it carries no
  label, it is a canary, it calibrates the judge. 0.15.1 taught `compare` to
  notice when the two sides counted different numbers of cases and to refuse
  `unchanged` for them, and it stated, on the field itself, that such a delta
  "never makes `worse` true ... and moves no exit code". The code kept only the
  half nobody could see. `outcome` still pointed wherever the arithmetic
  pointed, and `counts` still counted it — so a gate whose score happened to
  **fall** was counted as a regression, made the run `worse` and exited **1**,
  which is the conversion that sentence promised never happens; and one whose
  score **rose or stood still** was counted under `improved`, filed in the
  report under *"What got better"* and, at 1.0 against 1.0, printed by `explain`
  as `recall got better: 1.000000 to 1.000000` directly under a line saying the
  two were not the same measurement.

  `Comparison.counts` and `Comparison.of` now leave these deltas out, exactly as
  they leave out a calibration delta, and that is the single place `worse` is
  computed from. The direction stays on the row for a reader who wants it; what
  it may no longer do is count. Found by the release delta-pass over 0.15.1. No
  new advisory: [GHSA-8c38-f965-cgww][adv] covers the defect and its range
  (`< 0.15.1`) is unchanged — what shipped in 0.15.1 was the fix to the reading,
  and what was wrong afterwards could make a run **redder**, never greener.

### Fixed

- **The terminal `compare` said nothing about it, and neither did the report.**
  0.15.1 reached `explain` and `--json` only, while the decision it implemented
  names the terminal explicitly. `compare` now prints a clause beside the
  sentence it qualifies — *"Nothing got worse compared with the reference. 1
  run-level check was measured over a different number of cases than the
  reference, so it is not a comparison."* — and names the check on its own line,
  in a group between the regressions and the checks that could not run. The HTML
  report gains a block under the aggregates, *"What was not compared"*, and the
  row is gone from *"What got better"* and from the `improved` tally.

  The block is a block and **not** a seventh section: every entry in the report's
  section list renders even when it is empty, so a seventh would have added an
  empty `(0)` to every report ever rendered, including the ten committed under
  `examples/`. Nothing in this release changes a byte of a report whose
  denominators held.

- **`explain` stopped contradicting its own tally.** The check line now reads
  *"the whole run · recall: measured over 3 cases here and 4 in the reference, so
  1.000000 and 1.000000 are not a movement of one another."* — no verb of
  movement in either direction. `denominator_moved` rides beside `kind` on each
  check fact in `explain --json` rather than becoming a seventh `kind`, so a
  consumer matching on the six it knows keeps working.

### Documentation

- **The operator's design document claimed the payload never reaches your own
  repository. It does, by design, and the sentence was false.**
  `examples/operator/DESIGN.md`, in the *Designed with pilots* section, listed
  four open questions about turning production traffic into cases and wrote the
  fourth as an assertion: *"How redaction happens at birth, so the payload never
  leaves the perimeter even toward your own repository."*

  Two things are wrong with it. A committed case file **is** payload — this
  repository's own `examples/classifier/cases.json` carries a merchant name and
  a free-text note in git, and a promoted baseline carries every verdict's
  `reason`, which with an LLM judge quotes what the model answered. That is
  world 1 of [ADR 0002](docs/adr/0002-three-worlds-and-where-the-data-lives.md)
  working as designed: fixed decision 9 governs what crosses a boundary toward
  another world, and a commit into your own repository crosses none. The
  sentence collapsed the two. And redaction at birth is not something digline
  does — `src/digline/bridge/` is `[planned]` — so it described a mechanism
  nobody has written, in the present indicative.

  Thirty lines away, `examples/operator/README.md` already said the true thing
  about the half that has shipped: *"the judgment layer on a hosted runner means
  your model key lives in GitHub Actions secrets and the reasoning happens
  there."* The fourth item is a question again, and it names the limit that
  makes it hard: a judge that reads text needs the text.

  **It appeared twice, and the other copy was not in this repository.**
  `tools/sync-docs.sh` on digline.dev copies `docs/`, `CHANGELOG.md`,
  `ROADMAP.md`, `docker/README.md` and `examples/*/README.md` — not
  `DESIGN.md` — and the operator page there is written in that repository
  rather than copied from this one. The same sentence was live on
  `digline.dev/product/operator/` and is corrected there separately, in wording
  for a reader who has no ADR beside them. The two texts are deliberately not
  identical.

  Found while reading what ADR 0023 (`proposed`, not merged) says it would have
  to amend. No surface of that record is named here or there.

### What deliberately did not move

- **A flip is still a regression, and still exits 1.** A gate that read
  `pass 1.0` and now reads `fail 0.666667` is failing against *its own*
  threshold, which needs no reference to be true. It is classified before a
  denominator is compared at all, and it stays red. What a moved denominator
  withdraws is the meaning of a *distance*; a flip is not one.

- **`digline log` will not name these runs, and the register is why.** The
  register's line records a comparison as three numbers — worse, better, not
  judged — and an incomparable delta is now in none of them, so a run whose gate
  was not compared appears in `digline log` as a comparison in which nothing
  happened. Adding a fourth number to that line moves `REGISTER_VERSION`, and a
  register at a version this digline does not read is **refused**, not migrated:
  every register written before the change would stop being readable. That is
  not something a patch release may do to a file users already hold, so the gap
  is declared here and is the first passenger on the next register move. Until
  then, `compare`, `explain`, the report and `--json` all state it; only the
  cross-run reading does not.

- **`digline diff` still reads two such scores as `same`.** `diff` answers a
  different question from `compare` — two runs, neither of them approved — and
  it has its own closed vocabulary, in which `same` means "within tolerance". It
  does not read `considered`, so two aggregates of `1.0` computed over four cases
  and over three are still reported as the same, with no clause anywhere saying
  otherwise. **This release does not cover it.** It is the same reasoning in a
  second vocabulary rather than the same edit, it would change what `diff --json`
  can return, and it is a decision rather than a patch. Until it is taken, read a
  `diff` of runs whose case sets may differ the way you would have read a
  `compare` before 0.15.1: check the `counted / not judged` line under each
  aggregate before trusting `same`.

## pytest-digline 0.1.5 — 2026-09-18

**A suite's own text could reach a terminal unescaped.** The plugin prints one
line before a run — `digline: <the call plan>` — and that line names the model
the suite configured, which is a string out of a file somebody else may have
written. It was the only direct terminal write left in any front end once the
escape rule was widened past `digline.cli`, and it did not go through
`report.visible()` while every other sentence this plugin prints did.

Escaped, not stripped: a value that carried an escape is still a value somebody
should look at. Needs no digline upgrade — `visible()` has been exported since
0.10.1.

## 0.15.1 — 2026-09-18

**The escape rule moves to the wire, and `--json` changes shape for the first
time.** digline **0.15.1**, the delta-pass patch over 0.15.0, alongside
pytest-digline 0.1.5. `OUTPUT_VERSION` moves to **2**. `SCHEMA_VERSION` stays
13: no stored document changes, nothing needs migrating, and no baseline needs
re-promoting.

**What changed in `--json`, and what it costs you.** Every string digline renders
for a program — through `digline compare --json`, `explain --json`, `diff
--json`, `log --json` and every `digline-mcp` tool — now has DEL (U+007F) and the
C1 block (U+0080–U+009F) written as their JSON escapes. Six ASCII characters
where there used to be one character, in values and in keys.

A pipeline that read a control character out of a provider-supplied string — a
tool name, a model id, a finish reason — now reads its escape spelling instead.
Nothing else moves: no key is added or removed, no number changes, and text
without those two ranges is byte-identical.

**Why it had to be the value.** `digline.cli` escaped those two ranges on the
finished JSON text, where a parser cannot tell: `\u009b` and the raw byte are the
same character to `json.loads`. That only ever worked for one front end.
`digline-mcp` hands dictionaries to an SDK that serialises them itself, so
digline never touches those bytes — and a tool name carrying U+009B, which *is*
CSI and opens on a terminal exactly what `ESC [` opens, reached an MCP client
raw. The only surface both front ends share is the value, so that is where the
rule now lives, in `digline.wire`. A third front end inherits it without knowing
it exists.

The trade, stated rather than assumed: a control byte inside text the measured
system chose is not data anybody needs verbatim, and one fact must not read
differently at two front ends.

### Security

- **A tool name could carry a terminal escape onto the MCP wire.** Found by the
  release delta-pass over 0.15.0. All three provider plugins pass any non-empty
  string through as a tool name; `ToolsCalled` records it, and a suite declaring
  `Disclosure(score_metadata={"called"})` put it on the wire, where `digline-mcp`
  had no equivalent of the CLI's `emit()`. No advisory, by `SECURITY.md`'s rule:
  the exposure needed a suite to disclose `called`, and the fix ships before the
  surface was announced.

### Fixed

- **The structural escape rule only ever watched `digline.cli`.** It is now
  enforced over every front end, in two halves: a scan for a direct terminal
  write, and — the half that would have caught the MCP hole, which has no `print`
  in it — a check that the bytes the real serialisers emit carry no raw DEL or
  C1. It found one offender outside the core, released separately as
  pytest-digline 0.1.5.
- **A lone surrogate cost a run that had already been paid for.** One unpaired
  surrogate anywhere in provider text made the whole run document un-encodable,
  so `digline run` ended at exit 64 with **no run file** after every call had
  been billed, and `--resume` replayed the recorded answers and died at the
  identical byte, every time, naming neither the field nor the case. A provider
  chooses that text and no plugin validates it, so it needed no repo access.

  The broken code point is now written as its escape spelling and nothing else
  is touched. `ensure_ascii=True` would also have fixed it, and was refused: it
  escapes every accent and arrow in every recorded reason, in the one artifact a
  human reviews in a pull request. A baseline nobody can read is a baseline
  nobody can review, and that readability is the premise of the whole escaping
  argument.

- **`tests/test_example_caps.py` failed on files that were never committed.** It
  gathered documents with `rglob`, while each example's `.digline/.gitignore`
  excludes `*/runs/`, so anyone who had *run* an example went red after a schema
  bump — and the message told them to commit files that are ignored by
  construction. It asks git now.
- **The strict type gate was blind to newly added symbols.** During the
  delta-pass pyright reported every newly added public name in `digline` as an
  unknown import symbol while names that already existed resolved normally — so
  it was green because nobody had added a symbol, not because it was working.
  `src` is now in `[tool.pyright] extraPaths`, which had listed every plugin's
  source root and not the core's own.

  Two things changed before it cleared — that path, and a rebuild of the editable
  install — and the incident cannot be split between them after the fact; the
  blind state could not be reproduced afterwards by removing the path alone. The
  path is kept because it makes resolution independent of install state, not
  because it was proven to be the cause. `tests/test_type_gate.py` now asks
  pyright to accept names this project exports, which catches the symptom
  whatever causes it next time, and is itself unproven for the same reason.

## 0.15.0 — 2026-09-17

**A tool call nobody named is recorded as one.** digline **0.15.0**, with
digline-anthropic 0.5.2, digline-openai 0.5.1 and digline-bedrock 0.5.1.
`SCHEMA_VERSION` moves to **13** and `OUTPUT_VERSION` stays 1: every
stored document has to be migrated, no `--json` shape breaks, and **no baseline
needs re-promoting**, because nothing here touches an identity or `config_hash`.

**Schema 13 carries two passengers, and the train is full**
([ADR 0014](docs/adr/0014-what-may-ride-a-schema-bump.md) §1: a bump is paid
once).

- **The tool call nobody named.** A provider can hand over a call without the
  name of its tool: none of the three SDKs validates a reply. Until now digline
  either errored the whole case or read the call as a tool named `"None"`. The
  run document now omits `tool` for such a call and writes
  `"tool_absence": "not_reported"`, and the named calls beside it are kept.
  `ToolsCalled` never passes over one. It **fails** where the reply settles the
  mismatch without it, and **errors** where every named call matches. Its
  `called` metadata holds `null` at that position. `ToolCalledWith` judges the
  named calls, as it did. `digline-anthropic`, `digline-openai` and
  `digline-bedrock` record the call this way, with their floors raised to
  `digline>=0.15.0`. See [`metrics.md`](docs/metrics.md#toolscalled) and
  ADR 0018 §1, amended 2026-09-17.
- **Not repaired: a `"None"` already recorded.** A run written before this
  release may hold a tool call recorded as `"None"` that was really a call the
  provider did not name: digline-anthropic 0.5.0 or earlier behind an endpoint
  that omitted the name, or a plain-function target that reported
  `"tool": None`. It cannot be told apart from a tool really named `None`, so
  `digline migrate` neither rewrites it nor refuses the document.
- **The shape line stops misreading a fold of folds.** In 0.14.x, a judged
  check wrapped in `Repeated` in a sampled suite stored the means of its
  judgements where the judgements belonged, and the shape line in `explain`
  read them as judgements. A judge that alternated 0 and 1 read as 0% at the
  extremes, which is the opposite of what it was. A nested `Repeated` did the
  same at `samples=1`, and so did a `--judge-samples` replay of a `Repeated`
  check. Such a verdict is now written with `"sample_means": true` beside its
  `samples`. The shape line leaves it out, counts it, and says its
  per-judgement scores were not recorded; `compare --json full` carries the
  count as `sample_means`. A reference from 0.14.x holds these folds unstamped,
  and nothing can stamp them afterwards. Where your run stamps a check, the
  reference's matching sampled verdicts are left out and counted, not read.
  **Your baselines keep comparing**, and nothing re-promotes. For such a check the
  shape line has no share to show on either side, because the per-judgement
  scores it would read were never recorded. To read a judge's shape, declare
  the check without nesting `Repeated` and run the suite at `samples=1`. See
  [`explain.md`](docs/explain.md) and ADR 0024 §6.5.

## digline-anthropic 0.5.2 — 2026-09-17

- **Changed: a tool call with no name is recorded, not errored.** 0.5.1 made
  such a reply error the whole case, so the named calls beside it were lost with
  it. Now the call is `None` at its position in `tools` and `tool_calls`, the
  document records it as a call the provider did not name, and the named calls
  are judged. See digline 0.15.0 above.
- Requires `digline>=0.15.0`.

## digline-openai 0.5.1 — 2026-09-17

- **Fixed: a function call with no name errored the whole case.** A compatible
  server that leaves `function.name` or `custom.name` out, or sends `null`,
  hands the SDK's `None` to the plugin, which built a call named `""` and
  raised. The call is now recorded as one the provider did not name, and the
  named calls beside it are kept and judged. See digline 0.15.0 above.
- Requires `digline>=0.15.0`.

## digline-bedrock 0.5.1 — 2026-09-17

- **Fixed: a `toolUse` with no name errored the whole case.** The service model
  lists `name` as required, but botocore does not check a reply, and its
  parser drops a `null`. Such a call is now recorded as one the provider did
  not name, and the named calls beside it are kept and judged. See digline
  0.15.0 above.
- Requires `digline>=0.15.0`.

## digline-anthropic 0.5.1 — 2026-09-17

`digline-anthropic` alone. digline stays at 0.14.1, and the other two provider
plugins stay at 0.5.0.

```sh
uv add --upgrade digline-anthropic
```

- **Fixed: a tool call with no name was recorded as a tool named `"None"`.**
  The SDK declares the name required but does not check the reply, so a server
  that leaves it out or sends `null` — a gateway behind `ANTHROPIC_BASE_URL` —
  handed over `None`, and the plugin wrote `"None"` into `tools` and
  `tool_calls` with nothing to notice. `ToolsCalled` judged it as a call to
  `"None"`, and a recorded run kept it. The reply now **errors the case**,
  as it already did on `digline-openai` and `digline-bedrock`: an errored case
  is honest, and a misread verdict is not. Recording a call nobody named — so
  that the named calls beside it can still be judged — needs the document to
  say so, and arrives with the next schema.
- **What it does not do:** repair runs already written. A `"None"` recorded
  by 0.5.0 cannot be told apart from a tool really named `None`, so it is
  left as it is.
- Requires `digline>=0.13.0`, unchanged.

## pytest-digline 0.1.4 — 2026-09-17

`pytest-digline` alone, on its own version line. digline stays at 0.14.1 and
nothing else moves. The floor is now **`digline>=0.14.0`**, because the plugin
reads the calibration case's facts, which that release introduced.

```sh
uv add --dev --upgrade pytest-digline
```

- **A calibration case outside its band is an ERROR row.** It is the plugin's
  unjudged state, and it carries the report's own sentence: *the calibration
  case … scored 1.000000 across 2 samples (…), outside its declared band …*. The
  judged numbers in that run are not measurements, which is what ERROR already
  says and what `digline compare` exits 2 for.
- **A calibration case that moved inside its band fails nothing.** Its only gate
  is the band, and the target was never asked, so a movement there is not a
  check of the system that got worse. Every other row is unchanged.
- **What it does not do:** name the checks whose class declares no `KIND`.
  `digline run` prints that line; the plugin's `--digline-run` does not, and
  [`pytest.md`](docs/pytest.md) says so.

## 0.14.1 — 2026-09-17

**Two corrections from 0.14.0's delta-pass, and no behaviour change.**
digline **0.14.1**, alone: `pytest-digline` 0.1.4 follows it as a named tag,
and the provider plugins and `digline-mcp` do not move. `SCHEMA_VERSION` stays
**12** and `OUTPUT_VERSION` stays 1. No stored document moves, and **no baseline
needs re-promoting**. The example locks stay at 0.14.0: their caps admit 0.14.1,
and nothing in this patch changes what they run.

```sh
uv add --upgrade digline
```

- **A correction to what 0.14.0 promised about the calibration answer, and it
  applies to every suite, not only to calibration.** 0.14.0 said a calibration
  case's `output` and `input` are *never written into a run*. The **fields**
  never are, and that holds. A judge's own `reason` can still quote them: when
  every judgement of a case errors, the samples' reasons are kept verbatim, and a
  judge that replied in prose instead of JSON is refused with its reply quoted —
  which commonly restates the answer and the question. That quote reaches the
  run file, the journal, the complete report and the pytest row, all inside the
  perimeter. **No boundary carries it**: `--redacted`, `compare --json`,
  `explain --json` and the MCP server drop every reason, so nothing crossed and
  there is no advisory. This is not new, and it is not specific to calibration:
  **a judge's reason has always been payload inside the perimeter**, able to
  quote whatever answer it graded, in a suite of any kind. The sentence in 0.14.0
  promised more than digline promises anywhere else, so it is corrected rather
  than enforced. The reason is not scrubbed either, because scrubbing it would
  delete the diagnosis a mute judge gives. A test now pins every boundary sink
  for a calibration case on that path. See ADR 0024 §4.7, amended.
- **A known limit of the shape reading, stated before it is fixed.** In a suite
  with `samples > 1`, a check wrapped in `Repeated` stores the per-answer means
  of its judgements, not the judgements. So `explain`'s shape line for it can
  read **0%** at 0 or 1 for a judge that is always at 0 or 1. The run document
  cannot yet say which verdicts are such folds, so the line cannot leave them
  out: do not read a shape line for a `Repeated` check in a sampled suite. At
  `samples=1` the reading is exact. The fix changes the document, which a patch
  does not do. It is ruled as the first passenger of the next schema bump: those
  verdicts will be left out and counted, never shown as zero. See
  [`explain.md`](docs/explain.md) and ADR 0024 §6.2, amended.
- **A known gap in the MCP server, recorded.** `get_run` and `get_baseline` do not
  mark a judged check, a calibration case, a canary or a re-judged run. Nothing
  is withheld by that; `explain` and `compare` carry each as a fact. Closing it
  is a decision about what crosses a boundary, and it is not taken here. See
  [`mcp.md`](docs/mcp.md).

## 0.14.0 — 2026-09-17

**The judge gets a known point.** digline **0.14.0**, not yet tagged.
`SCHEMA_VERSION` moves to **12** and `OUTPUT_VERSION` stays 1: every stored
document has to be migrated, no `--json` shape breaks, and **no baseline needs
re-promoting**, because nothing here touches an identity or `config_hash`.

**Schema 12 is an open train, and that is a rule rather than a note.** Its first
passenger is `CaseResult.calibration`; `Verdict.scale` and `Run.judge_samples`
are ruled onto the same bump by
[ADR 0024](docs/adr/0024-the-judge-as-an-instrument.md) §9. A bump is paid once
— every stored document migrated, every example cap raised
([ADR 0014](docs/adr/0014-what-may-ride-a-schema-bump.md) §1) — so **0.14.0 is
not tagged until both have boarded 12**, or each of them needs a 13 of its own.

- **The calibration case.** `Case(calibration=Calibration(output=…, check=…,
  low=…, high=…, input=…))` declares an answer you know to be partially correct
  and the band a judge that still has a scale places it in. The target is never
  called for it and only the named check runs; it is in no aggregate
  (`calibration_excluded`, silent at zero), and a movement inside its band is
  shown but never counted as better or worse. When the score lands **outside
  the band**, the headline leads with the calibration clause, the run exits
  **`2`** on `Headline.scale_lost` — with or without a baseline — and it cannot
  be promoted (`UncalibratedRunError`). A regression beside it still exits `1`.
  It exists because a judge that has gone binary is *more* repeatable, not less,
  and a repeatability figure alone would call it perfectly stable.
  `pytest-digline` shows a lost scale as the calibration row's ERROR, with the
  report's sentence, in its release that follows; its floor is raised to
  `digline>=0.14.0`. See the
  [API reference](docs/api.md#casecalibration-watching-the-judges-scale) and
  ADR 0024 §4, amended in §4.8 with what building it found.
- **`digline rejudge --judge-samples M`.** On a replay, each judged check asks
  the judge M times per recorded answer, and the verdicts still record what a
  plain replay records. The judge's own range goes into metadata
  (`judge_samples`, `judge_errored`, and the widest answer's `judge_min`,
  `judge_max` and `judge_answer`) and never onto the noise floor. The run
  records `judge_samples` — the second passenger of schema 12. The range is
  never reported without the calibration result beside it: `rejudge` prints both
  in one sentence on stderr and as `judge_reading` in `--json`. See
  [`rejudge.md`](docs/rejudge.md) and ADR 0024 §5, amended in §5.5.
- **Shape, measured and not yet judged.** Against a reference, `explain` adds
  one line per judged check: the share of its raw per-sample scores at exactly
  0 or 1, beside the reference's share
  (`faithfulness: 97.1% of 208 judged scores at 0 or 1, against 41.3% of 204 in
  the reference.`). `compare --json full` carries the counts as `shape`. There is
  deliberately no sentence saying *more*: that threshold is sized on data and
  added later. Shape is never in the headline and never an exit code. It reads
  a new document key, `"judged": true`, written only on verdicts whose check
  declares `KIND = "judged"` — the third and last passenger of schema 12. A suite
  with a judge gains one key per judged verdict. No score, status or identity
  moves, and no comparison against an older baseline reports a delta. See
  [`explain.md`](docs/explain.md) and ADR 0024 §6, amended in §6.4.
- **New lines on your terminal: `KIND` is optional but no longer unread.**
  0.13.3's documentation said nothing that runs reads `KIND`. That is no longer
  true. From this release, `digline run` names on stderr, on every run, each
  check whose class declares no `KIND`, because the shape reading leaves it out
  and the exclusion must not be silent. Nothing fails; declare `KIND` on the
  class to stop the line. digline's own dogfood suite is the first to be named:
  scout's `agrees_with_mark` and `agrees_on_comment` declare none.
- **The known hole: `FromAutoevals`.** An autoevals scorer that calls a model is
  **neither judged nor announced**. The adapter declares `wrapper` and wraps a
  scorer, not an assertion, so nothing can be read through it: the shape
  reading cannot see that scorer, and no line tells you. Closing the hole needs
  its own decision, on how the adapter declares what its scorer is. It is not
  taken in this release.

## 0.13.3 — 2026-09-16

**A check says what kind it is, and the home stops being a hand-kept list.**
digline **0.13.3**, alone: the three provider plugins stay at 0.5.0,
`digline-mcp` at 0.1.3 and `pytest-digline` at 0.1.3, and no floor moves.
`SCHEMA_VERSION` stays **11** and `OUTPUT_VERSION` stays 1 — no stored document
moves, **no baseline needs re-promoting**.

A patch, by the rule `RELEASING.md` now writes down: between v0.13.2 and this
release one public name is added — `CheckKind` in `digline.core` — and nothing
is removed or renamed, no CLI subcommand, option or exit code moves, and the
schema stays where it was.

```sh
uv add --upgrade digline
```

- **`KIND` on every shipped check.** Each of the 22 checks `digline.core`
  exports declares a `KIND: ClassVar[CheckKind]`: `deterministic`, `judged`
  (`LlmRubric`, `Faithfulness`), `budget` (`CostBudget`, `LatencyBudget`),
  `aggregate` (`Precision`, `Recall`, `Accuracy`, `F1`) or `wrapper`
  (`Repeated`, and `FromAutoevals`, whose scorer may or may not call a model).
  `AssertionBase` and `RunAssertionBase` declare it without a value, so a shipped
  check cannot be `deterministic` by omission; on a check of your own it is
  optional, and nothing that runs, compares or promotes reads it. It is a class
  variable and not a dataclass field, so **no `identity` and no `config_hash`
  moves** — pinned against values computed before it existed, and against every
  committed example baseline, which still pairs and still promotes. The
  *Custom assertions* section of the API reference explains the five values.

- **The home capture carries the commands and the checks.**
  `docs/assets/home/home.json` gains two keys, each with the `source` sentence
  the other keys have:
  - `cli_commands` — every public subcommand of `digline` with its help line,
    in the order the parser declares them, read from the CLI's own
    `build_parser()`;
  - `checks` — every exported check with its `KIND` and the anchor of its card
    in the metrics page.

  The capture refuses to write a list with a hole in it. It stops on a check
  with no `KIND`, a `KIND` outside the five, a check with no card, or an
  argparse that no longer exposes its subcommands.

- **Docs: the guide shows `digline list`.** Chapter 6 lists the five runs it
  has just recorded, above the baseline chapter 5 promoted, before choosing
  which one to promote. It was the one public subcommand the guide never ran.

  The replay that executes the guide now compares run keys by **identity**
  rather than blanking them: the first time a key on the page meets a key a
  command printed, the two are bound for the rest of the page, so one key cannot
  stand for two runs and two keys cannot stand for one. That found two keys the
  page had carried since it was written and no execution produced — chapter 1's
  second run printed the first run's key, and chapter 8's fresh reference named
  a run the page never ran. The first line is gone and the second now names the
  run the page does run.

- **Docs: ADR 0024, *The judge as an instrument*, proposed.** Four
  measurements of the judge — noise and scale, at one point and across the
  suite — written and checkpointed before any code; nothing in it is
  implemented in this release. ADR 0020 §4 gains one sentence: identity decides
  which runs are grouped, and scores never decide identity. `AGENTS.md` and the
  operating-digline skill gain a rule: read what the judge reads before
  measuring how it moves.

- **Releasing: how a version is chosen is written down.** The minor moves when
  something a user relies on stops working as it did; everything that leaves
  existing suites, scripts and stored documents working — fixes, documentation,
  CI and additions — is a patch.

## 0.13.2 — 2026-09-16

**The pages those commands were owed, and a home that was run rather than
typed.** digline **0.13.2**, alone: the three provider plugins stay at 0.5.0,
`digline-mcp` at 0.1.3 and `pytest-digline` at 0.1.3, and no floor moves.
`SCHEMA_VERSION` stays **11** and `OUTPUT_VERSION` stays 1 — no stored document
moves, **no baseline needs re-promoting**.

The honest headline first, because the diff says it plainly: **nothing under
`src/` changed.** A 0.13.2 wheel answers every command exactly as 0.13.1 does,
and a reader who upgrades for the code gains nothing. This is the documentation
0.13.0 shipped without. It is a release rather than a commit because
digline.dev documents the version people install. Since these pages reached
main, the site has shown them for a version nobody can install, and a release
build from v0.13.1 no longer passes.

```sh
uv add --upgrade digline
```

- **Docs: `log` and `register` have the command pages they were owed.** 0.13.0
  shipped both commands and sent the reader to an ADR, which records *why* a
  decision was made and is not a page about how to run something.
  [`docs/log.md`](docs/log.md) and [`docs/register.md`](docs/register.md) are
  those pages: the question each command answers that no other one does — *has
  the model behind my alias changed?* for `log`, *what did a person decide?*
  for `register` — with the shipped output quoted rather than sketched, and the
  README table now links the page beside each command instead of the decision.

  One correction rides inside the first: **"No roll recorded." is scoped to the
  history it was read on.** A store with nothing in it and a store whose runs
  all agree are not the same finding, and the page said so in a sentence that
  read like the second when it meant the first.

- **Docs: ADR 0020 and 0021 amended where the shipped code says otherwise.**
  Three factual corrections, no decision revisited, each dated in the record it
  amends. ADR 0020 §10 drew the reading as a column table and `log_text` prints
  one sentence per span, so the sketch was a draft and the page now quotes what
  shipped. ADR 0021 §3 gave `recorded_at` to the second, and `digline register`
  reads the clock through `host.utc_now_iso()`, which keeps microseconds on
  purpose — truncating once let two runs in the same second share a key. And
  ADR 0021 §8's section of the reading **is windowed**, on each disposition's
  own `recorded_at` rather than on the `created_at` of the run it names: a
  window that closes before a person read a comparison shows the run and not
  the decision about it, and no record said so.

- **Docs: the home of digline.dev is a capture now, and the capture is run.**
  The home carried a console block typed into the page, printed by a version
  three minors old and reproducible by nobody.
  `tools/home_capture.py` replaces it with
  `docs/assets/home/home.json`, written by **running digline** in two throwaway
  git repositories: the guide's first chapter, read out of its own fences so the
  guide cannot drift from it, and a one-line prompt regression that must end
  **red** with at least one case worse or the capture fails — a home that went
  green would put a claim on the page the tool did not make. Every command's
  stdout, stderr and exit code are recorded as they came out, nothing is
  stripped or re-typed, and nothing reaches the network: the provider keys are
  removed from the environment and the proxies point at a closed port. The file
  also records what the installed digline **declares** — its runtime
  dependencies, and its `Requires-Python` range — each beside a sentence saying
  what was read and in which interpreter. CI fails when the capture is not the
  version in `pyproject.toml`, so the page cannot describe a release that is not
  this one.

- **CI: a release is waited for, not retried past.** The consumers of a publish
  used to race the index and fail on a schedule rather than on anything in the
  tree — five times, counted. `.github/await_index.py` asks the one question a
  retry cannot answer: *is this exact file served to this runner?* — and its red
  says which of the two it is, a version still propagating or a project that was
  never published. It runs in each consuming job, because one runner's view of
  the index does not prove another's.

- **Docs:** the README, ROADMAP and SECURITY front doors say what digline is at
  0.13.1 rather than what it was, the adversarial delta-pass before an
  announcement is written down as a standing rule rather than remembered, and
  the README carries the PyPI downloads badge beside the others.

## 0.13.1 — 2026-09-15

**The register, read as the hostile document it is.** digline **0.13.1**,
alone: the three provider plugins stay at 0.5.0, `digline-mcp` at 0.1.3 and
`pytest-digline` at 0.1.3, and no floor moves. `SCHEMA_VERSION` stays **11** and
`OUTPUT_VERSION` stays 1 — no stored document moves, **no baseline needs
re-promoting**.

The honest headline first: **0.13.0 could refuse a register it had written
itself.** Its reader split lines wherever Python's `splitlines()` does — at NEL
and the Unicode line separators as well as at `\n` — and the writer puts those
characters down raw inside a string, so a line digline recorded read back as a
corrupt register. That, and six ways a hostile line defeated the same reader,
are fixed below. All of it comes from the delta-pass over 0.13.0 and the tests
written to close what it found, before any announcement.

```sh
uv add --upgrade digline
```

- **Fixed: a committed register is read as the hostile document it is.**
  `log`, `register` and the MCP `log` all read `.digline/<tenant>/register/`,
  and anyone who lands a pull request writes it. Six ways a line could defeat
  the reader in 0.13.0, each now **refused by name, with its line number, and
  the file left untouched** — the way the journal and the run file refuse
  theirs:

  - `Infinity` in a count, or nesting deeper than a line holds, reached every
    reader as a **traceback** (`OverflowError`, `RecursionError`) — to the MCP
    client as a bug report;
  - a wrong-typed field was **coerced into a different record**: `"worse":
    "false"` read as *worse*, `2.9` regressions as 2, `"exit_code": true` as 1.
    ADR 0021 §5 already said a line this digline cannot read is refused; the
    reader had been converting instead. A refusal names the field and the kind
    of value it held, never the value;
  - a **duplicate key** resolved last-wins, so one line could say `accepted` and
    `rejected` and be read as the second;
  - an integer thousands of digits long, and a line starting with a
    **byte-order mark**, read as a **torn tail** — which also made `register`
    refuse to append, on a false reason. A mark is not a tear, and neither is a
    line that parses into something no writer produces, so none of these is
    forgiven on the last line either.

  And one the tests found on the way: the reader split lines with
  `str.splitlines()`, which also breaks at NEL (U+0085) and the Unicode line
  and paragraph separators. The writer puts strings down raw, so **a register
  digline itself wrote could read back as corrupt**. A register line ends at
  `\n` and nowhere else. Where the register cannot be read, `log` still reads
  the runs and says so, as before; `digline register` is where the named
  refusal is printed.

- **Security:** `log --json` **no longer puts a C1 control character on your
  terminal**. The register is committed, so a pull request writes its strings,
  and a `run.environment` holding U+009B — CSI on its own, the same sequence
  ESC `[` opens — reached stdout raw. `emit()` printed every `--json` document
  unescaped on a premise its own docstring stated: that `json.dumps` escapes
  every control character. **It does not escape DEL or C1.** It writes C0 as
  `\u00XX` and, under `ensure_ascii=False`, which is how every document here is
  built, leaves U+007F and U+0080–U+009F as they came. `emit()` now escapes those
  two ranges itself, at the sink, so every `--json` command inherits it; the
  value a parser reads is unchanged.

  The class predates this release — the premise was written in 0.10.1, beside
  `say()` — and 0.13.0 added a source anyone with repository write access can
  fill. That capability is, in `SECURITY.md`'s words, "already the capability to
  edit `suite.py`, which is code and executes". So no advisory, by
  `SECURITY.md`'s line, on the precedent of 0.10.1 and 0.12.1.

  **It is the third time this family bit, so the rule is now standing rather
  than remembered:** every source of third-party text reaches a terminal through
  `digline.cli.output` — `say()` for a sentence, `emit()` for a document — **by
  construction**. One test enforces it, and it is the one place to look:
  `test_nothing_in_the_cli_prints_except_through_say_or_emit` refuses any
  `print` or stream write in `digline.cli` outside that module. It found one on
  its first run — `digline view`'s start-up line — which now goes through
  `say()` too.

- **Fixed: one unreadable tool call no longer decides a check about another.**
  `ToolCalledWith` errored as soon as *any* call to its tool had arguments that
  were not JSON — even beside a call that matched, in either order — and a call
  that was not a mapping errored the whole trajectory. `digline-openai` 0.5.0
  keeps a non-JSON `function` argument verbatim, so a real provider reaches this.
  An unreadable call — not a mapping, no tool name, or arguments that do not
  decode — is now counted and stepped over: a match elsewhere passes the check,
  and it errors only when nothing readable matched, because then the call it
  needs may be the one that could not be read. The logic dates from 0.12.0.

- **Docs:** `digline.targets.free`'s docstring no longer promises delegation
  "from their next releases"; the OpenAI and Bedrock plugins have shipped it.

## digline-openai 0.5.0 — 2026-09-15

- **Added: the trajectory.** Every tool call reaches `Response.metadata` with
  its arguments, so `ToolCalledWith` judges an OpenAI target. `function`
  arguments are decoded when the model wrote a JSON object and kept verbatim
  when it did not; a `custom` call's free-form input is kept as written. Chat
  Completions returns what the model asked for and stops, so every call is
  recorded `status="not_reported"` with its result `not_reported`.
- **Fixed:** a `custom` tool call was recorded under the name `""` —
  `function.name` was read on a call that has none.
- **Changed: `free()` is a declared price.** It delegates to
  `digline.targets.free`, so a Python suite hashes as its data-suite twin with
  four declared zeros ([ADR 0022](docs/adr/0022-the-declared-price.md) §2). **A
  suite that already used it gets a new `config_hash` on upgrade**: its baseline
  stays comparable and is no longer promotable until a new one is signed.
  **Re-promote when you upgrade**: run the suite once on the new plugin, read
  the comparison, and promote that run as the reference.
- **Added: `gpt-6-astra`**, priced from the list read on 2026-09-11 — in the
  repository since digline 0.10.0, on the index for the first time.
- **Known: cache writes are undercounted, in the good-news direction.** openai
  3.13.0 reports `prompt_tokens_details.cache_write_tokens` and GPT-5.6 and
  later bill them, but whether they sit inside `prompt_tokens` is **unmeasured**,
  and each guess misprices. So the plugin still reports zero, and a call that
  writes a cache costs more than the run says. `CACHE_WRITES_ARE_INSIDE_PROMPT_TOKENS`
  is `None` until the live test that measures it — three calls, caching off as
  the baseline — has been run; this is not fixed.
- Requires `digline>=0.13.0`.

## digline-anthropic 0.5.0 — 2026-09-15

- **Added: the trajectory.** Every `tool_use` and `server_tool_use` block
  reaches `Response.metadata` with its input, so `ToolCalledWith` judges an
  Anthropic target. A client-side call is recorded `status="not_reported"` —
  the tool runs after the reply. A server tool's outcome is read from its result
  block in the same reply: an error records `status="error"` and the provider's
  `error_code`; a success records `status="success"` and its payload as
  `not_recorded`, because search pages and code output would push the answer
  over the recording ceiling with them.
- No `free()`: Anthropic hosts every model it serves, so there is nothing to
  delegate.
- Requires `digline>=0.13.0`.

## digline-bedrock 0.5.0 — 2026-09-15

- **Added: the trajectory.** Every `toolUse` block reaches `Response.metadata`
  with its input (a non-object input as canonical JSON), so `ToolCalledWith`
  judges a Bedrock target. A client-side call is recorded
  `status="not_reported"`. A server tool with a `toolResult` in the output
  records `error` with **the error text** — Converse carries words where the
  other providers carry a code, and they are the only diagnostic — or `success`
  with its payload `not_recorded`; without the `status` AWS documents for Nova
  and Claude only, neither is claimed. Read from botocore's service model; not
  yet checked against a real server-tool reply.
- **Changed: `free()` is a declared price**, delegating to
  `digline.targets.free`. **A suite that already used it gets a new
  `config_hash` on upgrade**: its baseline stays comparable and is no longer
  promotable until a new one is signed. **Re-promote when you upgrade**: run the
  suite once on the new plugin, read the comparison, and promote that run as the
  reference.
- Requires `digline>=0.13.0`.

## digline-mcp 0.1.3 — 2026-09-15

`digline-mcp` alone, on its own version line, one tag after the digline it
imports from: digline stays at 0.13.0, the provider plugins at 0.4.0 and
`pytest-digline` at 0.1.3.

```sh
uv add --upgrade digline-mcp
```

- **`explain` and `log` join the surface, which moves once from six tools to
  eight** — [ADR 0020](docs/adr/0020-the-reading-across-runs.md) §9, amending
  ADR 0011 §1. `explain` is `digline explain --json` — the fact list and the
  exit code, composed once in the host so the two front ends cannot read one
  run differently — and it takes no locale, because the list ships no prose.
  `log` is `digline log --json`, register included, and carries no exit code.
  Neither writes, and nothing that writes joined them: `promote`, `migrate`,
  `view`, `report` and the register's writer stay absent.
- **Requires `digline>=0.13.0`.** The two tools import names that first ship in
  digline 0.13.0, so they ship in the release after it, with the floor raised
  to it: a floor cannot name a release that does not exist yet, which is the
  shape ADR 0017 §11 gave `prepare` and `measure`.

## 0.13.0 — 2026-09-15

**The ledger.** digline **0.13.0**, alone on this tag: `digline-mcp` stays at
0.1.2 and `pytest-digline` at 0.1.3, and the three provider plugins stay at
0.4.0 here and follow in their own 0.5.0, which needs this release.
`SCHEMA_VERSION` stays **11** and `OUTPUT_VERSION` stays 1 — no stored document
moves, no `--json` shape breaks, and **no baseline needs re-promoting** unless
you declare a price.

Four strands, and they are one question asked of a run from four sides: what
answered, what it cost, what it did, and what a person decided about it.

- **The reading across runs, and the human's memory of a verdict.**
  `digline log` ([ADR 0020](docs/adr/0020-the-reading-across-runs.md)) reads
  which model answered down a suite's stored runs, and names each absence
  rather than collapsing it. `digline register`
  ([ADR 0021](docs/adr/0021-the-register.md)) keeps what a person decided about
  a comparison, committed like a baseline — until now `compare` answered and
  the decision lived in whatever commit message mentioned it.
- **The declared price** ([ADR 0022](docs/adr/0022-the-declared-price.md)). A
  data suite can now describe what an OpenAI-compatible endpoint, a gateway or
  a self-hosted model actually charges, so a `CostBudget` stops measuring
  somebody else's prices. The price enters `config_hash`, which is why
  `promote`, `view` and `rejudge` now take `--target`: a multi-target suite
  names what it signs.
- **An echoed id is not a verified identity, and a withheld one is not a
  match.** The seventh absence: an endpoint that returns the requested id as the
  model that answered has identified nothing, and `compare`, the report,
  `explain` and `log` say so. And a comparison no longer reads *the same
  configuration* over an answering model it withheld.
- **The trajectory, for anyone using the three SDKs.** 0.12.0 recorded a
  trajectory only a plain-function target could fill. This release gives a
  provider plugin the words for what it cannot see — `not_reported`,
  `result_absence`, `digline.targets.ToolCall` — and the 0.5.0 plugins that
  follow fill it for OpenAI, Anthropic and Bedrock.

**What it costs you, in order.** Nothing, for a suite that declares no price.
Declaring one moves `config_hash` once: the old baseline stays comparable, and
the first run under the declared price is the one to read and promote. A Python
suite priced with `digline_openai.free()` or `digline_bedrock.free()` moves once
too — not on this upgrade, but on the plugin's 0.5.0, which is where the window
named below closes. A document recorded with the 0.5.0 plugins can carry
`not_reported`, which 0.12.x refuses by name: read it with this digline or
newer. The examples' cap moves to `<0.14` and their floor does not.

```sh
uv add --upgrade digline
```

- **Fixed:** `compare` and the report **no longer say "the same configuration"
  over an answering model they withheld**. At a named endpoint — an
  OpenAI-compatible aggregator, a corporate gateway, a self-hosted server
  behind `base_url` — `resolved_model` is a perimeter field and is withheld
  inside the comparison, so every declared field can match while the model
  behind the endpoint changed. The headline read that as *"answered under the
  same configuration as the reference"*: a withheld identity read as
  confirmation. It now says *"the same declared configuration; what answered is
  withheld, so whether the model changed is not known."* Nothing leaked, and
  still nothing does — the value stays withheld and the sentence reveals nothing
  about it; the report simply stops asserting what it does not know. Found by
  the first external run of the TOML quickstart, against an OpenAI-compatible
  aggregator.

- **Added: `[target.pricing]`, what the endpoint actually charges** —
  [ADR 0022](docs/adr/0022-the-declared-price.md). A data suite pointed at an
  OpenAI-compatible aggregator, a corporate gateway or a self-hosted model
  priced every call from the plugin's own list, so a `CostBudget` measured
  somebody else's prices; `pricing` was refused as an object. Four per-million
  rates under a provider target are data, and now declarable. The declared price
  replaces the plugin's entry for the model, the run records
  `pricing = "declared"` and the rates, and a Python suite declares the same way
  with `override()`.

  **A declared price enters `config_hash`**, because the rate is the ruler a
  `CostBudget` reads cost on, not a property of the system: declaring or
  changing one makes the baseline comparable and not promotable. A suite that
  declares no price hashes exactly as before, and no stored run or baseline
  moves. At a named endpoint the rates are withheld, and **that withholding is a
  latch, not a constraint** — the value never prints, but the hash narrows it; a
  rate you cannot afford to narrow belongs in a Python suite, or at an unnamed
  endpoint.

  One pair disagrees for a window, and it is named here so nobody finds it: a
  Python suite that prices a hosted model with `digline_openai.free()` or
  `digline_bedrock.free()` still hashes as it did, while its data-suite twin
  with four declared zeros hashes with the declared price. The two forms agree
  about that suite from `digline-openai` 0.5.0 and `digline-bedrock` 0.5.0,
  whose `free()` delegates to `digline.targets.free`; with an older plugin the
  window stays open. `digline-anthropic` has no `free()` to delegate. Closing it
  moves that suite's hash once, so **re-promote when you upgrade** the plugin.

- **Added: a provider's tool calls reach the record, and what the provider does
  not report is named** — [ADR 0018](docs/adr/0018-the-recorded-trajectory-and-the-agent-under-test.md)
  §1, amended. A provider plugin sees the model *ask* for a tool and nothing
  after: the tool runs later, in the application. So `ToolStatus` gains
  **`not_reported`** — *the provider never reports a status for a client-side
  call; the call may have succeeded or failed, and the document does not
  know* — and `RecordedToolCall.result_absence` says why a result is empty:
  `not_reported` for a client-side call, `not_recorded` for a server tool's
  successful payload, which is bulk. A failed server tool records its error.
  An assertion may assert on the tool and its arguments, and never on a status
  or a result nobody reported. `Completion` gains `tool_calls` beside `tools`,
  built from `digline.targets.ToolCall`.

  **No schema bump, and an old reader refuses rather than misreads.** 0.12.x
  rejects a document carrying `not_reported` by name — *RecordedToolCall.status
  must be 'success' or 'error', got 'not_reported'* — so read runs recorded with
  the 0.5.0 plugins with this digline or newer. Every document 0.12 wrote reads
  as it did, and a plain-function target that leaves `status` out still records
  `success`.

- **Fixed: `promote`, `view` and `rejudge` take `--target`.** `run --target`
  could choose among a `suite.py`'s targets and `promote` could not, so a
  multi-target suite could sign a run made against one system as the reference
  for another, with nothing in the promotion saying which. The declared price
  made it visible, because the hash now depends on the target; the flag has
  `run`'s meaning, and a data suite, which has one target, refuses it.

- **Added: `digline log`, which model answered, read down a suite's stored
  runs** — [ADR 0020](docs/adr/0020-the-reading-across-runs.md). For each side,
  target and judge, the reading shows spans of the same sent model and the same
  answering model, and the **rolls** between them. A roll is only one thing: the
  same sent model, recorded answering as a different model. A changed sent model
  is somebody editing the suite, and a roll across runs that recorded nothing
  carries a window — the last run that recorded the old model, the first that
  recorded the new one — and never a date inside it.

  Real history is mostly absence, so the absences are named rather than
  collapsed: *declared no configuration*, *several judges; no single answering
  model*, *withheld at a named endpoint*, *no answering model was reported*, and
  *not recorded* for a document that does not name the digline that wrote it —
  which stays undated, because the dependency pin at its `git_commit` is a
  second record read off a tree that was commonly dirty — and *echoed*, where the
  endpoint returned the requested id as the model that answered. That last one
  is an absence disguised as a presence, stated as a fact and never as a
  diagnosis: an honest provider may legitimately echo, and an echo cannot be one
  side of a roll. Where what answered is not identified the reading says the
  canary is the only instrument that sees behaviour. Files the scan could not
  read are counted. A replay is never counted as a sighting of the target,
  because it asked the target nothing.

  **The reading reads no score, and its types have no field for one**: a roll
  is declared by the record and never deduced from numbers moving, which is the
  canary's job in `compare`. The configuration is redacted inside the fold, so
  the answering model behind a named endpoint reaches no rendering — and the
  cost is stated: a roll there cannot be declared at all. `log` is **never a
  gate**: it exits 0 whatever it finds. Checked against the dogfood's real
  store, it says what that store can say: *No roll recorded*, over three
  sightings and twelve runs that recorded nothing.

- **`compare`, the report and `explain` say when an endpoint echoed the
  requested id.** Where the run being compared recorded the id it sent as the
  model that answered, the headline adds *"the endpoint returned the requested
  id, `gpt-5.6-sol`, as the model that answered, so which model answered is not
  identified; only a canary sees whether its behaviour changed"*, `compare
  --json` carries `target_echoed`, and `explain` carries the tally `echoed` — the
  fourth amendment to ADR 0012 §3's closed list. It moves no exit code. Behind a
  named endpoint it is never said, because the answering model is withheld there
  and *echoed* would disclose it. `OUTPUT_VERSION` stays 1.

- **`runs_json` carries each run's aggregate verdicts**, the column `digline
  view`'s grid already shows — `name`, `assertion_id`, `status`, `score`,
  `threshold` and `tolerance`, and nothing else a verdict carries. Its one
  caller is the MCP `list_runs` tool, so the machine surface an agent reads is no
  longer thinner than the one a person does. An added key: `OUTPUT_VERSION`
  stays 1.

- **Added: `digline register`, and the register it writes** —
  [ADR 0021](docs/adr/0021-the-register.md). `compare` answers and then forgets;
  a rejection lived only in whatever commit message mentioned it, and named no
  run. `digline register --run KEY --disposition accepted|rejected|unsure`
  records what a person decided about a comparison, as one line under
  `.digline/<tenant>/register/<suite>.jsonl`, **committed like a baseline**.
  The disposition is mandatory. The line carries the verdict the person was
  looking at — computed by the gate's own comparison, with the digline that
  computed it — as **counts and keys only**: no case id, no sentence, no free
  text, no author. The reason goes in the message of the commit that adds the
  line, which the run key in it now joins to its run.

  The register is only ever appended to: a changed mind is a second line. An
  incomplete last line is stated and never appended after; a corrupt line
  anywhere else is refused by name and the file is left alone; the format has
  its own version and no migration. A generated `.digline/.gitattributes` merges
  it by union, so two branches that each record keep both lines. `digline log`
  shows it beside the story of the alias — and because it is committed, it is
  there on a clone that has no runs at all. The decision journal of ADR 0019
  stays the machine's memory, ignored by git; the register is the human's.

- **`AGENTS.md` and the `operating-digline` skill: a disposition is a person's
  too.** Never recorded on an agent's own initiative, and never on a schedule.

- **`examples/operator/` gains a policy, a judgment seat and a decision
  journal** — [ADR 0019](docs/adr/0019-the-reasoning-operator.md). The loop's
  classification does not move: `draw`, `drift`, `structural` and
  `system-error` are decided exactly as before, and four tests still hold them.
  What is new is what happens after it. `decide.py` reads a `[policy]` table in
  `operator.toml` and decides whether the classification wakes anybody, and a
  decision that holds a cycle **names the clause that held it** — a reason that
  cites no clause is the model's opinion, and there is no branch that produces
  one. A clause may only narrow: it holds, it never wakes, and three floors
  refuse it by name — a canary that moved, the stopping rule mid-cycle, a run
  that could not be judged.

  Every decision is appended to `.digline/<tenant>/decisions/<suite>.jsonl`,
  gitignored and append-forever, holds most of all: a hold nobody records is
  indistinguishable from a cycle that never ran. `answer.py` is where a person
  says later whether they would have wanted waking. The probe grows a second
  negative — can this identity write the policy it exercises, reported
  `enforced`, `unenforced` or `inconclusive` rather than as a collapse, because
  on an ordinary checkout it simply can — and a fourth check: the
  `policy_digest` a cycle reports must be the digest of the policy on disk.
  `AGENTS.md` and the `operating-digline` skill carry the rule in one paragraph:
  a policy is approved in a diff, like a baseline, and never edited by what
  exercises it.

  **Nothing under `src/` changed.** No `SCHEMA_VERSION`, no `OUTPUT_VERSION`, no
  plugin floor, no baseline re-promoted, and a fork with no `[policy]` table
  escalates exactly as it did.

- **`examples/operator/`: `cycle.json` moves from format 3 to 4**, because a
  cycle now carries the tenant, the `policy_digest` it was measured under and
  the probe's policy wall — and `decide.py` refuses a cycle below 4 by name
  rather than deciding about one on a guess. A forked loop writes format 4 on
  its next run and alerts already written are untouched, but the new seat and
  dossier cannot read a format-3 cycle. The decision arrives beside it as its
  own file, `decision.json` at `DECISION_FORMAT` 1. The captured alerts were
  regenerated through the new path, and a third joined them: `held` is the
  **same cycle** as `drift`, decided under the policy, so the two documents
  differ in nothing except what a declared policy did about an identical
  measurement.

- **Fixed:** the operator example's workflow **lost the decision journal between
  cycles**, which switched `max_cycles` off without a word. The journal is
  gitignored and a hosted runner starts empty, so every scheduled cycle read an
  empty history, every streak counted from zero, and a clause allowing two
  cycles held the tenth. The workflow now carries the journal as an artifact,
  restored from the newest one uploaded rather than from the last green run. A
  journal that exists and cannot be restored is **not** an empty one:
  `decide.py --streak-unknown` says so, and a clause with `max_cycles` does not
  hold on a streak nobody can count. Found by the ledger's reconnaissance, in
  the example as published; the dogfood had already carried the journal, and
  swallowed a failed restore the same way.

## 0.12.1 — 2026-09-13

digline **0.12.1**, alone: the three provider plugins stay at 0.4.0,
`digline-mcp` at 0.1.2 and `pytest-digline` at 0.1.3 — every fix here is in the
core, and each of those readers inherits it. `SCHEMA_VERSION` stays **11** and
`OUTPUT_VERSION` stays 1: no stored document moves, **no baseline needs
re-promoting**.

Two security fixes and three correctness ones, all five **found by the release
delta-pass over 0.12.0's own new surface** — the standing rule in
`RELEASING.md`, run before the announcement round rather than after it. The
surface the pass was convened for came back clean: a tool call's name, its
arguments and its result are printed at no sink at all, and no `Disclosure`
reaches them. What it found instead was older than the release it was auditing.

```sh
uv add --upgrade digline
```

- **Security:** a **perimeter field no longer crosses a boundary inside a
  comparison**. `base_url`, `fingerprint`, and `resolved_model` at a named
  endpoint are withheld from a redacted document — 0.8.1 established that, for
  the reason ADR 0005 §2 gives: a custom endpoint describes the *client's own
  topology*, and `acme-legal-assistant.internal.bank.example` is a customer
  name. `config_deltas()` read `SystemConfig.values` raw, so the same field
  walked out of the **delta** instead of the projection.

  The reach is what makes it worth a fix rather than a note. `compare --json`
  ships these deltas to a CI log, and **`digline-mcp` returns the same object to
  a model** — so one server answered two ways about one run: `get_run` reported
  `withheld: ["base_url"]` while `compare` handed over the value. It travelled in
  both `--json` modes, not only `full`. `config_json`'s own docstring asserted
  the opposite ("a withheld field carries no value to print in the first
  place"), true only when both runs had already been redacted, which is the
  `report --redacted` path and not this one.

  Both sides now go through `redacted()` **inside `config_deltas`**, so `diff()`
  inherits it and the door closes once. It needed no new rule: reducing first
  turns a perimeter field into a withheld one, and the existing rule 3 already
  answers `unknown` for those — the value goes, the question is answered
  honestly, and a model id still travels in clear because it is a measurement.
  A marker is now driven through `compare_json` and `diff_json`, in both modes,
  which is the surface the boundary suite had never driven.

  Affected: **digline >= 0.6.0, < 0.12.1**, where a comparison or a diff is read
  over MCP — or from `--json` — and `target_config` carries a perimeter field,
  which means a target with an explicit `base_url`. Filed as a GitHub Security
  Advisory, **Low**: it shipped, so the rule in `SECURITY.md` says advisory
  rather than changelog line, and the exposure is a hostname to a reader who
  already has the run.

- **Security:** `digline report` **with no `--out` no longer puts a control
  character on your terminal**. It prints the document to stdout, `emit()`
  deliberately bypasses the sanitiser, and its reason said why: the values are
  "already HTML-escaped where they are rendered". They are — and `html.escape`
  covers `& < > " '`, which does nothing at all to `0x1b`. A judge's `reason`
  quotes what a model wrote, so an answer carrying `\x1b[2K\r` forged a line
  over the one above it: in the probe that found this, *"digline: Nothing got
  worse."* appeared under a run that was red.

  0.10.1 closed this class at `say()` and missed `emit()`. The fix is in the
  escaping and not in a check for a tty: C0, DEL and C1 become **numeric
  character references**, so the bytes are safe at a terminal and a browser
  still resolves them to the inert characters the model actually sent. One
  document, whether it is piped to a file or read on a screen. No advisory, by
  `SECURITY.md`'s line — the class predates this release and the fix is
  reported here, where it happened.

- **Zero telemetry, pinned properly.** `examples/langgraph` pinned two of the
  four names LangSmith consults and said so in three places. It reads the first
  non-empty of `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2`,
  `LANGSMITH_TRACING`, `LANGCHAIN_TRACING` — and the one left unpinned was the
  *first* of them, so a single variable defeated both pins. All four are now set
  in both workflows, the claim is corrected wherever it shipped, and the test
  asserts four names in two files rather than two names in one.

  The sharper half: this suite runs every example's whole cycle on each push
  through a subprocess that **inherited the ambient environment**, and two
  examples import `langsmith` transitively. Anyone who uses LangSmith has a
  tracing variable and a key exported, so digline's own tests could ship runs to
  a third party from a developer's machine — pins in two CI jobs, and neither
  was the job that runs on every push. The fixture now scrubs those names.
  Present since `examples/langchain`, not new here.

- **Fixed: an honest zero-call run can be re-judged.** A target that reports *the
  model called nothing* has measured something, and `ToolsCalled` scores it. The
  record collapsed that into *nobody reported*, so such a run scored `fail` when
  it was measured and was **refused** when it was replayed — with a sentence
  saying the target reported none, which was false of the run it described.
  `RecordedResponse.tool_calls` is now `tuple | None`: absent where nothing was
  reported, `[]` where zero calls were. Additive on read — `[]` is a shape
  0.12.0 never wrote — so no schema bump and no migration. ADR 0018 §1 carries a
  dated correction rather than a silent edit.

- **Fixed: a corrupt trajectory is refused by name.** A `tool_calls` holding
  anything but mappings raised `AttributeError`, which is not a `ValueError` and
  escaped the CLI's handlers as a traceback. The writer had always refused those
  shapes in a sentence; the reader does now too.

## 0.12.0 — 2026-09-13

**The agent under test.** digline **0.12.0** with **digline-mcp 0.1.2**: the
three provider plugins stay at 0.4.0 and `pytest-digline` at 0.1.3, neither
needing a floor move. `SCHEMA_VERSION` moves to **11** and `OUTPUT_VERSION`
stays 1 — every stored document has to be migrated, no `--json` shape breaks,
and **no baseline needs re-promoting**, because nothing here touches
`config_hash`.

**The trajectory is recorded, and a gate that silently was not one becomes
one.** `SCHEMA_VERSION` moves **10 → 11**, and the reason is not the feature it
looks like. A suite holding `tools_called` could never be re-judged: `Replay`
rebuilt a `Response` from the recorded answer, `RecordedResponse` had no field a
trajectory could live in, so the assertion read an empty mapping, took its
*nobody reported* branch and **errored**. That is precisely the failure ADR 0015
§1 named when it made `cost_usd` and `latency_ms` ride the record — same defect,
one door over, and nothing in the test suite paired the two to notice.

So `RecordedResponse` gains `tool_calls`: the tool, its arguments as canonical
JSON, what the tool returned, and whether it failed. It rides *there* rather
than anywhere else because that structure is already payload by construction —
`redact()` drops it whole, `digline.wire` does not know its name, and
`promote_baseline` strips it — so a tool argument, which is the end company's
data by construction, inherits every one of those sentences and adds no new
mechanism. Recording stays behind `record_responses`, still off by default.
`Replay` now hands the trajectory back, and a fifth refusal joins ADR 0015 §6's
four: a suite that judges a trajectory over a run that recorded none is refused
by name, before a judge is paid, rather than quietly erroring the check.

**`ToolCalledWith`**, the assertion ADR 0004 said would have to bring the
arguments with it. `ToolCalledWith(tool="lookup", arguments={"order_id": "4711"})`,
with `match="exact"` or `"subset"`. `ToolsCalled` is untouched and still owns the
order. Nothing the model sent reaches the verdict: the score metadata carries
`arguments_matched` and `arguments_expected`, both counts, so nothing has to be
declared and no reviewer has to notice that it should have been.

**`resumed_at` rides as the second passenger**, pre-vetted by ADR 0017 §11 and
waiting for a bump something else forced. Both passengers are checked against
ADR 0014 §1 in ADR 0018 §3, the migration `10 → 11` writes nothing, and
`_NON_ADDITIVE` gains no row.

**What it costs you, in order.** Every stored document must be migrated —
`digline migrate` per suite — and every example cap moved from `<0.12` to
`<0.13`. No baseline needs re-promoting: none of this touches `config_hash`. A
digline behind this one meets a schema 11 file and refuses it, correctly, saying
to upgrade rather than to migrate.

**Five lines the report has been missing.** A check whose measured band covers
its own threshold is now **named** — it passed or failed by which samples were
drawn, and a reader shown it as a clean pass has been told more than was
measured. It carries a `Headline` field and gates nothing; the exit codes do not
move. `explain` now **opens** with a judge that changed, before any number,
instead of mentioning it last under the counts it invalidates. A diff says at its
head how many differences sit inside both runs' intervals, so *no claim can be
made* about them arrives with the counts rather than after them. A `cost_budget`
that passes on the fold now says how many individual calls went over the cap and
what the worst one was. And a check that errored because its samples disagreed
says which three ways they went — two directions is disagreement, three is a
judge that is not measuring one thing, and `spread` prints the same figure for
both.

**A tenth example: an agent under the gate.** `examples/langgraph/` puts a
LangGraph agent with two tools under digline, judged on **what it did** — which
tools, in what order, with which arguments — rather than on what it wrote. The
tools execute for real and only the model is scripted, so no key and no network
are needed; `create_agent` is the current entry point, since
`langgraph.prebuilt.create_react_agent` is deprecated and goes away in v2. The
target records a projection rather than the message list, because LangGraph
mints `ToolMessage.id` as a uuid4 with no way to pin it and a baseline built on
one would churn every run. `langsmith` is a hard dependency of `langchain-core`
and the workflow pins its tracing off explicitly rather than trusting the
default.

**`digline-mcp` 0.1.2 moves onto the host composition, and gets the journal for
free.** The `run` tool called `execute()` and `write_run()` itself, which meant
journalling was wired in one front end and not the other — so a killed
MCP-launched run left nothing to finish while a killed CLI one left a journal.
It now sits on `host.prepare()` and `host.measure()`, the same pair the CLI
sits on, which is what ADR 0017 §11 said would happen in the release *after* the
one that built them: a floor cannot name a version that does not exist yet.

It gains **no `resume` verb**, and that is a decision rather than an omission —
resuming without the acknowledged call count would be a second way to spend
money, which is the one thing ADR 0011 §2 refuses. One consequence falls out
and is worth stating: with `resume=None` every refusal `prepare` carries lives
on a branch this never takes, so the error translation needs nothing added.
Its floor rises to `digline>=0.11.0` — raised by hand as well as held by the
gate, because a names-based gate cannot see a widened *field*, which is the
trap `pytest-digline`'s floor comment already records.

**A check that trips the agreement floor now records four numbers it used to
throw away.** Worth knowing if you diff run files: a verdict that errors because
its samples disagreed carries `samples`, `agreement`, `errored_samples` and
`scores` in its score metadata, where before it carried nothing at all. That is
what lets the reading say *which three ways* the samples went, and it is the one
check a reader most needs explained. All four are numbers, so all four cross a
boundary on their own merit. A suite that never trips the floor writes the bytes
it wrote before.

**A forged journal record is refused before the journal opens.** From 0.11.0's
delta-pass. `execute()` has always refused a `done` naming a case the suite does
not declare — it is an invariant of the driver — but on a resume that refusal
arrived *after* `open_journal`, so a journal holding a record for a case nobody
declared cost an empty leg file per attempt and answered in a `ValueError`.
`prepare()` now refuses it by name, with the journal exactly as it was and no
call made, which is what ADR 0017 §6 promises for every other input on that
list.

**The operator proves the wall each cycle.** `examples/operator/loop.py` used
to trust that `promote` is absent from its surface. Now it checks, before it
compares anything, with two operations under its own credentials. It calls
`promote` by name on the MCP server and expects *unknown tool*. Beside that, it
writes its own cycle file. Refusal alone proves nothing: an identity refused
everything is refused `promote` too.

The outcome uses digline's own trichotomy:

- **intact** is one log line;
- **collapsed** is any answer but *unknown tool*, a refusal included, because on
  that surface the wall is the absence. It opens a high-severity issue, and
  anything written under the baselines is rolled back before the comparison
  reads them;
- **inconclusive** is a different issue: the instrument is down.

`cycle.json` carries the probe, and `cycle_format` goes to 3. The two captured
alerts were regenerated with it: the same scores, new run keys, and a probe line
in layer 2.

The probe proves the wall only for the identity that ran it. The push probe a
deployment runs against its own protected branch is documented in `DESIGN.md`,
not exercised: an example has no protected remote. `AGENTS.md` and the skill
carry the rule in one line, and `test_agents.py` holds it word for word in both.
Nothing in `src/` or in `digline-mcp` moved. Its `promote` is still absent, and
no disabled one was added to test against.

**`docs/rejudge.md` says how to tell whether a run recorded its answers.** Look
at the data, because no field restates it. A case that recorded carries a
`responses` list with an `output` per sample. A redacted document keeps one
`{"withheld": true}` per sample, so the count survives. A run that recorded
nothing has no `responses` key.

**An errored sample counts against agreement, never for it.** This was found
while writing documentation the code refused to support. The documentation was
a table of what each `min_agreement` floor can catch, and the code would not
make its `3/5` row true.

Until now `error` could be the majority of a sampled check like any other
status. Four samples that could not judge beside one pass therefore met a floor
of `4/5`, and the check passed on the single vote that was judged. At `3/5`,
three errors beside one pass and one fail passed at a mean of 0.5. No ADR ever
decided that. ADR 0006 §12 now decides the opposite: only `pass` and `fail` can
be the majority, and an errored sample sits in the denominator and never in the
numerator. Those votes are now `error`, and the reason says which side an error
counts on.

A vote with no errored sample agrees exactly as it did, so no run without one
moves. That covers the classifier, the brief fixtures, and the 144-case scout
run of 2026-09-11. A stored run keeps what it recorded. The same answers folded
under this release are an `error`.

§13 is the table that started it, in the guide and in `as_agreement` too. At
five samples, `3/5` binds only when an errored sample splits the vote, `4/5`
binds on a genuine 3–2 split, and `5/5` is unanimity. Nothing is refused for
reaching too little, so a floor is chosen knowing its reach.

## 0.11.0 — 2026-09-11

**The journal.** digline **0.11.0**, alone: the three provider plugins stay at
0.4.0, `digline-mcp` at 0.1.1 and `pytest-digline` at 0.1.3. `SCHEMA_VERSION`
stays **10** and `OUTPUT_VERSION` stays 1 — no stored document moves, no
`--json` shape moves, **no baseline needs re-promoting**, and a completed run is
the file it has always been.

```sh
uv add --upgrade digline
```

### A killed run is finished, not paid for twice

A run is written once, at the end. A 144-case suite at five samples — 720 calls,
about four dollars — was killed mid-flight by a supervisor outside digline, and
everything went with it: seven hundred paid calls, a judged run that existed
only as objects in a process, and nothing on disk.

digline now keeps a **journal** beside the run as it goes. One record per case,
flushed and `fsync`ed before the next case starts, under
`.digline/<tenant>/runs/<suite>/.pending/<run key>.<leg>.jsonl` — the same
directory the runs live in, covered by the same generated `.gitignore`, holding
exactly what the finished run file would hold and nothing more. A suite that
does not record its answers does not journal them either. It is deleted the
moment the run file exists.

```sh
digline run --suite eval/suite.py --resume
# 112 of 144 cases × 5 samples = 560 calls to the target; 32 cases already judged
```

No key resumes the most recent unfinished run; `--resume KEY` names one. A plain
`digline run` never resumes and says on stderr that a journal is pending, so
paid calls are not abandoned by accident; `--resume` with nothing pending
refuses rather than quietly starting a full one.

Each leg is a file of its own, created with `O_CREAT|O_EXCL`. That is the whole
concurrency story and it needs no lock: a second process resuming the same run
is refused by name, and the process this feature exists for is one that was
*killed* — a lock it could not release would block the very rescue it was meant
to protect.

**A resumed run carries no marker, because there is nothing to mark.** It keeps
the `created_at` of the run it finishes, lands at that run's key, and is the
document the kill prevented — byte for byte, which is asserted rather than
hoped. What makes that legitimate is the refusal list: a resume stops, **before
the first call of the new leg**, when `config_hash`, the cases, the declared
artifacts, `target_config`, `judge_config`, `record_responses`, `git_commit` or
the digline version has moved. That list is not a collection of good ideas — it
is exactly the set of facts the run document asserts. Half a run under one
prompt and half under another is not a run.

**An alias that rolled between the halves errors instead of being averaged.**
What the provider said answered is journalled as it is learnt and given back to
the target and the judges on resume, so a model that changed across the seam
raises on the first call of the new leg exactly as it would have raised on the
next call of the old one: that case errors, the run is still written, and it
exits 2 and cannot be promoted (ADR 0005 §8).

**Errored cases are retried by default**, and that closes a second loss this
release was not opened for. A target that raises at sample 4 of 5 errors its
whole case — correctly, since a partly-sampled case would be a weaker
measurement wearing the declared suite's name — and an errored verdict exits 2
and cannot be promoted. So a 529 that outlived the SDK's own retries used to
cost the price of the whole suite. The rule in the driver is unchanged; what
changed is the remedy, which is now `--resume` re-paying for that one case.
`--keep-errors` keeps them as journalled.

For a script that drives digline: `digline.host.prepare()` decides what a launch
is and refuses a resume that would not be one, at no cost, before anything is
called; `digline.host.measure()` opens the journal, runs, writes the run and
deletes the journal. `execute()` gained `done=` and `on_case=` and still knows
nothing about the store. `digline run --json` gained `resumed` and `reused` —
facts about the launch, not about the run, which is why they are there and not
in the document.

The reasoning in full is
[ADR 0017](docs/adr/0017-the-journal-and-the-resumed-run.md).

**The MCP `run` tool does not journal yet.** Both front ends will sit on the
same host composition, but `digline-mcp` declares a floor — `digline>=…` — and a
floor cannot name a release that does not exist yet, so its call site moves in
the `digline-mcp` release that follows this one. It gains no `resume` verb
either way: that collides with its acknowledged call count rather than extending
it. A killed CLI run leaves a journal today; a killed MCP-launched one does not.

### The examples' cap moved, and the floor did not

Every example now reads `digline>=0.9,<0.12`. Nothing about the format required
it — schema 10 documents are read the same either side of this release, so the
floor stays where it was and no example migrates anything. What required it is
arithmetic: a lock regenerated against 0.11.0 cannot resolve under `<0.11`.

### Also

A redaction gate had a flake worth naming, since it is the kind that fires on a
release day and cannot be reproduced: a test asserting that `2500` had been
removed from a report read a `created_at` stamped by the real clock, and the
microseconds of `…T14:11:03.525004+00:00` contain those four digits. The
timestamps now come out of the haystack first; every digit the run did not stamp
is still asserted.

## 0.10.1 — 2026-09-11

**The delta-pass patch.** digline 0.10.1 and **`pytest-digline` 0.1.3**. The three
provider plugins stay at 0.4.0 and `digline-mcp` at 0.1.1. `SCHEMA_VERSION` stays
**10** and `OUTPUT_VERSION` stays 1: no stored document moves, no `--json` shape
moves, **no baseline needs re-promoting**.

```sh
uv add --upgrade digline
uv add --dev --upgrade pytest-digline
```

Both findings from 0.10.0's release delta-pass, closed the same day. The pass is
the standing rule: a release that adds surface gets an adversarial read **before**
any announcement, and 0.10.0 added the most sensitive surface this product has —
the model's own answers, recorded in a run file.

### Security: a document could rewrite the terminal reading it

**Found by the release delta-pass, before any announcement. No advisory**, by the
line `SECURITY.md` draws: an advisory is for a vulnerability that shipped with
real exposure, and a `Security` entry for one the process caught. Nothing here
crosses a privilege boundary, nothing is disclosed, and the **exit code — the
contract — was never affected.** What was affected is the sentence beside it.

Strings read out of a stored document reached a terminal unsanitised, so ANSI
escapes in them could erase the line being printed and forge one that reads as
digline's own output — *"digline: Nothing got worse."* — while the exit code said
`1`. Escape injection is precisely what defeats a reading, and a reading is what
a review of a committed baseline is.

**The class predates 0.10.0.** `digline list` has printed `environment` and
`git_commit` straight from the document since 0.1.x; 0.10.0 added
`digline_version` to the same class, in the installed-behind warning, which is
how the pass found it. So the fix is **at the sink and not on a field**: every
sentence the CLI prints now goes through `say()`, and every control character in
it is *shown* (`\x1b`, four printable characters) rather than obeyed. `emit()` is
the named exception for the two things that are documents rather than sentences —
`--json`, where `json.dumps` has already escaped everything, and the HTML report,
whose values are HTML-escaped where they are rendered. A test per sink, with the
forgery planted in a different field each time.

**`pytest-digline` had the same class and a shorter fuse**, which the pass only
established by trying it: the plugin prints `Verdict.reason` into pytest's report,
and a reason is *a judge quoting what a model answered*. No hostile document is
needed there — only an answer with `\x1b[2K\r` in it. Fixed the same way, with
the same function: `report.visible()` lives in `digline.report` because both front
ends need it and a front end may not import another one. That is why the plugin
moves to 0.1.3 with a floor of `digline>=0.10.1`.

What was checked and is **not** affected: every HTML surface, every `--json`
surface, the MCP responses, and the exit codes.

### Fixed: a recorded response's `kind` is validated where it is read

A forged `kind` — `"../../etc/passwd"` — parsed, and failed later inside
`restore_output` as a `JSONDecodeError` that the driver reported as an *errored*
case. Every sibling field in that document is checked on the way in; this one was
cast. It now refuses at load, naming the field and the three branches `Output`
has. Found by the same pass, and low: an error is neither green nor a regression,
so nothing was ever reported as passing.

## 0.10.0 — 2026-09-11

**The honest ledger.** digline 0.10.0 and **`pytest-digline` 0.1.2**. The three
provider plugins stay at 0.4.0 and `digline-mcp` at 0.1.1: nothing in them
changed and their floors already admit this core.

`SCHEMA_VERSION` moves to **10** — the first bump since 8 → 9, and the first one
with a written rule for what a bump may carry. `OUTPUT_VERSION` stays 1: three
keys join `compare --json`, and an added key leaves a consumer working.

```sh
uv add --upgrade digline
uv add --dev --upgrade pytest-digline
digline migrate --suite eval/suite.py       # first, before anything else
```

**Nothing needs re-promoting.** The migration invents nothing and `config_hash`
does not move — the nine baselines committed under `examples/` changed by exactly
one line each, which is what that promise looks like in a diff.

Three things the run document can now say that it could not before: which digline
wrote it, what the target actually answered, and which of its cases was watching
the model rather than measuring it.

- **Changed (storage):** `SCHEMA_VERSION` is **10**. A run document written by
  0.10.0 is refused by 0.9.0 and a 0.9.0 document is refused here, in both
  directions and by name, so `digline migrate` is the first thing to run after
  the upgrade — `AGENTS.md` §8's rule, unchanged. The step is **additive and
  writes nothing**: all three of the fields this version adds mean what their
  absence already means, so a migrated baseline keeps its `config_hash` byte for
  byte and **nothing needs re-promoting**. The nine committed example baselines
  moved by exactly one line each, which is what that promise looks like in a
  diff. New: [ADR 0014](docs/adr/0014-what-may-ride-a-schema-bump.md), the rule
  for what a future bump may carry — a field rides only if it leaves
  `config_hash` untouched, migrates without inventing, and does not widen what
  travels.

- **Added:** `Run.digline_version` — the document says what wrote it, beside the
  `schema_version` that says what shape it is. Stamped by the driver; empty
  means *not recorded*, which is what a migrated file honestly carries, and the
  migration never stamps its own version on a document it only rewrote. When a
  document turns out to have been written by a **newer** digline than the one
  reading it, the CLI says so on stderr and the wire carries the fact. It is
  never an exit code: the codes are a contract about the suite.

- **Added:** `promote_baseline` stamps **`promoted_at`** on the baseline it
  writes. `created_at` says when the run was *measured*; a promotion happens once
  somebody has read it, which is commonly days later — `AGENTS.md` §2 is an
  entire rule about not promoting the first green run — and until now the
  reference carried no time of its own. It is one field and deliberately not a
  ledger: a history of past promotions, and who made them, is a different
  decision with its own retention and boundary questions. Absent on a run, absent
  on a baseline promoted before this release, and never invented by the
  migration: a plausible date on a human signature is exactly what it must not
  write. The comparison's header names it beside the reference — *Reference
  approved* — and `get_baseline` carries it over MCP.

  **It is a `ResultStore` protocol change**: `promoted_at` is a mandatory
  keyword, passed in rather than read, because the store may not touch the clock
  — the rule `created_at` already follows — and a default would have made *not
  recorded* the ordinary outcome, which is the gap the field closes.

- **Fixed:** the view's promote button could return a 500 instead of a refusal
  screen. It caught three of the store's refusals and `ReplayedRunError` had
  joined them as the fourth, so promoting a re-judged run through the browser
  would have raised where the CLI says why. Found while stamping the promotion
  time through both front ends.

- **Fixed:** the listing's advice about documents it stepped over now matches
  the direction it found them in. It had been unconditionally *"run `digline
  migrate`"*, which pointed backwards is advice to do the one thing nothing can
  do — and could not be noticed until now, because until schema 10 no released
  digline had ever met a document from a newer one.

- **Added:** `Suite(record_responses=True)` records what the target answered —
  per case, per sample, beside the rendered prompt that produced it and what the
  call cost — and **`digline rejudge`** replays those answers through the current
  suite. A changed judge, rubric or threshold, measured at no cost to the target.
  Off by default, outside `config_hash`, and it is **not** a `Disclosure`: what
  crosses a boundary and what is written inside the perimeter are two decisions.
  The answers never travel — `redact()` drops them, `digline.wire` does not know
  the field's name, and `digline promote` strips them from the reference, because
  `baselines/` is committed. A re-judged run declares its source and **cannot be
  promoted**: a replay has no target variance, so its interval would freeze a
  noise floor measured without the noise — the fourth condition on promotion.
  Whole or nothing at 65 536 characters per field: a clipped answer re-judged
  produces a score that looks like every other score.
  [ADR 0015](docs/adr/0015-the-recorded-output-and-the-declared-re-judge.md),
  [`docs/rejudge.md`](docs/rejudge.md).

- **Added:** `Case(canary=True)` — a case that watches the model behind the alias
  instead of measuring quality. It is counted in **no** aggregate, and the
  exclusion is a figure in the verdict's metadata so a denominator stays
  reconcilable with the case file; it needs no label and may declare no group. If
  it moves **at all** — worse or better, since its score is a fingerprint rather
  than a quality — the headline says *the model under this alias likely changed*
  and the run exits `1`, on a fact of its own rather than on `worse`. A suite
  that declares one must sample at least twice: at one sample there is no noise
  to measure, and a canary that fires on a wobble is a canary its owner learns to
  ignore. Complementary to `resolved_model`, which is silent on the providers
  that name nothing. [ADR 0016](docs/adr/0016-the-canary-case.md).

- **Added (`pytest-digline` 0.1.2):** a canary that moved is a **FAILED** row,
  including one whose outcome is `improved` — the one place the per-row mapping
  cannot be read straight off `regressed`. Its floor rises to `digline>=0.10.0`,
  because it reads a field rather than an imported name and the floors gate
  tracks names.

- **Unchanged:** `OUTPUT_VERSION` stays `1`. `rejudged`, `canary_moved` and the
  per-delta `canary` are added keys, and an added key leaves a consumer working.
  `canary_moved` is the first addition that can change an exit code, and only for
  a suite that declares a canary — which no suite did before this release.

- **Changed:** CodeQL now runs the **default** suite instead of
  `security-and-quality`. The earlier entry below argued the wider set says
  more about a library; what it said in practice was 74 quality findings, 19 of
  them a single extractor limitation — PEP 695 `type` aliases named in
  `__all__` read as undefined exports. None of it was reachable by a fix,
  because the quality half is already gated by checks that fail the build:
  ruff (F401, F822) and pyright strict. A code-scanning list too long to read
  is one where a real alert arrives as noise, which is the opposite of what the
  scan is for. The suite is selected by *omitting* `queries:`, not by naming
  it: there is no pack called `security`, and asking for one by that name fails
  the run outright. The 74 are gone from the list, the 19 stand dismissed with
  their reason, and what remains open is one real advisory waiting upstream.
  `RELEASING.md` gains the step that only makes sense now that the list is
  short: before the tag, ask whether anything new has arrived since the last
  one.

- **Added (in the repository, not on the index):** `digline-openai` prices
  `gpt-6-astra`, read from the published
  list on 2026-09-11 along with every other entry, which is unchanged. The
  package stays at **0.4.0** and is not part of this tag, so the entry rides
  `digline-openai`'s next release: packaging and a price list do not earn a
  version of their own. Short
  context only, on the same terms as the GPT-5.6 entries: crossing 272K input
  tokens reprices the whole request and that meter is still not modeled here.
  Until this entry existed the model was refused at `preflight` rather than
  guessed at — the honest failure, and the one fixed decision 3 asks for. The
  price sentinel never knew the family had shipped and is not meant to: it
  guards the prices of entries the list already carries, and its docstring now
  says so, because watching a provider's catalogue would be a network call
  nobody configured (fixed decision 5).

- **Fixed:** `digline-mcp` and `pytest-digline` now ship `py.typed`. Both
  classified themselves `Typing :: Typed` and neither carried the marker PEP
  561 says makes it true, so a consumer importing either one from the wheel got
  `reportMissingTypeStubs` under pyright — and, with `useLibraryCodeForTypes`
  off, `Unknown` for every name it imported. `digline` itself and the three
  provider plugins were unaffected and are unchanged. Verified the way the
  defect had to be verified: in a scratch project against the built wheels,
  where the annotations this repository resolves from source are not on the
  path. `tests/test_packaging.py` now holds the classifier and the marker
  together, in both directions.

- **Fixed:** a target that returned no text now names the ending the provider
  declared, where the sentence used to come from the parser. An empty
  completion is still a legal *output* — the assertions get to fail it, and
  that is unchanged — but a suite that judges a *shape* parses the reply first,
  and a mute one died there as `JSONDecodeError: Expecting value: line 1 column
  1`, throwing away the `finish` the provider had reported one line earlier.
  `ProviderTarget` now reads that failure before letting it out: with nothing
  in the reply the case errors with the sentence 0.8.0 wrote for a judge —
  *"the target returned no text: the provider reported 'max_tokens' (512 of 512
  output tokens), so it was truncated before the first character — raise
  max_tokens"* — and the parser's own exception is kept underneath as its
  cause. The concrete case is an adaptive model that spends its whole budget
  thinking and ends at the cap with nothing written, which a token count cannot
  tell apart from a tool call.

  `JudgeBase._no_text` is the twin that already did this on the other side, and
  the two are **one implementation** now: `no_text_reason` builds both
  sentences, `said_something` is the check that sees past an assistant prefill
  for both, and a judge keeps one sentence of its own because it asked for a
  JSON object and a target asked for whatever the suite judges. All three
  published plugins inherit the reading — **nothing under `packages/`
  changed** — and a target that sends no token cap gets a sentence that claims
  none, rather than one about a cap nobody set.

- **Fixed:** a repeated check whose samples all errored now says *why* none of
  them could be judged. The fold replaced every sample's reason with *"no
  sample could be judged over 3 attempts"*, and that sentence was the whole of
  what reached the run file: the cause 0.8.0 taught a mute judge to report
  never survived sampling, so the one place a noisy judge is actually used —
  `Repeated`, and `Suite.samples` with it — was the one place its diagnosis was
  dropped.

  The summary stays, because it is true and it is what decides the status, and
  it now carries the cause under it: *"no sample could be judged over 3
  attempts: the judge returned no text: the provider reported 'max_tokens'
  (512 of 512 output tokens), so it was truncated before the first character —
  raise max_tokens"*. Where the samples died of different things the
  distribution is named rather than the dominant one — *"...for 2 different
  reasons — 2 of 3: …; 1 of 3: …"* — because a cause that appeared once is
  exactly the one worth seeing: the check is not flaky in one way, it is
  failing in two. The partial case, where some samples were judged, is
  untouched.

  **No document changed shape.** The wire and the report render whatever
  `reason` says, and what moved is what `reason` says. Worth knowing where it
  does *not* arrive: `digline explain` carries no reason by decision (ADR 0012
  §4), so an operator reading the fact list still sees *"could not be judged"*
  and finds the cause in the run file or in a complete report.

- **`examples/operator/`: `cycle.json` moves from format 1 to 2**, because the
  dossier now reads `digline explain --json`'s fact list instead of `compare
  --json full` — a forked loop writes format 2 on its next run and alerts
  already written are untouched, but the new `dossier.py` cannot re-render a
  format-1 cycle (the example's own captured alerts were regenerated through
  the new path).

- **The example reports were re-rendered** on the commit they name, against the
  migrated baselines, so `Code version` is a hash a reader can check out. Seven
  of the nine had been carrying `-dirty`. **Two still do, by design**, and the
  sentence beside the hash is the reason: `prompt-first`'s report is the
  comparison after a line was added to a prompt the example deliberately does not
  ship, and `classifier`'s is a narrated comparison at five samples — the README
  walks through the wobble that run recorded, and a fresh sampled run does not
  reproduce it. Re-rendering either would replace a document the prose explains
  with one it does not.

Everything below is the repository's own security posture — the supply chain
around the code, not the code. **No published package changes.** It is recorded
here because a reader checking how digline is built is entitled to the same
evidence as one checking what it does.

- **Security:** every workflow job now declares exactly the token it spends. A
  job-level `permissions:` **replaces** the top-level block rather than adding
  to it, so `publish.yml`'s two OIDC jobs had `contents` at none while running
  `actions/checkout`, and worked only because this repository is public. Both
  scopes are written out. The `site` job went the other way, to
  `permissions: {}`: it has no checkout and authenticates to another repository
  with a PAT, so it spends nothing from `GITHUB_TOKEN` — worth saying on the one
  job holding a credential that can write somewhere else.
- **Security:** every GitHub Action is pinned by commit SHA, with the tag in a
  comment beside it, and `docker/Dockerfile`'s base image is pinned by digest.
  A pin without an update tool is a freeze, so `.github/dependabot.yml` arrives
  with it and watches all four ecosystems — actions, the image, the `uv` locks,
  and the two Maven examples.
- **Security:** CodeQL runs on every push and pull request, and weekly, because
  the queries move even when the code does not. `security-and-quality`, not the
  default set: digline is a CLI with a written threat model, and the wider set
  is the one that says something useful about a library.
- **Added:** `scorecard.yml` — the weekly OpenSSF Scorecard run, SARIF to code
  scanning, results published so the number can be checked against its source
  rather than against a picture.
- **Added:** `SECURITY.md` says when a finding becomes a published advisory and
  when it is a changelog entry instead. The line is exposure: an advisory for a
  vulnerability that shipped, a `Security` entry for one our own process caught
  before it could reach anybody. The delta-pass rule is written down beside it.
- **Fixed:** the two `examples/langchain4j` services carried 63 known-vulnerable
  transitive dependencies between them — nothing in digline, nothing on PyPI,
  but a demo that ships those is a demo teaching the wrong thing. Spring Boot
  3.4.5 → 4.1.1 and Quarkus 3.20.1 → 3.39.3, both at **zero** advisories now,
  measured against OSV on the resolved runtime trees. The Quarkus service loses
  its `ChatLanguageModel`, which existed only because its extension lagged
  langchain4j's rename; the two services now read the same, and the README
  paragraph that explained the difference is gone.

## pytest-digline 0.1.1 — 2026-09-10

`pytest-digline` alone. digline stays at 0.9.0 and nothing else moves: this is
one package on its own version line, which is what the named tag shape exists
for.

```sh
uv add --dev --upgrade pytest-digline
```

- **The plugin no longer imports digline when no suite is named.** A `pytest11`
  entry point is loaded at pytest startup in **every** environment where the
  package is installed, including projects that never use digline — and
  importing the core at module level pulled 44 modules with it: the store, the
  driver, the report, the host, and `jsonschema` behind the assertions. A bare
  collection on an unrelated project measured **138 ms against 88 ms** without
  the plugin, which is 50 ms on a command people press hundreds of times a day,
  spent on a tool they are not using.

  The imports moved inside the four functions that reach for them, all of which
  run only once a suite has been named. A bare collection now imports **no**
  digline module at all and costs **8 ms**. Two tests hold it: one asserts that
  nothing named `digline` is in `sys.modules` after a bare run, and its guard
  asserts that naming a suite *does* load it — laziness that never loads is not
  laziness.

  Behaviour is unchanged in every other respect: same rows, same four states,
  same exit codes. ADR 0013 §8 said this plugin is inert when unconfigured, and
  it was inert in everything a reader could see; startup was not one of those
  things. Found by the 0.9.0 delta-pass, which is what the pass is for.

## 0.9.0 — 2026-09-10

**The adoption release.** digline 0.9.0 and **`pytest-digline` 0.1.0**, which
is new. The three provider plugins stay at 0.4.0 and `digline-mcp` at 0.1.1:
nothing in them changed and their floors already admit this.
`SCHEMA_VERSION` stays 9 and `OUTPUT_VERSION` stays 1 — no stored document
moves, no `--json` shape moves, and **no baseline needs re-promoting.**

```sh
uv add --upgrade digline
uv add --dev pytest-digline        # 0.1.0, new
```

Two front ends, and neither of them is a new way to decide anything. The engine,
the assertions, the comparison and the exit codes are unchanged; what this
release adds is two more places to meet them — the test report a Python team
already reads, and the pull request a reviewer is already looking at.

### `pytest-digline` — the comparison as rows in pytest

A pytest plugin that gates on the baseline committed in your repository, one row
per **check**:

```sh
pytest --digline-suite eval/suite.py
```

```
eval/suite.py::how-do-i-return::llm_rubric     FAILED
eval/suite.py::beta::contains                  PASSED
eval/suite.py::refund-status                   SKIPPED (the refund API is down, ticket 412)
```

- **One item per check** — one assertion on one case — because that is digline's
  own unit of verdict. A row per *case* would fold several verdicts together
  under a rule invented in a front end, and would have to choose which of a
  simultaneous regression and error to show.
- **Four states, and the fourth is the news.** Fine is a pass, worse is a
  `FAILED`, could-not-be-judged is an `ERROR` — pytest's error state, because
  an error is neither green nor a regression — and **a suspended case is a
  `SKIPPED` carrying the reason the suite declared.** That last one is a state
  the exit code cannot express: a suspension never fails, so on the CLI route it
  disappears into `0` and nothing in the number says the run was smaller than
  the suite.
- **It compares and does not run**, by default and by construction: two
  documents read off disk and a pure function, no provider call at all. pytest
  is a command people run on a keystroke. `--digline-run` opts into producing a
  run first, prints the planned call count before the first call, and **refuses
  under `--collect-only`** — a command whose job is to list test names must
  never be able to spend a hundred model calls.
- **There is no promote surface.** Not refused — *absent*, the way it is absent
  from `digline-mcp`, and a test in the package sweeps its own sources for the
  name so it stays that way. A green test run is the likeliest place in this
  product for a baseline to be promoted by accident.
- **It is inert until you name a suite**: no rows, no header, no output.
  Installing it changes nothing about a repository that has not asked for it.

**What pytest cannot carry, said out loud:** the process exit code. `digline
compare` exits `1` for a regression and `2` for a run it could not judge; a
pytest run exits `1` for either. The distinction survives in the report — `F`
and `E` are counted apart, `-rE` lists the errored rows, `--junit-xml` keeps
them separate — and a job that needs `1` versus `2` runs `digline compare`.

The reasoning is [ADR 0013](docs/adr/0013-the-pytest-plugin.md); the page is
[`docs/pytest.md`](docs/pytest.md).

### `digline/digline-action` — the gate on the pull request

A GitHub Action, in its own repository because the Marketplace requires one.
**Composite over the official image**, so the action's version and
`ghcr.io/digline/digline` are released together:

```yaml
- uses: digline/digline-action@v1
  with:
    suite: eval/suite.py
```

- It comments the comparison on the pull request as **`digline compare`'s own
  output, verbatim, in a fence** — not reassembled into a table, because the
  sentence a reviewer reads has to be the sentence the HTML report shows and the
  sentence the CLI prints.
- It **exits with digline's code**, unchanged: `0`, `1`, `2` reach
  `steps.<id>.outputs.exit-code`, so a later step can still tell a regression
  from a run nobody could judge.
- `image:` is an input, which is the point of the composite form. The official
  image contains the CLI and the three plugins and nothing else — no dynamic
  installs, ever — but `digline compare` loads your suite and your suite imports
  your application, so a suite with dependencies of its own derives the image
  and points the action at it. A docker action's image is a static string and
  could not have offered that.
- It comments on `1` and `2` always; `comment-on-success` is off by default,
  because a comment on every green pull request is what teaches a reviewer to
  scroll past them.

### Also in this release

- **`check_line` is public in `digline.report`.** The per-check sentence — *"dropped
  from 0.910000 to 0.640000, below its threshold of 0.700000, and beyond the
  0.880000–0.950000 this check measured across 5 samples"* — already filled the
  report's "what happened" column and `compare`'s summary lines; it was private,
  and `summary_lines` only ever emitted the whole list. Now a third front end
  can print the report's own line instead of composing a fourth rendering of one
  comparison. `summary_lines` is expressed over it, so they cannot drift.

  *Corrected 2026-10-07, the entry above kept as written.* `check_line` never
  produced the sentence quoted there: `git log -S` does not find it in the
  source, only in this entry and in pytest-digline's README. What it printed,
  in 0.9.0 as now, is the report's `detail.*` sentence. For that example, a
  drop through the threshold, that is *"Went from passing to failing (0.910000
  → 0.640000)."*: a flip, which carries no interval (ADR 0006 §6).
- **digline's PyPI page gains its links.** The `[project.urls]` block — homepage,
  documentation, changelog, repository, issues — was added after 0.8.1 was
  already uploaded, and a package's metadata only reaches the index with an
  upload. This is that upload. The four plugin pages got theirs the same way and
  will show them on their next release.

## 0.8.1 — 2026-09-10

digline 0.8.1. One security fix, **found by the release delta-pass over 0.8.0's
own new surface, the same day** — hours after the tag and before the
announcement round. The three plugins stay at 0.4.0 and `digline-mcp` at 0.1.1:
the fix is in the core and every reader inherits it. `SCHEMA_VERSION` stays 9
and `OUTPUT_VERSION` stays 1.

```sh
uv add --upgrade digline
```

- **Security:** a redacted run from an **OpenAI-compatible endpoint** no longer
  carries the model id that endpoint reported. 0.8.0 recorded
  `resolved_model` — what the provider said answered — and let it travel in
  clear, on the ground that a model id is a public product name. That is true
  of `claude-sonnet-5-20260115` and false of what a customer's own vLLM,
  Ollama or gateway puts in the same field: `acme-legal-assistant-prod-eu-west-v3`
  is a project codename, an environment and a region, and it travelled beside a
  `base_url` withheld for describing exactly that.

  It arrives in the **same reply from the same server** as `fingerprint`, which
  0.8.0 withheld for precisely this reason — so the rule had been written once
  and applied to one of the two fields. It is now conditional on the fact
  redaction already holds: `resolved_model` travels in clear where no
  `base_url` was set, and is withheld — key recorded, value discarded,
  `compare()` answering `unknown` rather than `same` — where one was. **Inside
  the perimeter nothing changes**: an unredacted run records it whatever the
  endpoint, and the alias-rolled delta ADR 0005 §9 exists for still fires on a
  first-party endpoint, which was its motivating case. The *sent* `model` keeps
  travelling and is not affected: it is written in the suite, and the suite goes
  through a review. (ADR 0005 §9, amended)

  **One thing to know if you already have a redacted run from a compatible
  endpoint.** Such a document claims a perimeter it does not keep, so it is now
  **refused on read** rather than loaded — the same stance `run_from_json`
  takes on a schema it cannot be trusted to interpret. The message says which
  field is wrong and distinguishes the two readers: rebuild it with `redact()`
  if you hold the original, and ask the sender again if it arrived from
  elsewhere. Only runs written by 0.8.0, redacted, from an endpoint with a
  `base_url` are affected — a window of hours.

  No advisory was filed, and that is a judgement rather than an omission: a
  server-chosen name in a feature that had been public for hours is what a
  changelog line is for. The GHSA practice stays for shipped vulnerabilities
  with real exposure.

- The release runbook gains the standing rule the day earned: **a release that
  adds surface gets a delta-pass over that surface before the announcement
  round**, not after it.

## 0.8.0 — 2026-09-10

digline 0.8.0, and **`digline-anthropic`, `digline-openai` and
`digline-bedrock` 0.4.0** — the trio moves together because all three implement
the widened contract this release is about. `digline-mcp` stays at 0.1.1:
nothing in the server changed, and its floor already admitted this.

```sh
pip install digline                # 0.8.0
pip install digline-anthropic      # 0.4.0
pip install digline-openai         # 0.4.0
pip install digline-bedrock        # 0.4.0
```

The release is **the record**: what a provider hands back stops being a pair of
numbers and becomes a document of what happened. `_complete` widens from
`(text, Usage)` to a `Completion`, so the judge **reads** the cause of an empty
answer where the provider states one instead of inferring it from a token
count; `ToolsCalled` makes *how* an answer was produced assertable for the first
time, with an error — not a failure — when a provider contradicts itself; and
every run records which model actually answered, so an alias that rolled is a
named delta rather than an invisible one.

**Third-party plugins are unaffected, by construction.** The old
`(text, Usage)` pair is still accepted and always will be — the union is
permanent, not a deprecation window — so a plugin written against any previous
release keeps working untouched. That is why the floor moves only for the three
plugins in this workspace, which reach for the new names.

The observed identity is exactly as measured, and the sentence says so:
observed on Anthropic (`claude-haiku-4-5` → `claude-haiku-4-5-20251001`);
OpenAI carries the fields per SDK shape, unmeasured here; Bedrock returns no
model id, by its own service model.

**`SCHEMA_VERSION` stays 9 and `OUTPUT_VERSION` stays 1.** No document changes
shape, nothing migrates, and no baseline is re-promoted.

- **`_complete` returns a record — the oldest contract debt in the project.**
  A plugin's one method returned `(text, Usage)`, decided when the only question
  asked of a provider was what it said and what it cost. Since then `_no_text`
  has been *inferring* why a judge produced nothing — "likely truncated", "a
  non-text reply or a refusal" — from a token count against a cap, with a
  docstring naming the pair as the reason it could do no better. All three
  providers return the answer as a field.

  So it returns a `Completion`: `text` and `usage` as before, plus `finish` in
  one vocabulary across every provider, `finish_raw` (the provider's own word,
  uninterpreted), `tools`, and what the provider said answered. The judge's
  sentence now **reads** the cause where there is one, and falls back to today's
  inference — word for word — where the provider says nothing, which is the
  ordinary case on a compatible endpoint. A model cut off at the cap and one
  that answered with a tool call are identical to a token count and need
  opposite fixes; that is the case the widening is for. (ADR 0004 §6)

  **The old pair is still accepted and always will be.** A third-party plugin
  written against the previous contract keeps working, unchanged: the union is
  permanent rather than a deprecation window, because the pair is the honest
  return for a provider with nothing else to report. Every test double in this
  repository still returns it, which is how that is proved.

- **`ToolsCalled`.** The first assertion about *how* an answer was produced
  rather than what it says. An agent that was supposed to look something up and
  answered from memory produces a well-formed answer that happens to be
  invented, and every other assertion was blind to it.

  ```python
  ToolsCalled(expected=["search", "cite"])
  ```

  It **errors** rather than failing when the target reports no trajectory — a
  plain function, or a provider that names none — because "called nothing" would
  be a finding nobody established. It errors too when a provider contradicts
  itself, ending the turn on a tool call and then naming none, which is what a
  compatible endpoint emitting the call as text looks like. The call *count*
  crosses a boundary on its own merit; the tool *names* are strings and need a
  `Disclosure`, exactly as a model name does.

- **A run records which model actually answered.** `model="claude-sonnet-5"` is
  an alias, and an alias is a promise about a family rather than the name of a
  system: the provider decides which snapshot behind it answers, and rolls that
  decision without anyone touching the suite, the prompt or a parameter. Runs
  recorded the alias on Monday and the alias on Friday, `compare()` reported the
  configuration unchanged, and a drop between the two sent a reviewer to the
  prompt.

  `target_config` and `judge_config` now also carry `resolved_model` and, where
  a provider names one, `fingerprint` — **observed** rather than sent, so an
  alias that rolled is a named delta and the *"this drop coincides with…"*
  sentence fires beside the regression. Bedrock Converse returns no model id at
  all, and the record says so rather than echoing the request back. A model that
  rolls part way through a run errors that case, on the rule ADR 0005 §8 already
  set for an endpoint that answers on two systems; a rotated `fingerprint` goes
  absent instead, because a backend build changing does not mean a different
  model answered. `fingerprint` is withheld under redaction, joining `base_url`:
  on a custom endpoint its value is written by a server nobody here reviews.
  (ADR 0005 §9)

  A comparison against a baseline promoted before this says *"not reported for
  the reference"*, not *"not sent"* — nobody sent a resolved model id, on either
  side — in both locales. The existing sentences were not reworded.

  **`SCHEMA_VERSION` stays 9 and `OUTPUT_VERSION` stays 1.** A new key inside
  `target_config.values` is the same event as a plugin declaring a parameter it
  did not declare before: no document changes shape, nothing migrates, and no
  baseline is re-promoted.

  The judge's configuration is now read after the last case as well as before
  the first, so a judge whose alias rolled stops being the one instrument change
  ADR 0005 §4 could not see.

- **A ninth example: `examples/llamaindex`.** A LlamaIndex query engine — a real
  `VectorStoreIndex`, retriever, prompt template and `RetrieverQueryEngine` —
  queried in process, with **retrieval left running** rather than frozen. That
  is the difference from `examples/rag`, which freezes the passages and measures
  the generator: here each case declares the page that *ought* to answer it, so
  `Faithfulness` goes red when an answer is fluent, correctly cited and
  synthesised from the wrong page.

  Keyless like `examples/langchain`, and for a harder reason. LlamaIndex's own
  fakes cannot do it: `MockLLM` hands the prompt back verbatim, which would make
  every grounded-fact check pass on the question rather than the answer, and
  `MockEmbedding` returns one constant vector for every text, which is not
  retrieval at all. So the example ships a `CustomLLM` keyed on the retrieved
  page and a deterministic local embedding, and says plainly in its README what
  each one does not test. The dependency is `llama-index-core`, not the
  `llama-index` meta-package — no PyTorch, no model download, no key.

## 0.7.2 — 2026-09-10

digline 0.7.2. Two more path-and-secrecy fixes, **found by our own adversarial
pass over the four that shipped in 0.7.1** rather than by a report: we went back
and tried to break them, and two of the four turned out to hold a door open
somewhere else. `digline-mcp` stays at 0.1.1 — both fixes are in the core, and
the server reads through the same store, which is now pinned by a test that says
so. `SCHEMA_VERSION` stays 9 and `OUTPUT_VERSION` stays 1: no baseline is
re-promoted.

Each was reproduced before it was fixed and is pinned by a test that fails on
0.7.1.

```sh
uv add --upgrade digline
```

- **Security:** an endpoint error can no longer carry the credential somebody
  put in the URL. 0.7.1 reduced `HttpTarget`'s `url` to its host in every
  message **digline** writes; it did not cover the messages `urllib` writes, and
  urllib quotes the authority back. `https://svc:sk-live-…@gateway/answer` — a
  URL with userinfo and no explicit port — raised
  `http.client.InvalidURL: nonnumeric port: 'sk-live-…@gateway'` as an
  **unhandled traceback**, to stderr and in CI to a build log. Two reasons it
  got through: `InvalidURL` is an `HTTPException` and not an `OSError`, so
  `preflight`'s handler never saw it, and `__call__` had no handler at all. Both
  call sites now catch it, and the exception's own text is kept — "connection
  refused" is the whole diagnosis on the ordinary bad day — with the literal
  userinfo of *this* URL removed from it, which is exact rather than a guess.
  The `endpoint_host(url) or url` fallback is gone: a value with no host is
  refused when the target is built, because that fallback made the reduction
  conditional on the URL being well formed, which is the case where a mistyped
  secret is most likely. `endpoint_host` itself now answers `None` for a value
  that is not a host — it used to return the whole lowercased string, so a
  malformed `base_url` was recorded as a "host" with spaces in it.
- **Security:** a run or baseline that **links out of the store** is refused.
  0.7.1 checked the run key like the other two path segments, which closed
  `?run=../../../../elsewhere`. That proved the *name* was one safe segment; it
  could not prove where the name led. A symlink placed inside `.digline/` under
  a perfectly legal key — `planted-key.json -> ../../../../outside/evil.json` —
  passed every check, and `digline view` answered **200** with the outside
  document rendered, `digline compare --run` reported on it, and the MCP
  `get_run` returned it to an agent. Reads now verify where the path resolves,
  for runs and for baselines, and `scan_runs` counts a linked-out file
  unreadable rather than opening it. A `.digline` that is *itself* a symlink — a
  store on another volume — still works: both sides are resolved, so what is
  refused is leaving the store, not reaching it by a link.
- **Documented:** two decisions the pass made explicit rather than changed. A
  **race** between the check and the read is out of scope, and `SECURITY.md` now
  says so and why — the capability it needs, writing to the repository mid-run,
  is already the capability to edit `suite.py`, which is code; and a run records
  the key its artifact *actually resolved to*, so a race that wins still leaves
  its name in the record. And **a suite inside the root is trusted**: the MCP
  perimeter decides which file the agent may name, not what that file may then
  do, and [ADR 0011 §8](https://digline.dev/product/adr/0011-the-mcp-server/)
  now says that in as many words, so the next person to confirm it reads a
  decision rather than a miss.

## 0.7.1 — 2026-09-10

digline 0.7.1 and digline-mcp 0.1.1: a security pass, and nothing else. Four
findings from a review of digline's own surfaces — the tool mishandling what it
is given, which is what `SECURITY.md` says is in scope. None of them is a
vulnerability in a model you evaluate, and none needs a baseline re-promoted:
`SCHEMA_VERSION` stays 9 and `OUTPUT_VERSION` stays 1.

Each was reproduced before it was fixed and is pinned by a test that fails on
the old code.

```sh
uv add --upgrade digline digline-mcp
```

- **Security:** `digline-mcp` now checks that the `suite` a tool names is a file
  inside `--root`. It did not, and `load_suite` executes a `.py`, so every tool
  was a way to run a file from anywhere on the disk — including the five
  annotated `read_only_hint=True`, which is the annotation a client reads to
  decide it may call one without asking a person first. The check sits in the
  one function all six tools cross, and it is stricter than the loader: it also
  refuses the dotted-module form, which resolves through `sys.path` and so names
  something the server cannot place inside the repository at all. The CLI still
  takes that form — a person's tool has no perimeter to keep.
  ([ADR 0011 §8](https://digline.dev/product/adr/0011-the-mcp-server/), amended)
- **Security:** a run key is validated like the other two path segments. The
  store checked the tenant and the suite and took the key verbatim, and the key
  is the one segment that arrives from outside — `--run`, and `?run=` in the
  view's query string. `digline view` would answer
  `/compare?run=../../../../elsewhere` with a 200 and render a run document from
  outside `.digline/`. Bounded in practice: only files ending `.json` that parse
  as a run, and a run addressed through the wrong tenant was already refused. It
  is now a 400.
- **Security:** a suite that is **data** reads inside the repository, or it is
  refused. `artifacts = ["/etc/passwd"]` in a file with no Python in it read the
  file and recorded its contents in every run; `cases` and a `[target]`'s
  `prompt_file` could do the same. The code boundary was closed when the format
  shipped — no `python =`, no `import =`, no dotted path to a callable — and it
  held; the read boundary had never been drawn. It is drawn at the **perimeter**,
  the repository, and not at the suite file's directory: `eval/suite.toml`
  naming `../prompts/system.md` is reading its own project, and that is the
  layout the format is for. Outside it is a load error naming the field and the
  resolved path. A `suite.py` is unaffected — it is code, and code can already
  open anything.
  ([ADR 0007 §6](https://digline.dev/product/adr/0007-the-declarative-suite-format/),
  amended)
- **Security:** `HttpTarget` names its endpoint by **host** in every message it
  raises, never by URL. `url = "https://user:sk-secret@gateway/answer"` is a URL
  people write, and "nothing answered at …" carried it whole — to stderr, and in
  CI to a build log, which is often read more widely than the repository is. The
  reduction is the one `base_url` has had since 0.2.0; a target that took its
  endpoint under another name had simply never been looked at. The URL itself is
  untouched: only what is *said* about it changes.
- **Changed:** artifacts are keyed relative to the **perimeter** rather than to
  the suite file's directory. The old rule fell back to the bare filename for
  anything outside that directory, so a file from elsewhere was recorded under
  the same name a file in the project would have had. For a suite at the root of
  its project — every example in this repository, and the ordinary layout — the
  keys are byte-identical and nothing moves. A suite kept in a subdirectory will
  see its artifacts renamed once, from `system.md` to `prompts/system.md`: it
  shows in the report's artifact section and **does not fail a run**, since an
  artifact change has never affected the exit code.
- **Fixed:** `digline-mcp`'s `run` executes the suite module **once**. It loaded
  the file twice — once for the suite, once for the module the target is read
  from — so a suite that opens a connection or seeds a fixture at import time
  did it twice for one tool call, and the second load silently replaced the
  first. Not a security finding and it changes no output; it is the same defect
  underneath the check above, which is why it travels with it. The five reading
  tools always loaded once and are unchanged.

## 0.7.0 — 2026-09-09

digline 0.7.0, the second release today and a different kind from the first.
0.6.0 added surfaces; this one is **correctness and reading**: one rule for
every limit digline compares, and a command that reads a run back at length.
No new packages — the three provider plugins stay at 0.3.0 and `digline-mcp`
at 0.1.0 — no breaking change, and **nothing on disk moves**: `SCHEMA_VERSION`
stays 9 and `OUTPUT_VERSION` stays 1, so no baseline needs re-promoting and no
pipeline sees a byte change.

```sh
uv add --upgrade digline
```

- **Changed:** one rule for every limit — **every limit in digline is compared
  at `FLOAT_PRECISION`, and every limit is inclusive**. Thresholds, tolerances,
  the measured noise floor, budgets and `min_agreement` all read the numbers as
  the document stores them, so an edge case is decidable from the six decimals
  in front of you instead of from the residue underneath. In practice one
  comparison moves: a delta exactly at its declared tolerance is now
  `unchanged` (and `same` under `diff`) even where the subtraction left a
  remainder in the last bits. On the `brief` fixtures the run ADR 0006 was
  written about is still `unchanged`; what changed is which control says so,
  and its `reason` and `within_noise` name the declared tolerance rather than
  the measured floor. `digline.core` now exports `meets`, `within`,
  `at_precision` and `STORAGE_STEP` so an assertion of your own compares the
  way the built-in ones do. The reasoning is
  [ADR 0009](https://digline.dev/product/adr/0009-boundary-semantics/).
- **Added:** `digline explain` — the run read back at length. The report
  compresses; this expands: what ran, what moved and by how much, inside or
  outside which measured interval, what was set aside, what could not be
  judged, which of the three configurations differed. It compares when the
  suite has a baseline and reads the run alone when it does not, with no mode
  flag — whether a reference exists is a fact the store already knows. It gates
  like `report` (`0` fine, `1` worse, `2` unjudged) and can never exit `1`
  without a reference. `--json` emits the **fact list the prose is rendered
  from** — typed facts with case and assertion references, no sentences — so a
  terminal and a pipeline cannot drift into two descriptions of one run.
  `--locale en|it`, defaulting to `en`, and there is no `--out`: a reading
  written to a file would have a recipient who did not choose English.
  **It states and never advises**, and quotes no judge — no fact has a field a
  reason fits in, which is what makes that boundary something no later edit can
  open by accident. For the judge's words, `digline report` is one command
  away. ([`docs/explain.md`](https://digline.dev/product/explain/),
  [ADR 0012](https://digline.dev/product/adr/0012-the-reading/))
- **Added:** `examples/operator/` — the reference assembly for the **operator
  loop**: a suite watched on a schedule by an agent that re-runs within a
  stopping rule declared in a file, tells a draw from a drift from a structural
  flip, and opens an issue in your own repository when the answer deserves a
  decision. The alert is a document in three layers — the wire's facts, a
  deterministic dossier, and a judgment marked as the operator's opinion and
  never as digline's verdict — and only the third needs a key. `promote` is
  absent from the whole assembly, as it is from the MCP surface. Two real
  alerts ship with it: the drift that escalates and the draw that deliberately
  does not, both rebuilt from their committed cycle on every build.
  ([The operator loop](https://digline.dev/product/operator/))
- **Fixed:** a cost or latency budget **over its cap now fails**. Both budgets
  answered their own question twice — the word in the reason came from
  `measured <= cap`, the pass/fail came from the rounded score — and near the
  cap the two disagreed: a run 0.000002 USD over a 1.000000 USD cap passed
  while its own reason read `(over budget)`. Fixed decision 4 says a declared
  ceiling fails the run, and the document was contradicting the gate. There is
  now one comparison, so the sentence and the status cannot drift apart. Only
  overruns within about 2e-6 of the cap change verdict; anything already
  failing still fails, and a cost exactly at the cap still passes at `0.5`.
- **Fixed:** a `min_agreement` no float could spell. With three samples,
  `min_agreement=0.666667` was accepted at construction — the guard checks
  reachability at `FLOAT_PRECISION` — and then failed two-of-three with "did
  not agree: 0.67 of them share the majority verdict, below the required 0.67",
  a sentence that refutes itself. There was no float spelling of "two of three"
  that worked, and the resulting `error` is an outcome that cannot be promoted
  to a baseline. The guard and the gate now compare at the same precision.
  **Write the fraction anyway** — `"2/3"` says what it means, and it is the
  form that cannot be spelled wrong. `docs/api.md` says so, and its own
  `Repeated` example no longer shows `0.67`, which raises.
- **Fixed:** an artifact is refused by field name at the door.
  `Suite(artifacts=["prompt.md"])` — a `str` where a `Path` is meant — is
  coerced on construction instead of failing later and elsewhere, inside
  `read_artifacts`, with an `AttributeError` naming neither the suite nor the
  field. It is the rule the TOML loader already applied, moved to the one place
  both forms pass through; what cannot be a path is now refused by name, so
  `artifacts = [3]` in a data suite stops loading quietly as the path `3`.

## 0.6.0 — 2026-09-09

digline 0.6.0, and **`digline-mcp` 0.1.0**, the first new package this
workspace has published since `digline-bedrock`. The three provider plugins
stay at 0.3.0: nothing in this release changes what a plugin has to do.

```sh
pip install digline          # 0.6.0
pip install digline-mcp      # 0.1.0, the MCP server
```

The release has two halves. One is about **an agent**: `AGENTS.md` writes down
the judgment digline deliberately does not encode, and `digline-mcp` turns it
into a surface — six tools, read and measurement only, with `promote` absent
rather than refused. The other is about **you**: `digline diff` answers *"should
I switch?"* where `compare` answers *"did it get worse?"*, `by_group` splits an
aggregate by class so an average stops hiding one that is broken, and `digline
report` finally renders a run that has no baseline instead of sending its first
reader to a dead end.

**One breaking change**, and it is an import: `from digline.cli.loader import
load_suite` is now `from digline.host import load_suite`. Only code that loads a
suite programmatically is affected — writing a suite, and every CLI command, is
unchanged. The bullet below says what else moved with it.

Nothing in the stored documents moved. `SCHEMA_VERSION` stays at **9** and
`OUTPUT_VERSION` stays at **1**: no run needs migrating, no baseline needs
re-promoting, and a run recorded at 0.4.0 diffs against one recorded today with
no ceremony.

- **Added:** `AGENTS.md`, the operating layer digline deliberately does not
  encode. The tool refuses what is unsafe and reports what it measured;
  everything between those two — whether a red run is a regression or a
  wobble, which run deserves to become the reference, when to stop re-running
  and start reading — is judgment, and it stays with a person. Eight numbered
  rules, the first of them that an agent never runs `promote` on its own
  initiative: a baseline is an approved reference, not the most recent
  measurement. The same content ships as a Claude Code skill in
  `.claude/skills/operating-digline/`, and `tests/test_agents.py` fails if the
  two drift apart.
- **Added:** `digline-mcp`, the [MCP](https://modelcontextprotocol.io) server. A
  coding agent can read a digline result and measure a new one, and **cannot
  promote a baseline** — not because promotion is refused, but because there is
  no such tool. A refusal is a conversation an agent can argue with, retry, or
  decide is a bug; an absence is not. `migrate`, `view` and `report` are absent
  too: upgrade maintenance somebody chose the moment for, and two documents
  written for a person. Six tools, read and measurement only.
  ([ADR 0011](docs/adr/0011-the-mcp-server.md), and
  [`docs/mcp.md`](docs/mcp.md))
- **Added:** `run` takes a mandatory `acknowledge_calls` that must equal the
  suite's planned calls to the target. Called without it, the tool refuses **and
  hands back the number** — so the first call is the probe, and an agent cannot
  spend a hundred model calls without having stated the number. `AGENTS.md` §7
  as a contract rather than as advice.
- **Added:** the tool descriptions carry the playbook — the stopping rule on
  `run`, "promote the median, never the first green" on `list_runs`, "within
  noise explains, it does not excuse" on `compare`. A tool description reaches
  the model deciding whether to call the tool, which makes it the one place
  `AGENTS.md` reaches an agent that never read it. A test checks both
  directions, so a rule reworded in the file cannot leave a tool quoting one the
  project has stopped making.
- **Added:** `exit_code` on `compare --json`. It is the number `AGENTS.md` §6
  calls the contract, computed by the same function the process exits with — it
  is a field because the MCP server returns this same object and has no process
  to exit, and it is on both surfaces so the two cannot answer differently.
  `output_version` stays at **1**: added keys leave a consumer working.
  `digline diff` has no such field and must not.
- **Added:** `digline.wire`, the machine surface. Every `--json` the CLI prints
  and every response the server returns is built by one function, so two front
  ends cannot drift into two answers. `digline.cli` re-exports `OUTPUT_VERSION`
  and the exit codes, so `from digline.cli import EXIT_OK` is unchanged.
- **Changed, and breaking for anyone who followed the guide:** the suite loader
  moved out of the CLI. `from digline.cli.loader import load_suite` is now
  `from digline.host import load_suite`. `digline.cli` was two layers wearing
  one name — the host that reads the clock, asks git and imports your suite, and
  the terminal that parses arguments and prints. A second front end needs the
  first and not the second. `git_commit`, `utc_now_iso`, `load_target` and
  `read_artifacts` moved with it. (ADR 0011 §7)
- **Added:** `digline diff <run1> <run2>` — what differs between two runs,
  neither of them a baseline. It answers *"should I switch?"* where `compare`
  answers *"did it get worse?"*: prompt A against prompt B, one model against
  another, temperature 0.3 against 0.7. It is a **report and never a verdict**,
  so it **always exits 0** on a completed report — a verdict exists only
  against an approved reference, and neither side of a diff was approved by
  anybody. A separate command rather than a flag on `compare`, because the exit
  code is the contract and nobody should have to remember which mode they are
  in. (ADR 0008, and [`docs/diff.md`](docs/diff.md))
- **Added:** the report is **symmetric**. Swapping the two arguments swaps the
  columns and nothing else — the same checks, the same counts with the two
  "favour" figures exchanged, the same intervals. It carries no "reference", no
  "before" and "after", no "regressed" and "improved": none of those words is
  true of two runs neither of which was approved. Both locales, and `--json
  counts` / `--json full` with a symmetric structure and **no `worse` field** —
  the absence is the point.
- **Added:** where both sides were sampled, each row shows the two recorded
  min–max intervals, and the headline will say *"2 of `<run>`'s advantages
  exceed both runs' observed intervals"* — the strongest sentence two
  unapproved runs support. Where the intervals overlap the row says the two are
  not distinguishable by that check, as **evidence beside the count and never
  an excuse**: a diff has no baseline, so no interval has the standing to
  overrule a difference. Where nothing was measured on both sides the sentence
  is not printed at all, rather than printed as "0 of …".
- **Changed:** `digline view`'s compare screen now chooses. Against the
  **baseline** — including the default — it is still the verdict document;
  against **any other run** it is the diff report. Since 0.4.0 that screen
  rendered the verdict for every pair, which put two candidates under a heading
  asking "Did it get worse?" beside a column called "Reference". ADR 0008
  closes it in the release that states the principle.
- **Refused:** a diff needs both runs measured the same way. Different rules
  (`config_hash`) and different judges (the ADR 0005 identity set) are refused
  by name, with the remedy in the message — including the case where one side
  recorded a judge and the other recorded none, which cannot be established as
  a match. Crossing a tenant or a suite name raises, as it does in `compare`.
  The **target is free**, and that freedom is the feature.
- **Unchanged:** `SCHEMA_VERSION` stays at 9 and `OUTPUT_VERSION` stays at 1.
  No run needs migrating, no baseline needs re-promoting: everything `diff`
  reads has been in the document since 0.4.0. Two runs recorded before this
  release diff against each other with no ceremony.
- **Added:** `by_group=True` on an aggregate — precision and accuracy **per
  class**, beside the whole-run figure and never instead of it. A `Case` gains
  an optional `group` (so `cases.json` and a TOML suite carry it with nothing
  to learn), and every aggregate that asks expands into one instance per group
  present in the cases, named `precision[group=refunds]`. Thresholds, tolerance
  and the ADR 0006 §7 noise floor are inherited and computed over the group's
  cases: the same machinery on a smaller set, no new semantics anywhere. An
  aggregate over the whole run is an average, and an average carries a class
  that is broken. (ADR 0010)
- **Refused:** there is no `Precision(group="x")`. You get every class or none
  — the class that degrades is the one you were not watching, so watching the
  three you already suspect is watching your own assumptions. In a TOML suite
  `group` on an aggregate is an unknown parameter, and the message points at
  `by_group`. No weighting, no group hierarchies, no cross-group comparison:
  each is a different question, and the last one is a real one, deferred rather
  than declined.
- **Changed:** `digline view`'s run grid sorts its measure columns — whole-run
  figure first, then that family's groups alphabetically — instead of taking
  them in the order they arrived. Arrival order was the newest run's order, so
  a group only older runs carried landed last and the columns rearranged
  themselves as runs came and went.
- **Changed:** the report explains a combination it can now show often — a
  measure **below its threshold beside an answer of "no"**. `compare` gates on
  movement, so a class that failed in the reference too is `unchanged` and the
  pipeline stays green. Both facts are true, and the sentence is printed under
  the figures rather than left for a reader to mistake for a defect.
- **Changed:** the `classifier` example ships its third act, and **four of its
  twelve figures are red**: precision and accuracy for `travel` and for
  `tools`, at the bars it always declared. Every run agrees and every one of
  those intervals is zero-width, so the noise floor itself certifies the
  failure is real. Nothing was tuned to make the demo green — that would be the
  vacuously green assertion shipped as the thing people copy first.
- **Unchanged:** a suite that sets `by_group` nowhere is byte for byte the
  suite it was — same `config_hash`, same identities, same run file. That
  covers baselines promoted **before** this release: an aggregate's identity is
  what `compare()` pairs on, so neither `by_group` nor `group` enters it. Set
  the flag and `config_hash` does move, because the suite now declares more
  gates: comparable, and not promotable until you re-promote deliberately.
  `SCHEMA_VERSION` stays at 9 — an expanded aggregate is an ordinary verdict
  under an ordinary name — and no plugin needs a release.
- **Fixed:** an aggregate whose ratio sits on a rounding boundary raised
  `ValueError` instead of producing a verdict — 14 of 21 cases against a
  threshold of `0.666667` crashed the run's gate. The status was decided from
  the unrounded ratio while `Verdict` re-derives it from the score it stores at
  six decimals, so the two disagreed by one part in a million. Both numbers are
  now rounded before the comparison, as the per-case and sampled paths already
  were.
- **Fixed:** `Case(expected="")` is refused. An empty expectation scored a
  perfect 1.0 against an empty output — `levenshtein`'s both-empty branch and
  an optional `expected` are each defensible, and together they were a check
  that could not fail. Refused where the case is declared, so both entrances
  are covered: Python and `cases.json`. `expected=None` stays legal; absence is
  not emptiness.
- **Added:** `digline --version` prints the version and exits 0, with no
  subcommand.
- **Fixed:** `digline.__version__` said `0.4.0` while the release was `0.5.0`.
  It is now read from the installed distribution's metadata, so it cannot drift
  again, and a new gate holds every remaining hand-written version claim to
  `pyproject.toml`: each one is either pinned or registered as a record of a
  version that has already shipped. Bump the release and any claim nobody
  updated fails by file and line. Two sentences that named a version for no
  reason were reworded without one — a claim that cannot go stale beats a gated
  one — and the image's minor tag, documented as `0.4` since 0.5.0 shipped, is
  correct again.
- **Fixed:** an example could cap digline below a release able to read its own
  committed baseline. `uv sync` in an example installs the newest release the
  cap admits, and `run_from_json` refuses any schema but its own, so the wrong
  ceiling makes the example unrunnable by the only person it is for — it had
  already happened once, four baselines deep. It held by luck until now: schema
  9 arrived in 0.4.0 and the caps admit 0.4.0. `tests/test_example_caps.py`
  makes it hold by construction, with the schema each release wrote pinned from
  its tag, and a release cannot be cut without recording what it writes.
- **Changed:** the official image is built and smoke-tested on every change to
  it, not only by the workflow that publishes it. Same context, same quickstart,
  no registry — the smoke moved into `docker/smoke.sh` so the two workflows run
  one script rather than two copies. The job is gated on the paths that decide
  what the image is, because the Dockerfile installs from PyPI and a change
  under `src/` cannot change the image being built.
- **Fixed:** `digline report` no longer refuses a run that has no baseline. It
  used to say *"run it, look at the result, then promote"* while being the only
  way to look — a dead end whose first victim is always someone on their first
  run. It now renders the run on its own: the same header, aggregates, files
  under test and configuration, with the cases grouped by what each verdict
  **is** — met its threshold, did not, could not be judged, set aside — instead
  of by what it did against a reference it does not have. Where the verdict
  goes, the document states the fact rather than answering a question it cannot
  ask: *"No reference to compare against."* Both locales.

  No flag decides this, the way `--redacted` is not what makes a report
  redacted: complete or redacted follows from the run, comparative or not
  follows from whether a reference exists. It **never exits 1** — "worse" is a
  relation and there is nothing to be worse than — but a case the suite could
  not judge still exits 2, because that is a fact about the harness rather than
  about a reference. `digline compare` is unchanged and still refuses: a
  comparison needs a reference, a document does not.
- **Changed:** a judge that returns no text now says so. An empty completion is
  a legal *output* — the assertions get to fail it, and that is unchanged — but
  it is not a legal *judgment*: there is nothing to parse, so nothing was
  judged. The verdict was already `error`; what was wrong was the sentence,
  which reported that the reply held no JSON object and sent whoever read it
  looking for malformed JSON that was not there. It now names the fact first
  and the likely cause second, marked as the inference it is: *"output hit the
  max_tokens cap (512 of 512) — likely truncated before the first character"*
  against *"output well under the cap (7 of 512) — a non-text reply or a
  refusal"*. The two need different actions, and raising the cap fixes only one
  of them.

  The check sees past an assistant **prefill**, which is what makes it work for
  the provider most likely to be judging: Anthropic's judge opens the reply with
  `{` so the model's output is an object either way, and a model that produced
  nothing arrived as `"{"` rather than as `""`. No plugin changed and none needs
  a release. The provider's own `finish_reason` is still not reported — it does
  not reach this layer — so the cause is stated as a reading of the token
  counts and never as the provider's word.

## 0.5.0 — 2026-09-08

digline 0.5.0, with digline-anthropic, digline-openai and digline-bedrock at
0.3.0. The plugins move because they now register themselves, and their
`digline>=` floor moves with them: a plugin at 0.3.0 needs a core that has
`Provider`, and claiming otherwise would resolve for somebody and then fail on
import.

- **Added:** a suite can be **TOML**. `digline run --suite eval/suite.toml`
  reads `[suite]`, an ordered `[[assertions]]` list with the check named by
  `type`, and a `[target]` that is either an HTTP endpoint or a provider. The
  extension chooses the format; there is no new flag. Cases are always a
  separate file, because a rule and a case change at different rhythms and a
  diff has to say which one moved. The loader builds the same objects the
  Python form builds — the same assertion identities and the same
  `config_hash` — so a suite can be ported between the two forms **without
  re-promoting its baseline**. (ADR 0007, and
  [`docs/declarative.md`](https://digline.dev/product/declarative/))
- **Added:** providers are found through **entry points**. Each plugin
  registers its name under `digline.providers`, and a suite names a judge or a
  target by coordinate — `judge = "anthropic/claude-haiku-4-5"`, which is the
  same `provider/model` identity a run already records. Resolution is by name
  and never by import: nothing shipped with digline imports a plugin, and
  resolving one provider does not load the others. Fixed decision 6 in
  `CLAUDE.md` has said this since the first commit; this is the release where
  it is true. (ADR 0007 §3)
- **Added:** `HttpTarget(body=…)`, a table shaped like the payload whose
  leaves name case fields — `question = "case.vars.question"`. One level of
  reference and no expressions, so the nesting, the arrays and the types of a
  real body survive. Additive: `request=` is untouched and remains what a body
  that has to be *computed* is written with. A reference that names no case
  field is refused when the suite loads, not once per case half way through a
  run.
- **Added:** `examples/quickstart-toml/` — the two-file suite against a local
  stub, with no Python in it and no key anywhere. The stub reports `config`
  like a real service, so the example shows the sentence that says the answer
  got worse while the model did not change.
- **Changed:** what a TOML suite cannot express, it refuses **by name**. An
  unknown key is a load error with the near miss when there is one — a
  silently dropped `treshold` would be a check running on the default that
  passes — and a custom judge, a computed body, a custom assertion or a
  `disclosure` gets a sentence saying which wall it is and where to go. A
  credential is refused outright: there is no `api_key` in this format, and
  each provider's SDK reads the key from the environment.
- **Note:** `disclosure` is not settable from a data file, deliberately. What
  it widens is what leaves a perimeter, and a suite that is data cannot widen
  it — in world 3 that is a security property, not a missing feature. A suite
  that genuinely needs to disclose more is a `suite.py`.
- **Added:** an **official container image**, `ghcr.io/digline/digline`, with
  the three plugins already in it. `docker run -v $PWD:/work
  ghcr.io/digline/digline:0.5.0 compare --suite eval/suite.py` runs the whole
  cycle with no Python installation, which is what a CI job that is not a
  Python job has to have. Tagged `:0.5.0`, `:0.5` and `:latest`, built on the
  release tag for `amd64` and `arm64`. The versions it carries are read out of
  `docker/Dockerfile` and gated against this workspace, so an image that lags a
  release fails the build instead of quietly running the version before it. It
  writes into the mounted repository, as the user who owns it and not as root —
  decision 2, checked on the filesystem before anything is pushed.
  ([`docker/README.md`](https://github.com/digline/digline/blob/main/docker/README.md))
- **Added:** a published security posture. `SECURITY.md` says that the
  supported version is the latest release and nothing else, points reports at
  GitHub's private vulnerability reporting, and states the scope: jailbreak and
  prompt injection **of the models under test** are what digline measures, not
  a vulnerability in digline. There is no bounty; there is a fast reply.
- **Note:** ADR 0008 records the **two-run report** — the decision, not the
  command. `digline diff` is not in this release; the ADR is here because the
  design was settled in this cycle and the format it fixes is the one the next
  release will implement. ([ADR 0008](https://digline.dev/product/adr/0008-the-two-run-report/))
- **Unchanged:** `SCHEMA_VERSION` stays at 9. No baseline needs re-promoting,
  no run needs migrating, and no example was re-recorded: nothing downstream
  can tell how a `Suite` was built, which is the point.

## 0.4.0 — 2026-09-02

digline 0.4.0. The plugins stay at 0.2.0: a sample is taken by the driver,
which calls a target the same way it always did, so nothing in this release
changes a protocol they implement.

- **Added:** a **noise floor**. A sampled check now records the raw per-sample
  scores and the interval they span, and `compare` reads the *baseline's*
  interval: a movement that lands inside it is `unchanged`, with
  `within_noise` on the delta and a sentence saying so in the report and in
  `--json`. Nothing rescues a flip, an interval of zero width is not a floor,
  and a baseline with no interval keeps the absolute rule. Two controls now
  exist and the reason says which one spoke: `tolerance` is *declared* — what a
  reviewer allows — and this one is *measured*. (ADR 0006)
- **Added:** aggregates get an interval of their own. Precision and accuracy are
  computed once per run and so have no samples, but the noise they need sizing
  against is real — one case in twenty-one moving and coming back was what
  prompted the ADR. The driver evaluates each aggregate once more per sample
  index and records those N values. No call to a target, no call to a judge, and
  the recorded score is unchanged. (ADR 0006 §7)
- **Added:** `digline run` announces the multiplied call count on stderr before
  the first call — `20 cases × 5 samples = 100 calls to the target`. Arithmetic
  over the declared suite; a suspended case is not counted, and a `Repeated` is
  named with its own factor. A money estimate is deferred to an ADR of its own:
  it would need a new optional method on every target. (ADR 0006 §8)
- **Changed:** `SCHEMA_VERSION` 8 → 9, additively. **No baseline needs
  re-promoting and no example was re-recorded**: the score is still the mean, so
  every stored number is the one this release computes, and the migration
  *derives* the new fields from the `metadata["scores"]` a sampled run already
  carried. A run at `samples=1` gains only the version number. Run
  `digline migrate` after upgrading — a stored run at schema 8 is skipped by a
  scan and refused by name until you do. Aggregate intervals are the one thing
  migration cannot supply; they arrive with your next promotion.
- **Added:** `examples/langchain/` — a LangChain pipeline evaluated in process:
  the target is a function that invokes the chain, so there is no server and no
  HTTP. The default path runs on LangChain's own `FakeListChatModel`, which is
  what CI runs — no key, no network — and `DIGLINE_LIVE=1` puts a real model
  under the chain and `AnthropicJudge` behind the rubric. Tested against
  langchain 1.3.18.
- **Added:** `ci.yml` builds the digline.dev site on every push — the site's own
  config and its own sync script, `mkdocs build --strict` — so a relative link
  in an example README, or an example with no entry in the site's nav, fails on
  the pull request instead of in `publish.yml`, where the build runs *after*
  PyPI. `tests/test_examples.py` checks the nav entry too, and names the example
  and the line to add. Both are on the pre-tag checklist in `RELEASING.md`.
- **Note on 0.3.0:** the tag `v0.3.0` is the release that is on PyPI and needs
  nothing done to it, but the examples at that commit do not resolve — they
  still pinned `digline<0.2` while their baselines had moved to schema 8, and
  `examples/langchain4j/` was missing the `[tool.pyright]` block that keeps
  pyright out of the virtualenv. Three commits on `main` after the tag fixed
  both, along with the README links that failed the site build. If you are
  reading the examples, read them from `main`, not from the tag.

## 0.3.0 — 2026-09-01

digline 0.3.0. The plugins stay at 0.2.0: nothing in this release changes a
protocol they implement, and `config` is still the optional property it was.

- **Added:** `HttpTarget(config_path=…)`. An application digline cannot import
  can now say which model answered and how it was set up, in the same answer
  that already carries the cost — so a run from a Java or Go service is as
  complete a document as one from a plugin, and `compare` names a model change
  instead of reporting the configuration as unchanged (ADR 0005 §8). Left out,
  the target declares nothing, exactly as before.
- **Added:** `examples/langchain4j/` — a Spring Boot + LangChain4j service with
  one endpoint, the suite that evaluates it, and the CI gate. The walkthrough
  for a team whose application is not Python.
- **Fixed:** every example's CI workflow promoted the fresh run and *then*
  compared it, which compares a run with itself and passes whatever happened.
  They now compare against the baseline committed in the repository and key on
  the exit code. `prompt-first` and `rag` are shipped red on purpose, so theirs
  assert exit 1 — a green run there means the example stopped demonstrating
  what its README claims.
- **Fixed:** the four shipped example baselines were still schema 7 and could
  not be read by 0.2.0 at all — `compare` against them raised. Migrated in
  place. The workflow bug above is why nobody noticed.
- **Changed:** `execute()` asks a target for its `config` twice, before the
  first case and after the last, and records the second answer. A target that
  declares statically gives the same answer both times; nothing a plugin does
  changes.

## 0.2.0 — 2026-08-31

digline 0.2.0, digline-anthropic 0.2.0, digline-openai 0.2.0,
digline-bedrock 0.2.0. **Run files move to schema 8**, so stored runs and
baselines must be migrated once: `digline migrate --suite <your suite>` rewrites
them in place, and until it is run, `compare`, `report` and `promote` refuse a
schema-7 document rather than half-reading it. Migration is not a re-promotion —
the baseline keeps its key, its date and its scores, gains an empty
configuration, and compares as `unknown` against it.

- **Added:** a run records the configuration of the system under test —
  provider, model, token cap, temperature, region, endpoint host, and the shape
  the answer was asked for — as `target_config`, and the judge's as
  `judge_config` (ADR 0005). Not folded into `config_hash`: two runs at two
  temperatures stay comparable, which is the experiment.
- **Added:** `compare` names what moved instead of hashing it. The report, the
  terminal and `--json` say `temperature 0.3 → 0.7`, and where a regression
  lands in the same comparison the report says *"this drop coincides with
  temperature 0.3 → 0.7"* beside it.
- **Added:** a suite that grades with several judges records **which**
  instruments graded, one identity per distinct `provider/model`. Replacing one
  of two judges is reported as one removed and one added — and reported more
  strongly than a target change, because the scale moved rather than the thing
  measured.
- **Changed:** the headline no longer uses "configuration" for two different
  things. The first sentence is now **"The suite is unchanged from the
  reference."** — the rules — and "configuration" is left to mean how the
  system under test was set up. Both locales, the terminal, and `view`'s
  `OLDER SUITE` marker. A pipeline matching on the sentence rather than on
  `--json` needs updating.
- **Changed:** a plugin's `Target` and `Judge` now answer a `config` property.
  It is **optional**, like `preflight` and `artifacts`: a plain-function target
  and a hand-written fake judge keep working and simply record nothing.
- **Compatibility:** `SCHEMA_VERSION` 7 → 8, additive. A baseline with no
  recorded configuration compares as `unknown` rather than as a change.
  `OUTPUT_VERSION` is unchanged: `--json` only gained keys.
- **Privacy:** a model id and a decoding parameter travel in clear; `base_url`
  is recorded as a host and is withheld under redaction, exactly as an artifact
  is (ADR 0003 §4). No `Disclosure` releases it. `prefill` is not recorded —
  it is prompt, so it belongs to `Suite.artifacts` — and neither are
  `additional_request_fields`, `extra_body` or `token_param`.

## digline-bedrock 0.1.0 — 2026-08-28

Tag `digline-bedrock-v0.1.0`; nothing in the core changed.

- **Added:** `BedrockTarget`, `BedrockJudge` and `BedrockClaimJudge`, on the
  Converse API. The region is resolved at construction, not at the first call,
  so a missing one fails before anything is paid for; `bedrock_pricing(region)`
  is the price list for the region you actually called, and `free()` covers a
  model billed by provisioned capacity.
- **Added:** ARNs are scrubbed out of error messages — an account id does not
  belong in a `Verdict.reason` that ends up in a committed baseline.
- **Added:** the cache-read convention was verified against the live API:
  Converse reports cached input **outside** `inputTokens`, so it is added, not
  subtracted, when the cost is computed.

## 0.1.3 — 2026-08-28

Tag `v0.1.3`: digline 0.1.3, digline-anthropic 0.1.1, digline-openai 0.1.0.

- **Added:** `JudgeBase` in `digline.targets` is public API. A plugin now ships
  a target *and* a judge — `Target` + `Judge` + `ClaimJudge` — instead of the
  core owning a judge it cannot call (ADR 0004).
- **Added:** `digline-openai`, with `OpenAITarget`, `OpenAIJudge` and
  `OpenAIClaimJudge`. `base_url` points them at any OpenAI-compatible provider,
  and the JSON parser is lenient: `response_format` is an optimisation, so a
  provider that refuses it falls back to reading the object out of the reply.
- **Added:** `AnthropicJudge` and `AnthropicClaimJudge` in `digline-anthropic`.
- **Added:** a judge counts what it spends — `calls`, `spent_usd`, `latency_ms`
  — so the budget covers the judging, not only the answer under test.
- **Docs:** "Requires Python 3.12+" in the README and on each plugin's install
  page, where it is read before the install fails instead of after.

## 0.1.2 — 2026-08-27

- **Fixed:** a rubric score landing exactly on the threshold inside `Repeated`
  produced `error` instead of `pass`.
- **Changed:** every assertion that asks a judge now sends one prompt shape —
  instruction first, `Output to judge:` last and once, exported as
  `JUDGE_OUTPUT_LABEL`. `Faithfulness` used a different label and a trailing
  line; judges that parsed the old shape need updating.
- **Added:** `HttpTarget`, for an application digline cannot import.

## 0.1.1 — 2026-08-27

- **Changed:** `digline --help` describes the command instead of printing the
  module's docstring.

## 0.1.0 — 2026-08-26

- First release: the offline cycle — write a suite, run, promote, compare,
  report — with the baseline committed in your own repository.
