# ADR 0083 — Re-judging another suite's recorded answers

- Status: accepted 2026-12-11
- Shipped: unreleased
- Noted: 2026-12-20 (P-1975). **Built for schema 27**, which no release
  carries yet, so *Shipped* above does not move. What the code settled is
  beside §3, §5 and §9
- Date: 2026-12-11
- Opens: one option of `digline rejudge`, `--from-suite NAME`, and one key
  of the run document, `rejudged_from_suite`, asked of schema train 27. Two
  keys of the JSON contract, and `OUTPUT_VERSION` 8 → 9 with that train (§9).
  No `JOURNAL_VERSION`, because `rejudge` writes no journal. No entry in the
  layout of `.digline/<tenant>/`
- Answers: [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md),
  *Not decided here*, *"Re-judging across suites"*
- Amends, by a dated note beside the place it amends, the text kept as
  written: ADR 0015, *Not decided here*, whose item on re-judging across
  suites this record answers. [ADR 0067](0067-calibrating-the-judge-against-a-person.md)
  §1 (d) gains a refusal (§6) and keeps every sentence it has
- Depends on: the correction of 2026-12-11 (#1181), under which `rejudge`
  refuses a partial measurement (§8)
- Assumes: fixed decisions 3, 4, 8 and 9; ADR 0015 §6, §7 and §8; ADR 0018
  §4; ADR 0044 §3.4, the chain a delete follows; ADR 0076 §3; ADR 0034 §4,
  the projection gate
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. The source is read
  from the suite's own tenant, and a document of another tenant is refused
  as every replay refuses it (decision 8)
- Number: 0083. Swept on 2026-12-11 across every ref this clone holds (`git
  log --all` on `docs/adr`), every worktree of this repository and the open
  pull requests: the highest number taken anywhere was 0082
- Owed: the three lines on digline.dev that every new record needs

**How to read the clauses.** *Derived* names the record or the code it
follows and is checked against it. *Ruled* is a decision Alessandro took
before this record and is transcribed. *New* is decided here.

## Context

**The use.** Two suites measure two aspects of the same output, for example
whether an agent's reply is correct and whether it keeps to a policy. Each
suite declares the same cases and the same target, and each `digline run`
calls the target for itself. The answers are asked for twice and paid for
twice, and they are two samples of the same system where one would do.
`rejudge` exists to judge recorded answers again without calling the
target, and it does that only with the suite that recorded them.

**Why it stops there, read on `main` at `1291f133`.**

- `cmd_rejudge` reads the source with `read_run(store, suite, key)`
  (`src/digline/host/resolve.py:249`), which addresses it as
  `RunRef(tenant=suite.tenant, suite=suite.name, key=key)`. A suite cannot
  address another suite's run.
- A document filed under one suite that declares another is refused,
  `SuiteMismatchError` (`src/digline/store/protocol.py`).
- `Replay` (`src/digline/run/replay.py`) pairs a source's answers with the
  suite's cases by `case_id` alone, and its refusals, `_check`, never read
  the source's suite name. The pairing is already the one a cross-suite
  replay needs. What is missing is the address and the declaration.

**The one way around it, and why it is not one.** A second suite declared
under the first one's `name` reads the first one's runs. It also files its
own runs into the first one's history, where `latest`, `where`, `log` and the
register read them as that suite's. Read from the code, not reproduced.

**What ADR 0015 left open.** *"`rejudge` uses the current suite by design,
and the cross form raises a pairing question (`case_id`s that may not exist
on both sides) that deserves its own answer rather than a flag."* §2 gives
that answer: the rules `Replay` already applies, unchanged.

## Decision

### 1. The form

*Ruled* (the form), *new* (how the source is named):

    digline rejudge --suite eval/policy.py --from-suite correctness --run KEY

**`--from-suite` takes a suite's name, not a file.** The source suite is
named the way a run directory is named in the store: within the tenant of
`--suite`, under the same root. The name is enough because nothing of the
source suite's declaration is read. A re-judge reads a stored run
document and judges it with the suite that was loaded. Loading the source
suite's file would import its module, the application it imports and its
target, all to learn a name the store already holds.

- The name is held to the store's rule for a path component, and refused by
  `PathRefusedError` where it is not one, as every name that becomes a
  directory is.
- `--from-suite` naming the suite of `--suite` is refused, with exit 64: it is
  `rejudge` without the option, and two spellings of one act would be two
  places to keep alike.
- `--run` is a key or `latest`. `latest` is resolved among the source
  suite's runs with the rule `--run latest` follows everywhere: partial
  measurements and re-judges are stepped over, and the newest of each is
  named on stderr (ADR 0076 §3). The note names the source suite.
- `--from-suite` beside `--reviewed` is refused, with exit 64 (§6).

### 2. What is refused

*Ruled*, the refusals of today's `Replay`, unchanged and in its order:

1. the tenants differ (decision 8);
2. the stored run is a partial measurement (§8);
3. the stored run recorded no answers;
4. a case the suite declares, other than one it sets aside, a calibration
   case or a reviewed answer, has no recorded answer in the stored run;
5. an answer is withheld or over the size ceiling;
6. a case recorded a number of answers other than the suite's `samples`;
7. a trajectory check reads what the stored run did not record.

Each refusal arrives before the first judge is paid. A case the source
holds and the suite does not declare is not read, as today.

### 3. The identity of what produced the answers

*Ruled* (verified where recorded, declared where not, never silent); *new*
(which outcomes refuse).

The source's answers were produced by the source's target. The suite of
`--suite` declares a target of its own, and a cross-suite re-judge claims
that the two are one system. That claim is checked on what both sides
record, field by field:

- **The target's configuration.** The source run's `target_config` beside the
  configuration the loaded target declares (`target_config` in
  `src/digline/run/driver.py`, read before any call), compared by
  `config_deltas` (`src/digline/core/compare.py`).
- **The files under test.** The source run's `artifacts` beside the files
  the suite declares, read by the host as `run` reads them, compared by
  digest with the outcomes `artifact_deltas` gives between two runs in the
  same module. That function takes two runs today, and the code decides
  whether it is called on a run built from the declaration or split.

What each outcome does:

- **`changed`, `new` or `missing` on a field both sides recorded refuses**,
  with exit 64, naming the field. The re-judge would judge another system's
  answers under this suite's name, and its run would sit in this suite's
  history.
- **`unknown`**, a side that recorded nothing, does not refuse. The field is
  **declared by the person and not verified**. The run records which fields
  were verified (§4). `rejudge` says it on stderr, and `compare` says it in
  its sentence. It is never left out in silence.
- **The empty configuration is where this bites first.** A plain function
  target declares nothing, so its runs record `{}`, and `config_deltas` reads
  that as *not recorded*. A re-judge between two suites whose target is a
  function is therefore always declared on its configuration, and verified
  on its files only where the suite declares them. Whether `{}` means
  *declared empty* or *not recorded* is the empty container, and it has a
  record of its own. This one reads the outcome `config_deltas` gives today
  and does not depend on that record.
- **The cases are paired by id, and that is a declaration too.** The run
  document does not record a case's variables (`cases_digest` lives in the
  journal alone, `src/digline/run/suite.py`), and a target renders the
  question inside itself. So two suites' `c1` naming the same question is
  the person's claim, and nothing here can verify it. The sentence of §5
  says *paired by case id* beside the identity clause, every time.

*Noted 2026-12-20, as built.*
- **What the provider said answered is not compared.** The target of `--suite`
  has made no call, so it has observed no `resolved_model` and no
  `fingerprint`. `config_deltas` would read each as `missing`, and every run of
  a real provider would be refused for a field nobody declared.
- **A `base_url` leaves the configuration unverified.** `config_deltas` withholds
  it, so its outcome is `unknown`: it refuses nothing, and a configuration with
  one `unknown` field is not in `verified`.
- **Files on one side alone are not a difference.** A document writes no
  distinction between a suite that declared no file and one that recorded none
  (ADR 0084, *Not decided here*). So `artifacts` is compared where both sides
  hold at least one, and there a file on one side is refused.
- **A caller of `digline.run.rejudge` who declares nothing is refused** a run of
  another suite, which the function used to take in silence.
- **The environment is not compared**: the run carries the one `--suite`
  declares, and the answers may have been recorded in another. Open.

### 4. What the document says

*Ruled* (a key beside `rejudged_from`, schema train 27); *new* (its shape).

    "rejudged_from": "<the source run's key>",
    "rejudged_from_suite": {"suite": "<the source suite's name>",
                            "verified": ["artifacts", "target_config"]}

- `suite` is the source suite's name.
- `verified` lists, sorted, the fields of §3 that were recorded on both sides
  and compared equal, from the closed vocabulary `artifacts` and
  `target_config`. An empty list is an identity declared by the person on
  every field.
- **Absent is a re-judge from its own suite**, which is every document
  written before schema 27 and every re-judge without `--from-suite`. The
  key is present only where `rejudged_from` is present: a document with the
  first and not the second is refused by name.
- Everything else is `rejudge`'s, for ADR 0015 §6's reasons. The judge's
  configuration is measured now. The target's configuration, the artifacts
  and `modules_unchecked` are carried from the source. `config_hash` is the
  suite of `--suite`'s. `created_at`, `git_commit` and `digline_version` are
  this evaluation's.
- The run is filed under the suite of `--suite`, which is the suite it
  declares, so `SuiteMismatchError` has nothing to refuse.

### 5. The readers

*Ruled*, *derived* from how every reader already treats a run that declares
`rejudged_from`:

- **`promote` refuses it**, `ReplayedRunError`, as ADR 0015 §7 has it. This
  record does not change §7 (*Not decided here*).
- **`compare` accepts it and declares it.** Today's clause, *"The answers in
  this run were replayed from a stored run, not measured: the target was not
  asked anything."* (`src/digline/report/text.py`), names the source suite
  where there is one: *"The answers in this run were replayed from a run of
  suite '{suite}', paired by case id, not measured: the target was not asked
  anything."* The identity clause follows it. Either *"The target's
  configuration and files were checked against that run's."*, naming only the
  fields in `verified`, or *"That the target is the same is declared, not
  verified: neither side recorded what would show it."* Both are given in
  `en` and `it`, through `headline()`, so the terminal and the report say
  one sentence.
- **`--run latest`, `where` and the estimate step over it** (`stepped_over`
  in `src/digline/host/resolve.py`; `src/digline/host/where.py`;
  `src/digline/host/estimate.py`). `where`'s line on the newest run being a
  replay names the source suite beside the key.
- **`delete` already follows the chain.** `_plan_replays`
  (`src/digline/store/file_store.py`) reads every document of the tenant, in
  every suite's directory, for its `rejudged_from` (ADR 0044 §3.4). Deleting
  a source run removes the cross-suite re-judges made from it, leaves first,
  with nothing to add. The walk matches by key across the tenant's suites,
  and two suites can hold a run with the same key (§9). So the code that
  builds this matches a cross-suite re-judge on its key and its
  `rejudged_from_suite` together.
- **Every reader that links or reads the source by its key reads it in the
  source suite**: `_source` in `src/digline/host/reading.py`, the `Replay`
  line of `src/digline/report/log.py`, and the chip of
  `src/digline/report/pages.py` that links `rejudged_from`. Read in the
  suite of the document, a source in another suite is a link to nothing.
- `log`'s spread excludes it as `rejudged`, and the register records
  `run_rejudged`, as for every re-judge.

*Noted 2026-12-20, as built.* The clause on what is declared does not say
*"neither side recorded what would show it"*: one side may have recorded it, as
an application's reported configuration is. It ends at *declared, not verified*.
Where one of the two was checked, the sentence says which, and says the other
is declared. The same words are on `rejudge`'s stderr, in `explain` and in the
report.

### 6. No rubric comparison across suites

*Ruled.* `rubric_comparison` (`src/digline/core/rejudged.py`) pairs a
re-judge's verdicts with its source's by check name, because a corrected
rubric changes a check's identity and keeps its name (ADR 0067 §1 (d)).
Across two suites, a name shared is not one check corrected. It is two
suites' checks that happen to share a word.

- `rubric_comparison` returns no comparison where `rejudged_from_suite` is
  present.
- `_source` reads nothing for one.
- `--from-suite` beside `--reviewed` is refused (§1), since a round on the
  reviewed answers is that comparison's command.

### 7. The cost

*Ruled* (target zero, judge real); *derived* (where a budget reads it).

- **The bill.** The run's `usage` carries a target line of zero calls.
  `execute` writes `NO_CALLS` for the target whenever it replays
  (`src/digline/run/driver.py`, ADR 0025 §3). The judge's line is what the
  judge spent. `rejudge`'s plan sentence says *no call to the target*, and
  the estimate never reads a re-judge.
- **A `CostBudget` of the suite of `--suite` judges the cost the source
  measured.** `Replay.__call__` hands each recorded answer's `cost_usd` to
  the driver, `default_mapper` copies it into `EvaluatorInputs.cost_usd`, and
  `CostBudget.__call__` reads it (`src/digline/core/assertions.py`). The
  figure is what the source suite's target spent on that answer, recorded
  in the source run's `RecordedResponse.cost_usd`, and the same holds for
  `latency_ms`. That is right, because the answers are the same answers. It
  is said in `docs/rejudge.md` beside the cross-suite form.
- **What a replay does not hand back** is unchanged, and also said there. A
  check reads no `usage` and no `unpriced`, because a replay passes neither,
  so a budget over an answer whose cost was not computable says *missing*,
  not *not computable* (`docs/rejudge.md`, *What a check reads in a
  replay*).

### 8. A partial source

*Derived* from the correction of 2026-12-11. `rejudge` refuses a stored run
that is a partial measurement, in either form, before anything else but the
tenant. A cross-suite re-judge goes through the same `_check` and refuses it
the same way. Re-judging a partial measurement, from any suite, is not
decided here.

### 9. The contract and `OUTPUT_VERSION`

*Ruled* (the bump, and its reason); *derived* (the keys, read on
`main` at `1291f133`).

The keys of the JSON contract that a re-judge touches today were read from
`_lines(_SHAPES)`, the lines `tools/contract_diff.py` diffs:

    compare.rejudged: boolean
    compare.full.rejudged: boolean
    log.spread.excluded: map<…|rejudged|…>[integer]
    register_entry.outcome.rejudged: boolean
    register_entry.run.rejudged: boolean
    run_document.rejudged_from: string

This record adds two:

    run_document.rejudged_from_suite?: object {suite: string, verified: [string]}
    compare.rejudged_from_suite?: string

*Noted 2026-12-20, as built.* **A third key**, which the list above missed:
`log.replay.source_suite: string|null`. `log --json` carries the source of each
replay by its key, `replays[].source`, so it has the same change of meaning as
`rejudged_from`, and the same remedy. `compare.full` carries the same added key
as `compare`.

**`OUTPUT_VERSION` goes to 9, with schema train 27.** Where
`rejudged_from_suite` is present, `run_document.rejudged_from` names a run
of another suite. Its key and its type stay the same, and its meaning
changes: until now it named a run of the document's own suite. That is the
rule of 2026-10-12 as extended on 2026-10-25 (`RELEASING.md`), a value whose
meaning changes while its key and its type stay the same.

The harm is not only a *not found*. Two suites of one tenant can each hold
a run with the same key, so a consumer written before this record, resolving
`rejudged_from` in the document's own suite, can read the wrong run. A key
is the time to the microsecond and the `config_hash`
(`src/digline/core/run.py`, `key_of`), and `config_hash` does not include the
suite's name (`Suite.config_hash`, `src/digline/run/suite.py`). So the
collision needs two suites that declare the same checks and two runs at the
same microsecond. That is rare, and it is possible, and the bump does not
rest on its frequency: the change of meaning is enough on its own.

The `rejudged` booleans keep their meaning, *the answers were replayed*.

A bump of `OUTPUT_VERSION` is a minor (`RELEASING.md`, ruled 2026-10-25),
so the train leaves with a minor. The two added keys are folded into the
contract by the bump, as a bump folds `_ADDED`.

`tools/contract_diff.py 1291f133 <the code's head>` is the measurement, owed
by the pull request that builds this. It must print the two `added` lines
above and nothing else for this record. The tool was controlled on
2026-12-11: `main` against itself prints nothing, and `v1.6.1` against
`v1.7.0` prints 23 lines.

### 10. Schema train 27

*Ruled.* `rejudged_from_suite` rides schema train 27. A document of schema 26
holds no cross-suite re-judge, because none could be made. So the key's
absence is true of every one of them by construction, and the step
`26 -> 27` writes nothing for it (ADR 0014 §2). An older reader refuses a
document of 27 by its version, as for every train. The train's own record
says what else rides it and in which order.

### 11. The boundary and the projection

*Derived.* The source suite's name is the committing party's string, as
`Run.suite` is. It survives `redact()` in clear and stays in clear under a
projection: in `tests/test_projection_gate.py` it is class (b), beside
`$.suite`. `verified[]` is digline's vocabulary, class (a), checked for its
form. Nothing of the payload moves. The recorded answers stay in the source
run, inside the perimeter, and a re-judge writes them into its own run
under its own suite's `record_responses`, as today.

## Not decided here

- **Promoting a cross-suite re-judge.** ADR 0015 §7 refuses every re-judge
  because a replay's noise interval is the judge's alone. Where the source
  recorded several distinct samples per case, that argument is to be read
  again: the samples carry the target's variance, and the suite that judges
  them has never judged them before. Read again, not overturned.
- **Two suites run in one execution**, one call to the target and two runs
  that measured, each promotable: a different act from a replay, with its own
  questions about a budget over a cost two runs share (decision 4).
- **Replaying a tool's recorded result inside an application** whose agent
  takes a path other than the one recorded: its own record.
- **The empty container**, *declared empty* against *not recorded*, which
  §3 reads as it is today: its own record.
- **Re-judging a partial measurement** (§8).

## Consequences

- Two suites over the same output pay the target once and the judge once
  each.
- A cross-suite re-judge is never a reference. A suite that wants a reference
  of its own still runs itself, until the first item above is ruled.
- Where the target records nothing, the identity is the person's word, and
  the run and `compare` say so every time it is read.

## Test plan

Each test fails on the code before it, where a mutation is named.

- **The form.** `--from-suite` with its own suite's name, an unsafe name, and
  `--reviewed` are each refused with exit 64. `--run latest` steps over the
  source suite's partial measurements and re-judges and names them.
- **The refusals of §2**, one each through `--from-suite`, asserted on the
  sentence. A partial source is refused (§8).
- **Identity.** A recorded configuration that differs is refused and the
  field is named. `{}` on one side gives `verified: []` and the sentence in
  both locales. Equal recorded files give `verified: ["artifacts"]`.
  Mutation: compare by equality instead of `config_deltas`, and the `{}`
  case refuses.
- **The document.** `rejudged_from_suite` written and read back, and absent
  without the option. `rejudged_from_suite` without `rejudged_from` is
  refused by name. The `26 -> 27` step leaves a schema 26 document
  byte-identical but for the version.
- **The readers.** `promote` refuses. `compare` exits on the verdicts and
  names the source suite in the sentence and in `--json`. `latest`, `where`
  and the estimate step over it. `delete` of the source removes the re-judge
  from the other suite's directory. The page's chip links the source run in
  its own suite.
- **No rubric comparison.** A cross-suite re-judge holding reviewed answers
  produces no `rubrics` tally and no *source not held* line.
- **Cost.** The target line is zero calls, and a `CostBudget` of the
  judging suite passes or fails on the source's recorded `cost_usd`.
- **The contract.** `OUTPUT_VERSION` is 9, and `contract_diff.py` against `1291f133` prints the two
  added lines and nothing else.
- **The projection gate** classifies both new paths.
