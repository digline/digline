# ADR 0076 — A partial measurement: the cases and the samples chosen at launch

- Status: accepted 2026-12-09, by Alessandro Prandini, with the way this
  record recommends: `run --case ID… --samples N`, a run marked partial in
  its document, and `diff` for a partial against a partial (P-1823).
  Proposed the same day by the session that wrote it, at his request
  (P-1821), and accepted before any of it is built
- Shipped: unreleased
- Date: 2026-12-09
- Opens: `SCHEMA_VERSION` 26, by one key on a run, `partial`, on the schema
  train that leaves with 1.7.0, one bump for every passenger;
  `JOURNAL_VERSION` 4, by the same key on the journal's header. Added keys
  under `OUTPUT_VERSION` 7, which does not move. Two options on `digline
  run`, two parameters on the MCP server's `run`, one method on `Suite`. No
  entry in the layout of `.digline/<tenant>/`, and no `config_hash` moves
  for a run of the suite
- Amends, by a dated note beside the place it amends, the text kept as
  written: [ADR 0065](0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md)
  §3, *"No `--exclude` on `run`"*; [ADR 0017](0017-the-journal-and-the-resumed-run.md)
  §6, the fields a resume reads off the header. And `docs/api.md`, *A
  parameter reaches a suite through the environment*, which no record rules
- Leaves as written: [ADR 0014](0014-what-may-ride-a-schema-bump.md) §1 and
  ADR 0065 §2, the cases outside `config_hash`;
  [ADR 0006](0006-repeated-samples-and-the-noise-floor.md) §5 and
  [ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md), the noise
  floor is the reference's; [ADR 0008](0008-the-two-run-report.md) §1 and
  §3, `diff` judges nothing and needs one `config_hash` on both sides
- Assumes: fixed decisions 3, 4 and 7; [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §7, `rejudged_from` and the promotion it refuses, which is the precedent
  for every reading here; [ADR 0049](0049-a-run-that-judged-nothing-does-not-pass.md)
  §3, the cases a run is read against; [ADR 0064](0064-a-runs-cost-estimated-before-and-capped-during.md)
  and [ADR 0073](0073-the-cost-of-a-series-of-runs.md), the estimate, the
  ceiling and the series
- Touches, in `CLAUDE.md`'s *fixed* section: decision 3, applied and not
  changed: a partial measurement exits on what it measured and never stands
  for the suite. Decision 2: nothing, since a partial is a run in `runs/`.
  Decision 7: the method of §1 is one more way to measure without the whole
  matrix
- Number: 0076. Swept on 2026-12-09 across `origin/main` (`c0e63615`), every
  branch on the remote, every worktree of this repository and the open pull
  requests: 0075 is taken by the pull request that records ADR 0075 (#1152),
  not yet on `main`
- Owed: the three lines on digline.dev that every new record needs

## Context

Two frictions from a hand-written multi-turn agent in Python with a suite of
its own.

- **A few cases, replayed.** The person wanted to replay three or four cases,
  one of them ten times to learn whether a sample that failed was noise,
  without paying for the whole suite. `digline run` has no option for either.
  Calling the target by hand needs a `digline.run.Case`, and one built with an
  empty `expected` is refused. The person wrote two scripts that call the
  target, the expectations and the judge case by case.
- **The samples, chosen at launch.** The person wanted five cases sampled
  twenty times each, in four states of the system. `samples` belongs to the
  suite, which asks for three, the gate's number. They launched four runs per
  state and added them up with a script.

**What was read, at `c0e63615`.** Read in the code, not measured by a run.

1. **`run` chooses neither.** Its options are `--target`, `--meta`, `--json`,
   `--resume`, `--keep-errors`, `--max-cost`, `--series` and
   `--max-cost-series` (`src/digline/cli/main.py:2849`). The driver runs every
   declared case (`src/digline/run/driver.py:1724`), each `suite.samples`
   times (`driver.py:1003`). `docs/api.md` says so: *"No command passes an
   argument to a suite."*
2. **The samples are inside `config_hash` and the cases are not**
   (`src/digline/run/suite.py:1690`; ADR 0014 §1, ADR 0065 §2). A run at
   another sample count has another key, is refused by `promote`'s
   configuration check and by `diff` (ADR 0008 §3), and is left out of `log`'s
   spread. `compare` reports it as a configuration that moved, and does not
   refuse it.
3. **A case missing from a run is not a regression.** `compare` lists it as
   `missing`, beside *cases changed*, and the exit code reads `regressed`
   alone (`src/digline/core/compare.py:758`,
   `src/digline/wire/contract.py:470`). So a run of one case, compared with
   the reference, can exit 0: *Nothing got worse*. `promote` refuses it, by
   ADR 0065 §2's thirteenth condition.
4. **The sample count is bound into the suite at load.** `min_agreement` has
   to be reachable with the suite's samples (`src/digline/core/ratio.py:114`,
   `suite.py:1064`), so `"2/3"` is refused at ten. An `at_least "k/n"` needs n
   to be the samples times the repeats (`suite.py:1655`,
   [ADR 0067](0067-calibrating-the-judge-against-a-person.md) §7). A canary, a
   calibration case and a reviewed answer need at least two samples
   (`suite.py:1015`).
5. **A run over a subset of the cases already exists, marked.** `rejudge
   --reviewed` writes, under the suite's name, a run of the reviewed answers
   alone (`src/digline/run/replay.py:367`), marked `rejudged_from`. The store
   refuses to promote it (`src/digline/store/promotion.py:183`), `list` marks
   it `~` (`main.py:1218`), `where` steps over it when it reads the newest run
   that measured (`src/digline/host/where.py:403`), `log` leaves it out of the
   spread (`src/digline/report/log.py:543`), and the estimate never reads it.
6. **`--run latest` does not step over it.** The newest run is chosen on
   `created_at`, replays included (`src/digline/host/resolve.py:128`). After a
   `rejudge --reviewed`, `compare --run latest` compares a subset of the cases
   with the reference.
7. **A resume is refused when the cases or the samples moved.** The journal's
   header holds `config_hash` and `cases_digest`
   (`src/digline/host/measure.py:186`), so a derived suite resumes only if the
   same derivation reaches `--resume`, and the header does not record one.
8. **ADR 0065 §3 already ruled:** *"No `--exclude` on `run`. The run records
   every case it was asked, and a run that left a case out by choice would be
   a measurement of a suite nobody declared."*

So what the frictions need is a measurement that is not a run of the suite,
and is declared as one: a few cases, a sample count, written down as partial,
readable by every reader of a run, and never taken for the suite by a reader
that takes a run for it.

## Decision

### 1. `digline run --case ID… --samples N`

- **`--case ID`, repeatable.** Each id is a case the suite declares. An id it
  does not declare is refused by name, as a typo would be. A case the suite
  declares suspended is refused: measuring it would measure nothing.
- **`--samples N`** is the number of samples of this measurement. Either
  option alone makes the measurement partial: `--samples` without `--case`
  is every case at N.
- **What N meets in the suite, refused by name and never rescaled:**
  - a `min_agreement` that N samples cannot reach is refused, naming
    `--min-agreement`, which is then mandatory and enters the measurement's
    `config_hash`;
  - an `at_least "k/n"` whose n is not N times the repeats is refused,
    naming the check;
  - a canary, a calibration case or a reviewed answer under N < 2 is refused,
    as at load.
- **Every refusal comes before the first call**, at exit 64.
- **In Python, `Suite.partial(cases=…, samples=…, min_agreement=…) -> Suite`.**
  It derives the suite, keeps the selected cases in their declared order, and
  carries the mark the driver stamps on the run (§2). It is the library
  caller's way in, and the reason a `Case` no longer has to be built by hand.

### 2. The document says so: `partial`

A run made under §1 carries one key, `partial`:

```json
"partial": {
  "cases": ["tc-16"],
  "samples": 10,
  "suite_samples": 3,
  "suite_config_hash": "…"
}
```

- **Absent on a run of the suite**, and that is what absent means on every
  document written before this record. The migration step invents nothing.
- **`config_hash` is the measurement's own**, computed at N, so the run's key
  moves with N.
- **`suite_config_hash` is the suite's as declared at launch.** It ties a
  partial measurement to the state of the suite it was taken from, which is
  what a series of them is keyed by (*Consequences*).
- **`suite_samples`** is there so every reader can say *"10 samples where the
  suite asks 3"* without the suite.
- **Under projection**, the case ids are tokens, as every case id is
  ([ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §4). The numbers and the digest cross as they are. The projection gate
  classifies the key with the change that builds it.
- **No free text.** No reason is written beside it: a person's sentence would
  be payload, and `--meta` already writes one where it is wanted.
- **The word is already taken once, in another object.** A line of the bill
  has `partial`, a boolean that says the line did not count every call
  ([ADR 0025](0025-the-tokens-and-the-bill.md) §3). It is derived and never
  stored (`CallTotals.partial`, `src/digline/core/run.py:1718`), and `--json`
  writes it as `usage.target.partial` and `usage.judge.partial`
  (`src/digline/wire/contract.py:1453`). The two never share an object, and
  every sentence names them apart: a *partial measurement*, a *partial
  bill*. Found while this record was written, after the name was accepted;
  whether the key takes another name is ruled before the schema lot of
  train 26 is cut, and this section is amended where it is.

### 3. What reads it

- **`promote` refuses a partial measurement**, by a refusal of its own, asked
  first: *"run KEY is a partial measurement (1 of 40 cases × 10 samples): a
  reference is a measurement of the suite. Run the suite."* It is the store's
  refusal, as `rejudged_from`'s is, so `digline view --allow-promote` meets
  it too. Condition 13 and the configuration check would refuse it as well,
  later and for a reason that does not name it.
- **`compare` refuses a partial measurement**, at exit 64, naming `diff`.
  `compare` gives a verdict against a reference somebody signed, and a
  partial measurement is not what the reference is a measurement of.
- **`diff` accepts a partial measurement on either side.** It judges nothing
  and exits 0 on a completed report (ADR 0008 §1), and it already refuses two
  runs under two `config_hash` (§3), so two partial measurements are paired
  only at one sample count. Where the two selections differ, the cases both
  hold are paired and the rest are listed. The headline says which side is
  partial, and over how many cases and samples. This is partial against
  partial: the four states of the second friction, read two at a time.
- **`--run latest` steps over a partial measurement, and over a replay.** The
  newest run *of the suite* is the newest that measured the suite. A replay,
  a run that declares `rejudged_from`, is not stepped over today (*Context*,
  point 6); that is a defect, and it is corrected with the code of this
  record, not before. `latest` says what it stepped over: *"a newer partial
  measurement exists: KEY"*, *"a newer re-judge exists: KEY"*. A partial
  measurement or a replay is reached by its key, which `run` and `rejudge`
  print.
- **`where` and the estimate step over a partial measurement**, as each
  already steps over a replay. Without that, every partial measurement would
  put `where` in `cases_changed` and send the person to run the suite again,
  and the next estimate would read the cost of a case mix nobody chose.
- **A series counts a partial measurement** (ADR 0073). Its money was spent.
- **`list`** gives a partial measurement a mark of its own, beside `*` and
  `~`.
- **`log`** counts a partial measurement's sighting of the target and the
  judge, which is the reading a probe on a schedule wants, and leaves it out
  of the spread under an exclusion of its own, `partial`.
- **`report`, `explain` and `digline view`** read a partial measurement
  alone, with no reference, under a first line that says what it is, in every
  locale.
- **The run's own exit code is its own**: 0, 1 or 2 on what it measured.
  `nothing_judged` reads the `Declared` of the selected cases, so a partial
  measurement of a canary alone judged nothing of the system and exits 2.

### 4. `--resume`

The journal's header records `partial`. `--resume` rebuilds the derived suite
from it, so a partial measurement that was killed is finished as the same
partial measurement. `--case` or `--samples` given beside `--resume` is
refused: the header already says which cases and how many samples, and a
second answer would be a second measurement.

### 5. The MCP server

`run` takes `cases` and `samples`, and the count of calls a caller types back
is the partial measurement's. The server has no `promote`
(`packages/digline-mcp/src/digline_mcp/server.py:871`), and none is added.
Its `compare` refuses a partial measurement as the command line does.

### 6. What it does not do

A partial measurement does not promote, is not compared with the reference,
moves no floor, is never added into a document with another measurement, and
decides nothing. Twenty samples of one case say what share of that case's
answers passes, with an interval. That is read beside the noise floor and
never as the floor: the floor is the reference's, at the reference's sample
count (ADR 0006 §5, ADR 0050). It can tell a person that the suite's
`min_agreement` at three samples is tight for that case, and the person
changes the suite.

## Consequences

- **ADR 0065 §3 is amended.** A run that leaves cases out exists, and only
  marked. Every reader that takes a run for a run of the suite refuses it or
  steps over it, by the mark.
- **Two unmarked paths stay possible.** A library caller can still write
  `dataclasses.replace(suite, cases=…)`, and a `suite.py` can still read its
  cases or its samples from the environment, as `docs/api.md` describes. A
  run made either way carries no mark. Read, not measured: where the same
  environment holds at `promote`, the suite in force is the subset, so the
  configuration check and condition 13 agree with the run, and nothing
  refuses it. This record makes the marked path the easy one. It closes
  neither.
- **A probe on a schedule is a series of partial measurements**: one
  selection, one sample count, keyed by `suite_config_hash` and the target's
  identity. A reading that follows them as a series is not built here, and
  the document already holds what it needs.
- **`--run latest` moves for a replay.** After a `rejudge`, `explain --run
  latest` and `compare --run latest` read the newest run that measured, not
  the re-judge. `docs/rejudge.md` starts every re-judge from `--run latest`,
  which then reads a run that measured, as it means to. Every page that reads
  a re-judge through `latest` is read again with the code.

## Alternatives considered

- **A suite derived on the fly, `Suite.subset()`, written under another
  suite's name, with no mark.** Rejected.
  - It is the silent exclusion ADR 0065 §3 refuses: nothing in the document
    says what it left out.
  - `promote` would write a reference under a name nobody declared.
- **A command of its own, `digline probe`, written outside `runs/`.**
  Rejected for now.
  - It amends fixed decision 2, with a new entry in the layout.
  - It doubles every read path, and the journal.
  - It adds a tool to the MCP server.

  What it would hold by construction, this record holds by two refusals, each
  tested with its control.
- **`compare` accepting a partial against a partial.** Rejected. `compare`
  gives a verdict against a signed reference. `diff` is the report without
  one, and it already pairs only two runs measured the same way.
- **`min_agreement` rescaled to N.** Rejected. A floor nobody chose is the
  vacuous green fixed decision 3 forbids.
- **Adding the samples of several measurements into one document.** Rejected.
  Two measurements are two documents, each with its own key and its own
  identity. A reading may put them side by side, and none is decided here.

## Test plan

- `--case`: an id the suite does not declare is refused, naming it; a
  suspended case is refused. Each has a control that runs.
- `--samples`: an unreachable `min_agreement` is refused, naming
  `--min-agreement`, and a reachable one runs; an `at_least` with another n
  is refused, naming the check; N=1 with a canary selected is refused.
- The document carries `partial`, and a run of the suite carries none. It
  round-trips through the store, and through a projection, where the case
  ids are tokens.
- The mixed case first: a partial measurement of one subject case and one
  canary, whose exit code reads the subject case.
- `promote` refuses a partial measurement, before condition 13, naming it.
  The control, a run of the suite, promotes.
- `compare` refuses a partial measurement on either side. `diff` accepts two
  at one sample count and refuses two at different counts.
- `--run latest` steps over a newer partial measurement and a newer replay,
  each said. The control: with neither, `latest` is the newest run.
- `where` and the estimate step over a partial measurement; a series counts
  it.
- `--resume` of a partial measurement rebuilds its selection; `--case` beside
  `--resume` is refused.
- Over MCP, the count of calls is the partial measurement's.
- Every assertion is mutated once and the mutation caught, as
  `CONTRIBUTING.md` says.

## Not decided here

- A reading that follows partial measurements as a series.
- Adding the samples of several partial measurements, in a reading.
- Which train the key rides is decided: schema 26, with 1.7.0. What else
  rides it is the train's list, not this record's.
