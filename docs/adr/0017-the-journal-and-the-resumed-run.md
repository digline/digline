# ADR 0017 — The journal and the resumed run

- Status: accepted — the text first, the implementation written against it, the
  way [ADR 0006](0006-repeated-samples-and-the-noise-floor.md),
  [ADR 0011](0011-the-mcp-server.md), [ADR 0012](0012-the-reading.md),
  [ADR 0013](0013-the-pytest-plugin.md),
  [ADR 0014](0014-what-may-ride-a-schema-bump.md) and
  [ADR 0016](0016-the-canary-case.md) were
- Shipped: 0.11.0
- Date: 2026-09-11
- Amended: 2026-10-06, by
  [ADR 0044](0044-the-run-delete.md) §4, in §5 and §12. `drop_pending` has
  two cases, not one: the journal whose run already exists, and a journal a
  person deleted through `delete_run`. Nothing else removes a journal that
  might still be finished
- Amended: 2026-10-23, with #478 and #523, in §2 and §5. Each leg records
  the process and the host that opened it, and `run` says whether that
  process is running; a `.digline/.gitignore` the user already had is now
  checked with git, not assumed
- Amended: 2026-12-14, by
  [ADR 0087](0087-what-a-program-reading-a-store-may-rely-on.md) §1, in §5.
  A leg's process id and host are read by a public API,
  `digline.host.unfinished_runs`, and stay in the journal for as long as
  `JOURNAL_VERSION` does not move. They are no longer diagnostic only
- Amended: 2026-12-16, by
  [ADR 0088](0088-the-judges-time-and-a-runs-duration.md) §4, in §10, with
  Alessandro Prandini's rulings of that day (P-1921, P-1922). A resumed run
  is byte for byte the uninterrupted one less three named time keys,
  `duration` and `resumed_at` on the run and `judge_time` on each case. Not
  built yet: the keys ride schema train 27
- Amended: 2026-12-31, from
  [#1281](https://github.com/digline/digline/issues/1281), in §4 and §6, with
  Alessandro Prandini's six decisions of that day (§4.1, §6.1). A result handed
  back through `done` needs evidence of the run it was judged in, and
  `cases_digest` stops rounding. The code came after this text, for
  the minor that follows 1.11.0
- Assumes: [ADR 0002](0002-three-worlds-and-where-the-data-lives.md) (the
  perimeter is a directory, and the payload stays where it is born);
  [ADR 0003](0003-artifacts-travel-only-when-the-suite-says-so.md) §3
  (artifacts are recorded by digest and are not part of `config_hash`);
  [ADR 0005](0005-the-configuration-of-the-system-under-test.md) §3 (beside the
  hash and not inside it), §8 (one run measures one system, and the target is
  asked again after the last case), §9 (what the provider *said* answered);
  [ADR 0006](0006-repeated-samples-and-the-noise-floor.md) §8 (the announcement
  before the first call);
  [ADR 0008](0008-the-two-run-report.md) §2 (the exit code is the contract);
  [ADR 0011](0011-the-mcp-server.md) §7 (two front ends over one host, and
  nothing imports the CLI);
  [ADR 0014](0014-what-may-ride-a-schema-bump.md) §1 (the passenger rule), §6
  (what a bump costs downstream);
  [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md) §1 (a
  recorded answer is what the *target* said), §6 (a replay declares itself);
  [ADR 0016](0016-the-canary-case.md) §2 (the announced bill has to match the
  invoice)
- Turns into surface: [`AGENTS.md`](../../AGENTS.md) §7 (say what a hunt will
  cost before starting it) — §11 is what keeps that sentence true of a resumed
  run; and §6 (the exit codes are the contract) — a resume that is refused is a
  usage error and never a verdict about a suite
- Touches: nothing in `CLAUDE.md`'s *fixed* section. Decision 2 is upheld — the
  journal lives in `.digline/<tenant>/`, under the same ignored directory as the
  runs, and nothing of it is written outside the repository. Decision 9 is
  upheld by §2: the journal is not a document, never crosses a boundary, and
  `digline.wire` never learns its name.
- **`SCHEMA_VERSION` does not move.** That is a *condition* of this record and
  not a consequence of it, and §10 is where it is argued rather than assumed.

## Context

A 720-call run — 144 cases at five samples, about four dollars of Sonnet — was
killed part way through by a supervisor outside digline, on system memory
pressure. digline was not the cause: measured over the same suite through the
real SDK, the process is flat at 89–103 MB peak and accumulates roughly 900
bytes per call, all of it the combined verdict and its sample scores. Nothing of
the provider's reply survives the case: the thinking blocks never enter a
`Completion`, the SDK object dies inside `_complete`, and `Response` and
`EvaluatorInputs` die at the end of the case.

What the kill cost was not memory. It was **everything**. `cmd_run` calls
`execute()` and then `write_run()`, so until the last case of the last sample
there is no file anywhere. Seven hundred paid calls and a judged run existed
only as objects in a process, and a signal took them.

There is a second loss in the same shape, one level down. In `_run_case`, a
target that raises at sample 4 of 5 errors the **whole case** — correctly, by
ADR 0006: a partly-sampled case would be a weaker measurement claiming to be the
declared one. But the three answers already bought are dropped with it, and the
case leaves a hole in the run: an errored verdict makes the run unpromotable and
exits 2, so the remedy today is to run the other 143 cases again. A 529 that
outlives the SDK's own retries therefore costs the price of the whole suite.

Both losses come from the same missing thing: **a run has no state between its
first call and its last.** This record gives it one — a journal beside the run
file, written per case as the run goes, and a `--resume` that finishes what a
killed run started. It is deliberately not a retry policy, not concurrency and
not a checkpoint of the provider's answers; §"Not decided here" says which of
those it declines and why.

One sentence sets the frame for everything below, because every hard question
here reduces to it: **a run is a claim, and a resumed run may only be assembled
when every fact the claim asserts is true of both halves.** Half a run under one
prompt and half under another is not a run. §6 is that sentence turned into a
list, and §10 is the same sentence answering the schema question.

## Decision

### 1. Per case, and the granularity is the payload boundary

The journal records one entry per **case**, never per sample.

Per-sample would be the tempting granularity — it caps the loss at one call
instead of `samples - 1` — and it is refused for a reason that is not about
cost. A sample is an *answer*: to resume inside a case, the journal would have
to hold the model's outputs so the remaining samples could be judged beside
them, and it would hold them for **every run**, including the ordinary run that
declares `record_responses=False` precisely so that no answer is written down
(ADR 0015). The cheapest checkpoint would quietly become the product's most
complete store of payload.

Per case, the journal holds a `CaseResult` — which is exactly what the run file
holds, and nothing that the run file would not. A suite that records its answers
journals them because its run file carries them anyway; a suite that does not,
does not. That is the whole rule, and it is worth stating in its own sentence:
**the journal never holds anything the finished run file would not hold.**

The cost of the choice is stated rather than buried: a crash inside a case loses
up to `samples - 1` paid calls. At `samples=5` that is four calls out of 720.

### 2. The journal is a work file, not a document

    .digline/<tenant>/runs/<suite>/.pending/<key>.<leg>.jsonl
    key = <slugged created_at>-<config_hash>      # the run's own key, ADR 0002
    leg = 1, 2, 3 …                               # one file per attempt

Everything that follows from "not a document" is a rule, and each one closes a
question somebody would otherwise have to ask:

- It lives **under `runs/`**, so the generated `.gitignore` already covers it:
  `*/runs/` ignores the directory and everything beneath it. No new ignore rule,
  and no possibility of a journal reaching a commit.
  *Annotated 2026-10-23, with #523:* the generated `.gitignore` is written
  only where none exists, so one the user already had can lack `*/runs/`, and
  then a journal can reach a commit; since #478 it names the host it ran on.
  `digline run`, `digline rejudge`, `pytest --digline-run` and the MCP
  server's `run` now ask `git check-ignore` after each run they write, and say
  so where git would commit the directory. It is said, never refused.
- It is **never migrated**. `run_paths()` globs `*.json` in the suite directory;
  a `.jsonl` inside `.pending/` is neither matched nor wanted. The journal
  carries its own `JOURNAL_VERSION`, independent of `SCHEMA_VERSION`, because it
  is a *format*; it has no migration because it is a *work file*. A journal this
  digline cannot read is a journal this digline does not resume, and it says so.
- It is **never listed, compared, reported, viewed or explained**. `scan_runs`,
  `list_runs` and `run_paths` glob `*.json` in the suite directory and see
  nothing here. The only commands that know the journal exists are `run` and
  `--resume`.
- It is **never redacted**, because redaction is what happens on the way out and
  this never goes out. `redact()` is a function on a `Run`; the journal holds
  no `Run` until the run is written. The wire does not learn its name, which is
  condition 3 of the passenger rule (ADR 0014 §1) answered by the file not being
  a passenger at all. *(Amended 2026-09-15 by [ADR 0021](0021-the-register.md)
  §8, narrowly: the register enters the wire as one named exception; this
  journal stays unknown to it.)*
- It is **deleted when the run file is written**, and §12 says what happens to
  one that outlives its run.

### 3. Three records, one serializer

Each line is a JSON object with a `kind`. The header is line 1 of every leg.

    {"kind": "header", "journal_version": 1, "leg": 1,
     "created_at": …, "started_at": …, "digline_version": …,
     "tenant": …, "environment": …, "suite": …, "config_hash": …,
     "cases_digest": …, "artifacts": {path: sha, …},
     "target_config": {…}, "judge_config": {…},
     "record_responses": false, "git_commit": …}

    {"kind": "observed", "target_config": {…}, "judge_config": {…}}

    {"kind": "case", "cause": "target", "case": {…}}

The `case` payload is produced by **the run file's own case serializer** —
`_case_to_dict` becomes `case_to_dict`/`case_from_dict` in `digline.core.run`
and gains no behaviour. Two serializers for one value is how the journal and the
run file start to disagree about a sampled verdict, and the disagreement would
surface as a resumed run whose reused half is subtly not what it would have
been.

Three properties of the format, each of them load-bearing:

**Append-only, so a retry adds a line rather than editing one.** A `case_id` may
appear more than once — §9 retries errored cases — and the **last** record for a
`case_id` is the one that counts. Nothing rewrites a journal in place.

**A torn last line is discarded on read.** The process was killed while writing
it; it is the one line whose absence is expected. Every earlier line parsed, so
every earlier case survives. A line that fails to parse anywhere *but* at the
end is a corrupt journal, refused by name rather than repaired.

**Flushed and fsynced after every record.** A kill would survive a mere flush,
but the incident that produced this record was memory pressure on a whole
machine, and the syscall costs microseconds against a case that cost a network
call. The one thing this file may not do is be fast and empty.

`cause` is the field the run document has no room for: which layer produced the
error — `"target"`, `"mapper"`, `"assertion"`, or `""` for a case that did not
error. It is here and only here, and §9 is what reads it. This is the shape of
the whole record: **the journal may hold what the document does not, precisely
because it is deleted on success.**

### 4. `execute()` gains two arguments, and still knows nothing about the store

    def execute(suite, target, *, created_at, mapper=default_mapper,
                git_commit=None, run_metadata=None, artifacts=None,
                done: Mapping[str, CaseResult] = {},
                on_case: Callable[[CaseProgress], None] | None = None) -> Run

`done` maps `case_id` to a result already judged. Those cases are **not called**;
their results are placed in the run at the position the *suite* gives them, not
the position the journal does — so a resumed run's `results` sequence is in the
same order as an uninterrupted one's. A `done` entry naming a case the suite does
not declare is refused at the top of `execute()`: it is a pure-driver invariant,
and a library caller who passes one gets told rather than getting a run assembled
out of two suites.

`on_case` is called once per finished case, before the next one starts, with:

    @dataclass(frozen=True, slots=True)
    class CaseProgress:          # digline.core
        result: CaseResult
        observed_target: SystemConfig
        observed_judge: SystemConfig
        cause: Cause = ""        # "" | "target" | "mapper" | "assertion"

`CaseProgress` is defined in **core**, and that is a layering decision rather
than a filing one. The driver produces it and the store consumes it, and the
store may not import `digline.run` — so a value defined beside `execute()` would
either invert the dependency or force the store to accept an untyped object. It
is a pure value made of core types, which is what core is for.

The observed configurations travel with each case rather than being asked for at
the end, because §7 needs them to have been **written down before the crash**.
Asking the target is a property read on an object the driver already holds; it
calls nothing and costs nothing.

**`on_case` is not wrapped in a `try`.** Everything else in `_run_case` is
contained — a target that raises errors its case, a broken assertion errors its
own line — and this one is deliberately not. The failure it would hide is a
journal that stopped recording while the run went on for another six hundred
calls, which is the exact loss this ADR exists to end. A journal that cannot be
written stops the run at the case it failed on, with every earlier case on disk.

#### 4.1 No evidence, no reuse

*Amendment, 2026-12-31, from
[#1281](https://github.com/digline/digline/issues/1281). **Status: accepted**
that day by Alessandro Prandini; its code came after. The text of §4 above is
kept as written.*

**The six decisions:**

1. Evidence is asked for every case, not for fixed answers alone.
2. One digest covers all the cases, not one each.
3. What the target and the judges declare, their models included, is part of
   the evidence, compared without what is learned by answering.
   *Widened the same day, by Alessandro Prandini's ruling (P-2002):* one rule for
   a result that is kept, so the evidence holds every fact the journal compares.
4. Two gaps are declared and not closed: `judged` on an adapter used alone, and
   a scorer that is not a dataclass.
5. The rounding is corrected here, in the cases digest and nowhere else (§6.1).
   A check's own number keeps its rounding, and has no record of its own now.
6. It ships in a minor.

**What is wrong with §4.** It says `done` *"maps `case_id` to a result already
judged"*, and the driver pairs the two by that id and the check's identity.
Neither moves with the case's content or with a threshold. Measured on `main`
at `6a681b01ce5ddf2ed53fead2836f9cc10bfbbd70`, one change at a time, with a fake
judge:

| What changed since the result was judged | A new run | The reused result |
|---|---|---|
| nothing but `vars`, or `expected`, of a case that calls the target | fail | pass |
| nothing but the fixed answer of a reviewed or calibration case | fail | pass |
| nothing but a threshold, 0.7 to 0.9 | fail | pass, under the new `config_hash` |
| nothing but the judge's model | fail | pass, in a run that names the new model |
| nothing but the target's model | fail | pass, in a run that names the new model |
| nothing but `judged` on an adapter inside `Repeated` | pass | error: the check's identity moved |

`--resume` was never exposed to these, because §6 compares the header first.
`execute()` compares nothing, and it was `done`'s caller who had to know.

**The rule.** `execute()` refuses a non-empty `done` that comes without evidence
of the run its results were judged in, and refuses one whose evidence does not
match the suite it is given. For every case: the first row above is a case that
calls the target, so a rule for fixed answers alone would leave it open.

    @dataclass(frozen=True, slots=True)
    class JudgedUnder:            # digline.core
        tenant: str               # whose results these are
        environment: str
        suite: str
        config_hash: str          # the original run's, price included
        cases_digest: str         # Suite.cases_digest(), taken in that run
        artifacts: str            # digest of the files handed to execute()
        pinned: str               # digest of which of them are pinned
        target_config: str        # digest of what the target declared
        judge_config: str         # digest of what the judges declared
        record_responses: bool
        git_commit: str | None    # as handed to execute()
        digline_version: str

    class CaseProgress:           # one field more
        judged_under: JudgedUnder | None = None

    def execute(..., done=None, judged_under: JudgedUnder | None = None, ...)

**Where the caller gets it.** From digline, during the original run.
`execute()` computes the value once, before the first case, and every
`CaseProgress` it hands to `on_case` carries it. The caller keeps it beside the
results and hands it back. It is not to be built from today's suite: a digest
computed from the cases as they are now always matches, and the stale pass is
back. The name says which run it speaks of, and the documentation says this in
these words. digline cannot tell a value it handed out from one a caller built,
because `Suite.cases_digest()` and `config_hash()` are public, and says so.
Each field is a short text or a flag, so a caller that writes its results to disk
writes them beside.

**Where each fact comes from.** As first accepted this evidence held four facts,
and `execute()` kept a result across a changed prompt file that `--resume`
refused. The question put to each of the others was whether `execute()` can know
it, from itself, from the suite or from what it is handed:

| Fact | How `execute()` knows it |
|---|---|
| `artifacts`, `pinned` | handed over as arguments. A suite, or a target, that declares files says so: a `done` that is not empty and no `artifacts` is refused, because the evidence of two runs told nothing would agree. `pinned` has that rule for every run (ADR 0029 §4) |
| `record_responses` | the suite's own |
| `digline_version` | itself. A result judged by another version is not kept, for the journal's reason: the engine that judged is not the one that signs the run |
| `tenant`, `environment`, `suite` | the suite's own. `config_hash` says nothing of whose results they are, so one client's were kept in another's run |
| `git_commit` | handed over, and only by a caller that has it. Handed over in one run and not the other is a difference. **Handed over in neither, it is not noticed**: `execute()` reads no repository, and a rule that asked for one would refuse a program that has none |

The last row is the one limit left, and `docs/api.md` says what the caller has to
do about it.

`measure()` hands down the values of leg 1's header, which `prepare()` has
already compared. It does not take them from the suite.

**One value, and it replaces a keyword that was agreed and never shipped.** In
the discussion of [#1123](https://github.com/digline/digline/pull/1123) an
optional keyword for the original run's `config_hash` was approved on
2026-12-10, and built there as `original_config_hash`. It never reached `main`.
`judged_under` takes its place, and there is no second keyword. The hash alone
does not see a case that changed, nor a model, and a separate argument for each
fact lets a caller pass one and leave another out, or swap two texts of the same
length. A result was judged under all of them at once, so they are one value,
and a fact added later is a field of it and not a new argument.

**What the two configurations hold.** What each declares, digested. Left out is
what is learned by answering, because the same object says more after a run than
before it, and nothing moved: `resolved_model` and `fingerprint`, which the
provider reports, and the whole configuration of a target that reads it from
the application's answers (`LearnsConfig`), where `expect_config` is what holds
it. A model changed behind an alias, or inside such an application, is
therefore not seen before the first call, here or in the journal.

**The refusals.** Both before the first call, both `ValueError`, as the two
that `done` already has. No command of digline's reaches either.

- Without evidence: *"done names 3 case(s) already run and no `judged_under`
  beside them: nothing says which cases and which rules they were judged under,
  and a result kept across a change of either is a verdict nobody measured. Pass
  the `judged_under` that digline handed to `on_case` in the run they come from,
  or leave `done` out and judge them again"*
- With evidence that does not match: *"done names 3 case(s) judged under other
  conditions: cases_digest changed since then. Judge them again, or put back what
  moved"*. It names each field that differs, and prints no digest and nothing of
  a case.
- With files declared and none handed over: *"done names 3 case(s) already run,
  the suite declares files under test, and this launch passed no `artifacts`:
  whether one of them changed since cannot be known. Read them with
  `digline.host.read_artifacts` and pass `artifacts=`, in the run that is kept and
  in this one"*

An empty `done` asks for nothing, as it does of `spent`.

**What comparing `config_hash` covers.** Thresholds, tolerances, the number of
samples, `min_agreement`, the run-level checks, the declared price, and every
declared parameter of a check, a `judged` inside `Repeated` included.

**What it does not cover, declared here and not closed:**

- **`judged` on an adapter used alone.** ADR 0024 §6.4 keeps it out of the
  identity on purpose, so that declaring it unpairs no baseline. On an ordinary
  case it changes no score. On a reviewed answer that names no check it chooses
  which check is asked, and so the verdict: that is
  [#1190](https://github.com/digline/digline/issues/1190).
- **An attribute of a scorer that is not a dataclass.** `canonical` reduces such
  an object to its type's name, for the reason ADR 0001 gives for a judge: its
  `repr` holds a memory address. No digest can see inside it. A scorer written as
  a frozen dataclass is seen.
- **A check's number moved by less than six decimals.** §6.1 below.
- **How each of several judges was set up.** Where judges disagree on a setting,
  or are different models, a run records which graded and not how
  (`judge_config`), so a setting changed in one of them is not seen. A model
  that changed is.

Closing the first two would move the identities of checks that did not change,
and baselines with them. The journal has the same gaps.

**Beside the rules already given.** Three were stated in the discussion of
#1123, on 2026-12-09 and 2026-12-10, and this text is held to them:

- *A resume never gives what a new run would not, and where that cannot be
  guaranteed it refuses before any call.* **Wider than the rule, in the gaps
  above**: the evidence is equal, a new run could differ, and nothing refuses.
  They are declared in `docs/api.md` where scorers are described. One more is of
  this kind: a check's unset tolerance and a declared `0` have one `config_hash`
  (ADR 0080 §2). The refusal agreed there for a wrapper that may forward its
  child's tolerance belongs to #1123's declarations, and is not built here.
- *The journal and `execute(done=...)` answer the same way.* They do, on the same
  facts and on a value no digest can tell apart (§6.1). One is weaker here by
  where `execute()` stands: the commit, above. `partial` is compared by the
  journal alone and needs no field: the cases and the samples it chose are in
  `cases_digest` and `config_hash`, which are taken from the suite cut down to
  them.
- *An error kept from before the judging is reused only if the evidence allows
  it.* **The rule here is stricter**: it was asked only where the saved record
  was ambiguous, and it is now asked of every result, an error or not. With
  matching evidence the error is kept, as `--resume` keeps it when told to; the
  caller that wants it tried again leaves it out of `done`.

**What it settles elsewhere, and what it leaves:**

- **`done` over sampled cases.** A result judged under `min_agreement` 1/2 and
  kept under 2/2 gave a verdict a new run does not. It was put off on
  2026-12-10 to an issue for a later release, and no issue was opened. This
  amendment answers it: `min_agreement` and the number of samples are in
  `config_hash`, and a difference is refused.
- **[#1190](https://github.com/digline/digline/issues/1190)** stays as it is.
  Two bare adapters that swap `judged` keep one `config_hash`, so the evidence
  matches and the result is reused. What it asks is about promotion, and about
  the hash.
- **[#1105](https://github.com/digline/digline/issues/1105)** stays as it is.
  `judged` inside a `Repeated` moves `config_hash` today, and a reuse across it
  is refused here. When that declaration leaves the identity, this refusal goes
  with it, and what the reuse may then keep is for #1105 to say.

**Why the evidence is not in the `Run`.** `cases_digest` in the document would be
a key of the schema, and §6 says it is never written to one: a digest of the
cases lets whoever holds a candidate text confirm it is a case, and a run
travels. `config_hash` is in the `Run`, but a run that was killed left none, and
that is the first use `done` has. So all the facts come from the same place,
at the same time. A caller that kept only the `Run` cannot reuse its results, and is told
to judge again.

**One digest for all the cases, not one per case.** What is lost: adding a case,
moving one, or correcting a word in one gives up the reuse of all the others.
One digest per case would keep it and could name the case that changed. It would
cost the caller a digest to keep beside each result, and the journal a key on
each case's record with a `JOURNAL_VERSION` of its own. The journal has asked
for the whole since 0.11.0, and one rule for both is worth more than the reuse,
until somebody shows a suite that grows between a run and its rescue. A field
can join `JudgedUnder` then without a signature changing.

**What does not enter:**

- a change to `CaseResult` or to the run document. No schema moves;
- judging a kept answer again under a new rule. That is `rejudge`, and the run
  it returns says so.

**For who calls `execute(done=...)` today.** A call that worked is refused until
it passes the evidence, and results kept before the version that ships this have
none: they are judged again once. No name, parameter or default of the signature
is removed or changed, and no plugin passes `done`, so it is a **minor**
(`RELEASING.md`, *Choosing the version*). 1.11.0 is the precedent:
`rejudge` began to refuse a run of another suite unless `from_suite` says so.
Under *Upgrading*:

> **`execute(done=...)` needs `judged_under`.** A program that hands results back
> to `execute()` keeps `CaseProgress.judged_under`, which `on_case` receives, and
> passes it beside `done`, with the same `artifacts` and `git_commit` in both runs.
> `execute()` then keeps a result only where `digline run --resume` would. Results
> kept by an older digline carry no evidence: judge them again. A resume is
> refused where a case holds an object digline cannot write down.

**Tests it owes**, each on the refusal and on no call having been made:

- one for each row of the table above, the last refused by `config_hash`;
- `done` without evidence, for a case that calls the target, a reviewed answer
  and a calibration case;
- evidence that matches keeps the pass and calls nothing, on a suite declared
  again and not only on the same object;
- two cases whose numbers differ past the sixth decimal are refused, through
  `done` and through `--resume`;
- evidence taken before a target and a judge answered matches the evidence of
  the same two after they did;
- `on_case` hands out the values `prepare()` writes in the header, for a suite
  with a declared price and for one without;
- a resumed run is accepted, and the values passed are the header's.

**Alternatives refused.**

- *Evidence for fixed answers alone.* The first and third rows stay open.
- *A warning in place of the refusal.* The run is written and says pass.
- *The caller computes the digest.* It would match every time.
- *The evidence inside each `CaseResult`.* `CaseResult` is what the document
  holds, so it is a schema change for a fact the document does not assert.
- *Drop `done` from `execute()`.* It breaks a public signature, so it waits for a
  major, and `measure()` needs it.

### 5. The store owns the journal, and journaling is its own protocol

    @runtime_checkable
    class SupportsJournal(Protocol):                     # digline.store
        def open_journal(self, header: JournalHeader) -> Journal: ...
        def pending(self, tenant: str, suite: str) -> tuple[Pending, ...]: ...

    class Journal(Protocol):
        key: str
        leg: int
        def append(self, progress: CaseProgress) -> None: ...
        def complete(self) -> None: ...   # the run is written; delete every leg

    @dataclass(frozen=True, slots=True)
    class Pending:
        key: str
        header: JournalHeader | None     # leg 1's: the birth certificate
        refusal: str                     # why it cannot be read, or empty
        legs: int
        done: Mapping[str, CaseResult]   # last record wins
        errored: frozenset[str]
        causes: Mapping[str, Cause]      # for the errored ones, the layer
        observed_target: SystemConfig
        observed_judge: SystemConfig
        finished: bool                   # the run file already exists

`refusal` rather than an exception, because `pending()` is a **survey**: a
journal this digline cannot read still has to be named — it holds paid work, so
it is never deleted on a guess — and naming it is what that field does.
`Listing` answers the same question the same way. The protocol carries one more
method, `drop_pending`, for §12's single case: a journal whose run already
exists.

**A separate protocol, asked for rather than required**, the way `Preflight` and
`HasArtifacts` are asked of a target. `ResultStore` is the persistence contract
for every backend, and the planned production store (Postgres, `src/digline/
production/`) has no business being obliged to implement an append-only JSONL
file in a repository. A store that cannot journal is used exactly as it is used
today, and the front end says so once rather than failing.

`open_journal` creates the leg file with `O_CREAT|O_EXCL`, which is the entire
concurrency story: a second process resuming the same run loses the race and is
refused by name. **No lock file** — a lock is the wrong instrument here, because
the process this ADR exists for is one that was *killed*, and a stale lock left
by a killed process would block the very resume it was meant to protect.

*Annotated 2026-10-23, with #478.* *"A second process resuming the same run
loses the race"* holds for two resumes that pick the same leg number. It does
not hold for a resume of a run whose process is still running: the resume
takes the next leg, and both processes pay for the cases neither has
finished. No lock is added, for the reason above. Each leg's header now
records the process id and the host that opened it, outside the facts
`differences` compares, and a plain `run` says whether the newest leg's
process is still running, has ended, or cannot be told from here. The
invitation to `--resume` stays an invitation.

*Amended 2026-12-14, by [ADR 0087](0087-what-a-program-reading-a-store-may-rely-on.md)
§1, the paragraph above kept as written.* The process id and the host are not
diagnostic only any more: `digline.host.unfinished_runs` reads them, and what
it says of the process, for a program. They stay in the journal for as long as
`JOURNAL_VERSION` does not move. The reading is of the moment and at best, and
its words may grow in a minor. They are still outside the facts `differences`
compares, and still refuse nothing.

### 6. When a resume is refused, and why the list has that shape

A resume is refused unless every one of these matches the header of leg 1:

| field | what a mismatch means |
|---|---|
| `journal_version` | this digline does not know the format; it does not guess |
| `digline_version` | half the verdicts came from another engine, and the document names one |
| `tenant`, `environment`, `suite` | a different run in a different place |
| `config_hash` | the rules changed: thresholds, tolerances, `samples`, `min_agreement`, the aggregates |
| `cases_digest` | the questions changed — the half this ADR's opening sentence is about |
| `artifacts` (path → sha) | the prompt moved, and the prompt is the thing under test |
| `target_config` (declared) | a different model, temperature or endpoint answered the second half |
| `judge_config` (declared) | the scale moved, which is louder than the target moving (ADR 0005 §4) |
| `record_responses` | the document would record answers for half its cases |
| `git_commit` | the code around the suite is not the code that produced the first half |

The list is not a collection of good ideas. It is **exactly the set of facts the
run document asserts**, plus the two that make the journal readable. That is the
rule, and it is what makes §10 possible: a document that asserts nothing untrue
of either half needs no field saying it had two.

Two of the rows deserve their own sentence.

`cases_digest` is a new pure method on `Suite`, beside `config_hash()`, over the
declared cases. It is a **journal** field: it is never written to a run
document, never travels, and above all **never joins `config_hash`** — cases are
deliberately outside the hash (ADR 0014 §1), and a digest that crept into it
would unpromote every baseline the first time somebody fixed a typo in a case.

`git_commit` is the weakest row and says so. A dirty tree yields `<sha>-dirty`,
which is equal to itself however much the tree changed between legs — so for an
uncommitted working tree the real protection is `cases_digest` and the artifact
shas, and a custom assertion edited between legs is not covered by anything. A
run from a dirty tree already declares itself unreproducible; the resume checks
what it can and does not pretend to check more.

Every one of these is checked **before the first call of the new leg**, so a
refused resume costs nothing and the journal is left exactly where it was.

*Amended 2026-12-09 by [ADR 0076](0076-a-partial-measurement.md) §4, the
table and the rule above kept as written.* The header gains one field,
`partial`, with `JOURNAL_VERSION` 4: the cases and the samples of a partial
measurement, absent on a run of the suite. It is a fact the run document
asserts, so it joins the list by the rule above. `--resume` rebuilds the
partial measurement's suite from it, and `config_hash` and `cases_digest` are
then compared against that suite. `--case` or `--samples` given beside
`--resume` is refused.

#### 6.1 `cases_digest` tells two cases apart

*Amendment, 2026-12-31, from
[#1281](https://github.com/digline/digline/issues/1281). **Status: accepted**,
with §4.1, whose fifth decision it is. The table and the text of §6 above are
kept as written.*

**What is wrong.** `cases_digest` is taken over `canonical()`, which was written
to store a document and to name a check, and reduces what it is given: a float
is rounded to six decimals, the precision a baseline is stored at, so that a
diff does not move on the seventeenth digit; a value of a type it does not know
becomes the name of its type. So `0.5000001` and `0.4999999` give one digest,
and so do any two `Decimal`s or any two `date`s. Measured on the same commit with
`digline run --resume`: a run killed after its first case, that case's number
edited between those two values, is resumed and keeps the pass a new run does
not give. It is refused only where the commit changed too: in a repository with
nothing uncommitted when the run started. Outside git, or in a tree that already
had a change, nothing refuses it.

The rounding is right for a score, which is compared at that precision (ADR
0009 §1). A case's number is not: it is handed to the target, and to checks that
compare it as they like.

**The rule.** A digest that says *these are the same cases* gives two cases that
can be graded differently two digests.

- **A number is written as it is**, at every digit it has.
- **What JSON has no word for is written with its type and its exact value**: a
  `date`, a `time`, a `datetime`, a `Decimal`, bytes, a set, a key that is not
  text, `nan` and the infinities, and a dataclass of the suite's own, with its
  fields. *Widened the same day (P-2002)* to every type whose exact value is the
  same text in every process: a path, a `UUID`, a `timedelta`, a `Fraction`, a
  `complex`, the types of `ipaddress`, a compiled regular expression, a time zone
  with a name, and a member of an `Enum`, by its class, its name and its value. A
  path is its text, and what the file holds is not read.
- **Any other type cannot be told apart**, so a case that holds one is not
  reused: `--resume` and `done` refuse, naming the case, where the value is and
  its type, and saying what to put there. What is left is a function, a class, an
  object that is not a dataclass, a time zone with no name of its own, and a
  subclass of one of the types above that is not a dataclass. An ordinary run of
  that suite is unchanged.
- **Written alike, as they were**: a list and a tuple, and a subclass of text or
  of a whole number that is not an `Enum` and its value. JSON has one word for each pair.
- **Written without what sits beside it.** *Declared 2026-12-31 (P-2005), and not
  closed.* An attribute of a dataclass that is not one of its fields, and an
  attribute set on an instance of a subclass of a list, a mapping or another
  container, are not in the digest, so two cases that differ there alone are
  resumed as one. Refusing them was measured and is worse. Such an attribute is
  usually computed from the fields: a pattern compiled in `__post_init__`, a
  total a list keeps of its own items. Those suites resume well today and would
  be refused. A `cached_property` would be refused only after something had read
  it, so the same suite would be resumed or not by the order of its reads. The
  attributes a class computes and the ones a person sets look the same. None of
  the 13 suites under `examples/` holds either. The way out is to make a field
  of what a check reads.

**Only here.** `canonical()` does not move. What passes through it keeps its
bytes: a check's identity and `config_hash`, which are in every run and every
baseline; the id of a captured case, in the cases files people committed; the
digest of a check a person rejected, in a proposal's memo; and the text a
structured answer is stored as.

**What it costs.** No document changes, no schema, no `JOURNAL_VERSION`, no
migration. `cases_digest` is written in the journal's header and nowhere else,
and a journal is never resumed by another digline version, so no journal that
could have been resumed is refused for this. A case whose values are JSON's, with
numbers of six decimals at most, keeps the digest it had: 200000 such numbers,
drawn at random, all kept their bytes. No other program computes this digest. The
Java and Node recorders compute a recording's `setup_digest`, which already
writes a float in full (ADR 0062 §2) and does not pass through `canonical()`.

**What stays, declared: a check's own number.** `config_hash` rounds too, so a
check that asks for more than `0.4999999` and one that asks for more than
`0.5000001` have one identity, and a resume between them was accepted. A
threshold or a tolerance is not affected, because digline compares at six
decimals. Writing these exactly would give a new identity to every check with a
parameter such as 2/3, and its baseline would have to be promoted again. That is
a decision about ADR 0001's identity. It is not taken here and has no record: a
line in `RELEASING.md` keeps it.

**Alternatives refused.**

- *Exact numbers in `canonical()`.* It moves every digest in the list above, and
  brings back the difference between a run and its copy on disk that ADR 0001
  removed.
- *A second digest beside the first, in the header.* It is what a lasting
  document would need, so that old copies stay readable. A journal is not one.
- *Refuse every value that is not JSON's when the suite is declared.* It would
  stop suites that run today, for the sake of a resume they may never ask for.

### 7. The observation survives the crash; the rule does not change

`ObservedIdentity` already refuses to average a system away. When a provider
answers as one model and then as another under the same alias, `see()` raises,
the driver errors that one case, and the run is still written — ADR 0005 §8
implemented as a sentence a reader can act on: *pin the model id instead of the
alias, or evaluate each one as its own run.*

Across a crash the rule does not change. What has to change is that the
observation is held by an object in a process, and the process is gone. So:

1. The journal records the observed configurations as they become known — the
   `observed` record of §3, written whenever the value differs from the last one
   written, which in an uninterrupted run means once.
2. On resume the host **seeds** the target and every judge from that record —
   `ObservedIdentity.resume(...)` — before the first call of the new leg.
3. An alias that rolled between the legs therefore raises on the first call of
   the second leg, exactly as it would have raised on the next call of the first,
   and the outcome is identical: that case errors, the run is written, the run
   exits 2 and cannot be promoted, and the reason names both model ids.

Flagged, not averaged — and flagged by the mechanism that already existed rather
than by a second one built beside it. Seeding reaches every plugin without a
plugin release, because `observed` is an attribute of `ProviderTarget` and
`JudgeBase` and the plugins subclass them (ADR 0004).

The limit, stated: a third-party target that observes an identity of its own
without using `ObservedIdentity` cannot be seeded, and a resumed run records what
its second leg saw. The way in is the protocol — a target that exposes
`observed` gets this for free — and a target that observes nothing (a plain
function, an `HttpTarget`, Bedrock Converse, whose reply carries no model id at
all) has nothing to average and loses nothing.

### 8. A resumed run carries the **original** `created_at`

The header's, always. The resumed leg's own start time is recorded in that leg's
header and dies with the journal.

A run measures a system **as of when it started**, and the journal header is the
birth certificate. Three things follow from taking the original, and all three
are why:

- The run lands at the key it would have had. `key_for` is
  `{slug(created_at)}-{config_hash}`, which is also the journal's name, so a
  resumed run writes the file the killed run was always going to write, and
  resuming twice cannot produce two runs of one measurement.
- Chronology stays honest. `list_runs` is key-ordered and therefore
  `created_at`-ordered; a run stamped at the hour of its rescue would sort after
  work that was done later than the thing it measured.
- `compare` against a baseline reads two runs as two points in time, and the
  point in time of this one is when the suite was launched.

The resume timestamp is the one fact this record gives up to leave the document
alone. It is written in the leg's header while the journal lives, printed on
stderr at the moment it exists, and gone when the run is written. §10 says what
it would take to keep it, and why that is the next bump's question and not this
release's.

### 9. `--resume` retries errored cases by default

A case whose journaled result holds an errored verdict is **called again**,
unless `--keep-errors` says otherwise.

The reason is not that an error is unimportant; it is that an error makes the
run unusable. An errored verdict exits 2 and `promote_baseline` refuses it, so a
resume that faithfully preserved the errors would spend its remaining calls
finishing a run that is dead on arrival — the completed form of the hole the
kill left. And the ordinary cause is the target's weather: a 529 that outlived
the SDK's retries is not a statement about the suite's meaning.

This is also the whole of what this record does about the second loss in
§Context. `_run_case` is **unchanged**: a target that raises still errors its
case, and a partly-sampled case is still not allowed to pass itself off as the
declared measurement. What changes is the remedy. An errored case used to mean
running the other 143 again; now it means `--resume`, which re-pays that case and
nothing else.

The deterministic failures — a mapper that raises, a custom assertion that
raises — will be retried too and will fail again, at the cost of one case. That
is why `cause` is in the journal: the announcement before the second leg names
what is being retried and why, so a user who sees *mapper raised* three resumes
running learns that this one is not the weather. Selecting automatically on
`cause` was considered and refused in §Alternatives: it would make digline decide
which of a user's failures are worth money, from a taxonomy of its own.

### 10. The document does not move, and neither does `SCHEMA_VERSION`

**A resumed run carries no marker, because there is nothing to mark.**

The test is the one ADR 0015 §6 passed and this fails, which is the useful way to
put it. A replay declares itself as `rejudged_from` because it is a **different
kind of measurement**: its answers were not taken from the target, so its
interval is the judge's wobble alone and promoting it would freeze a noise floor
measured without the noise. A resumed run is not a different kind of measurement.
Every call it reports was made against the target, at the declared sampling,
under the configuration named in the document — §6 is precisely the guarantee
that every fact the document asserts is true of both halves, and §7 is what
happens when one stops being true.

What actually differs from an uninterrupted run is the wall-clock spacing between
calls, and the document has never recorded that for any run. There is no per-case
timestamp and no duration; `created_at` is the launch, and §8 keeps it the
launch.

So: no field on `Run`, no key in `run_to_dict`, no migration step, no entry in
`_NON_ADDITIVE`, **`SCHEMA_VERSION` stays at 10**, no baseline is re-promoted,
and 0.11.0 is a minor release that adds a CLI verb and a store area rather than a
schema ritual (ADR 0014 §6). A resumed run is byte-for-byte the run that would
have been written had nothing killed it, which is the strongest form the promise
takes.

`Run.metadata` was the cheap alternative and is refused for the reason ADR 0014
§3 refuses it for `digline_version`: it is payload-governed, so the fact would
vanish at exactly the boundary where it might matter, and it would collide with a
key the user chose.

And the brief for the day somebody wants it anyway, written now so it is not
re-argued from memory: a `resumed_at: tuple[str, ...]` — one entry per leg — is a
**passenger for the next bump**, and it passes all three of ADR 0014 §1's
conditions. It leaves `config_hash` untouched (a fact about the process, not the
suite); it migrates to absent, which is *not recorded* and is honest; and it
travels in clear like `digline_version` and `promoted_at`, being a fact about the
software house's own instrument. It does not ride today because nothing forces
the schema to move today, and ADR 0014's closing rule is that waiting is the
intended behaviour.

*Amended 2026-12-16, by [ADR 0088](0088-the-judges-time-and-a-runs-duration.md)
§4 and Alessandro Prandini's rulings of that day (P-1921, P-1922), the
section above kept as written.* **The promise narrows to byte for byte, less the named time
keys.** A duration differs between two executions of the same run whether or
not one was killed, so no uninterrupted document exists to be equal to in
those keys. The keys, by name:

- `duration`, on the run;
- `judge_time`, on each case;
- `resumed_at`, on the run: the brief above, boarded with schema 11 by
  [ADR 0018](0018-the-recorded-trajectory-and-the-agent-under-test.md) §3
  and written by nothing until train 27, when it records the legs of a
  resumed run, one time of day per leg after the first (ADR 0088, decision
  3, P-1922).

Every other key of a resumed run is still the uninterrupted run's, byte for
byte, and `test_the_resumed_run_is_the_document_the_kill_prevented` removes
these three by name and no others. A key joins this list only by a dated note
here. So *"no marker"*, above, holds no longer: a resumed run is told apart
by `resumed_at`. This note holds once the keys are built, on train 27; until
then the section holds as written, and today's test holds with `resumed_at`
absent, because nothing writes it.

### 11. One composition, two front ends; one new verb, on one of them

The four steps — open the journal, execute with `on_case`, write the run, delete
the journal — become **one function in `digline.host`**:

    prepare(suite, target, *, now, git_commit, artifacts,
            resume: Pending | None = None, retry_errors: bool = True) -> Prepared
    measure(suite, target, *, store, prepared, run_metadata=None,
            artifacts=None, mapper=default_mapper) -> Measured

Two calls and not one, because a front end has to be able to **refuse and
announce before the first call**: `prepare` decides what this launch is — which
`created_at` it carries, which cases it will not call, which errored ones it is
re-paying for — and raises `JournalRefusedError` if the resume would not be one,
at no cost. `measure` then opens the journal, executes, writes the run and
deletes the journal, and returns the stored `RunRef` beside the `Run` and the
`CallPlan`: the journal may only be deleted once the run file exists, so the
write is inside the composition rather than after it.

`cmd_run` and the MCP `run` tool each call `execute()` and `write_run()`
themselves today, which means journaling wired in two places would be journaling
that drifts in one of them. The host is the layer allowed to touch the world and
the layer both front ends already sit on (ADR 0011 §7), so the composition
belongs there and **the MCP tool gets the journal for free**: a killed
MCP-launched run leaves a journal the CLI can finish.

**The wiring ships in each front end's own release.** `digline.cli` moves onto
`measure()` with this one. `digline-mcp` is a workspace package with a floor —
`digline>=…` — and a floor cannot name a release that does not exist yet, so its
call site moves in the `digline-mcp` release that follows this one, with its
floor rising to the digline that carries `measure`. That is the shape ADR 0016
§8 used for `pytest-digline` and it is the same constraint. Until then a
killed MCP-launched run leaves no journal; a killed CLI one does.

The **verb** is CLI-only in this release. `digline run --resume [KEY]` — no key
means the most recent pending journal, and stderr names the others it passed
over, the way `Listing.note()` names what a scan left out. The MCP gains no
resume: its `run` tool is gated by an acknowledged call count (ADR 0011 §2), and
an agent resuming would have to acknowledge a number it cannot obtain without a
probe tool that section exists to refuse. That is a real design question and it
is not this record's.

Four behaviours of the command, each of which is a refusal to cost somebody money
by surprise:

- **`--resume` with no pending journal refuses.** It does not silently start a
  fresh run. Somebody who typed `--resume` believed there was something to
  finish, and starting 720 calls instead is a four-dollar misunderstanding.
- **Plain `run` with a pending journal still runs**, and says on stderr that a
  journal is pending and what would finish it. Silently abandoning paid calls is
  the same surprise pointed the other way.
- **The announcement subtracts what it will not call.** `planned_calls` gains a
  `done` argument and `CallPlan` a `reused` count, so the sentence reads *112 of
  144 cases × 5 samples = 560 calls to the target; 32 case(s) already judged, 3
  retried after an error*. ADR 0016 §2's rule stands: the announced bill has to
  match the invoice, and on a resumed run the old sentence would announce a bill
  that never arrives.
- **A resume with nothing left to call still writes the run.** A process killed
  between the last case and `write_run` is the cheapest possible resume, and it
  costs zero calls.

Refusals are `UsageError` and therefore exit **64**, which is the usage code and
not a verdict: a resume that could not proceed has said nothing about a suite,
and 1 and 2 are reserved for runs that did (ADR 0008 §2). `run --json` gains `resumed` and `reused` keys; `OUTPUT_VERSION` stays
at `1`, added keys being no change to what an existing consumer parses.

### 12. Compatibility, and the journal that outlives its run

Nothing about an ordinary run changes: same document, same key, same bytes, same
schema, same baselines, same plugin floors — `digline.targets` gains
`ObservedIdentity.resume(...)` and the plugins inherit it without a release.

The one case worth a rule is a journal whose run file **already exists** — the
process was killed after `write_run` and before the delete. It is not resumable
and not evidence of anything: the run it belongs to is on disk. `pending()`
reports it as finished, and `run` removes it with one line saying so. A journal
whose `journal_version` is unknown is left alone and named, never deleted: a file
this digline does not understand is not a file it may throw away.

## Consequences

**A long run stops being all-or-nothing.** The worst case goes from *everything
since the first call* to *the case that was in flight*, which at five samples is
four calls out of seven hundred.

**The remedy for an errored case stops being the whole suite.** That is the
second loss closed, and it is closed without touching the rule that produced it.

**There is a new file in the store, and users will find it.** `.pending/` sits
under the ignored `runs/`, so it cannot reach a commit, but a journal that is
never resumed is never deleted either. That is deliberate — it holds paid work —
and it is why `run` names pending journals every time it starts.

**A resumed run is indistinguishable from an uninterrupted one, on purpose.**
The fact that it was resumed lives in the terminal and in a file that is deleted
on success. Somebody will eventually want that fact in the document; §10 leaves
them a passenger and three conditions instead of an argument.

**Two more things now have to stay in step with the run file.** The journal's
case records share the run file's serializer, which is one of them; the header's
refusal list is the other, and it is a list that has to grow the day a field is
added to `Run`. §6's framing is what makes that maintainable — the question is
never *should this be checked* but *does the document assert it*.

**The store protocol grows a sibling.** `SupportsJournal` is optional, so no
future backend is forced to implement a file format, and a store that does not
journal degrades to exactly today's behaviour with one line of warning.

## Alternatives considered

**Write the run file incrementally instead of a journal.** Rejected. A run
document is validated as a whole and read as a whole, `write_run` is atomic
through `os.replace` precisely so that an interruption never leaves half a
document, and the aggregates do not exist until the last case has been judged. A
partially written run file would be a document that lies about being one.

**Journal per sample.** Rejected in §1: it would store the model's answers on
every run, including the runs whose whole configuration says not to.

**Rewrite the journal in place on a retry.** Rejected: append-only with
last-record-wins survives a kill at any instant, and a rewrite is a second window
in which a signal destroys work.

**A lock file for concurrency.** Rejected in §5. The process this feature exists
for is one that was killed, and a lock it could not release would block the
rescue.

**A new `created_at` for the resumed run.** Rejected in §8. It would produce a
second file for one measurement, sort the run after work done later than it, and
date the measurement at the hour of its rescue.

**Refuse to resume anything that errored, or retry it only on an explicit flag.**
Rejected in §9: the default would then be a resume that carefully finishes a run
nobody can promote and that exits 2 regardless.

**Choose what to retry from `cause`.** Rejected in §9. It reads well until
digline is the thing deciding which of a user's failures are worth money, from a
taxonomy of its own making. The cause is reported so the user decides; the
default is the one that makes the run usable.

**Compare the observed `resolved_model` at the end of the resumed leg and refuse
to write the run.** Rejected in §7. It strands both legs' paid calls in a journal
that can never become a run — pinning the model to fix it would then fail the
`target_config` check. Seeding the identity reproduces the in-process rule
exactly: one case errors, everything else is preserved and readable.

**Put the resumed marker in `Run.metadata`.** Rejected in §10, for ADR 0014 §3's
reason: payload-governed, absent at the boundary that matters, and colliding with
the user's own keys.

**Bump the schema and record the resumption properly.** Rejected for this
release, and the refusal is the point of §10 rather than an economy. A bump is a
ritual with a release in the middle of it (ADR 0014 §6) — the nine committed
baselines, the caps, the migration, the regenerated reports — and this feature
needs none of it. Paying that price to record a fact that changes nothing about
how a run is read would be the accretion ADR 0014 was written to prevent.

**`--resume` as a separate command (`digline resume`).** Rejected: it would need
every one of `run`'s arguments — the suite, the target, the root, the tenant, the
metadata — and would be `run` under another name, with two places for the
composition to drift.

## Test plan

Beyond a failing case for every new rule, which the conventions already require:

**A killed run loses one case.** A driver test with a target that raises
`SystemExit` at case 40 of 100 asserts the journal holds 39 cases, the header,
and one observation record; and that resuming calls exactly 61 cases.

**The resumed run is byte-identical.** The same suite against a deterministic
target, run once uninterrupted and once in three legs, produces documents equal
in every byte but the key — which is asserted **equal too**, because §8 says the
key is the original's. This is the test that makes §10 true rather than intended.

**Order comes from the suite.** A resume whose journal holds the cases in a
different order from the suite produces `results` in the suite's order.

**Every row of §6 refuses, one test each**, each asserting that the message names
the field and that **no call was made** — a refused resume that had already paid
for something would be the failure this feature exists to prevent.

**The roll at the seam.** A target whose observed `resolved_model` changes
between legs produces an errored case on the first call of the second leg, a run
that is still written, `exit_code() == 2`, and a `promote_baseline` that refuses.
The message names both ids. The same test for a judge.

**Errors are retried, and `--keep-errors` keeps them.** Both directions, with
the call count asserted in both, and with `cause` asserted for a target failure,
a mapper failure and an assertion failure.

**The torn line.** A journal whose last line is truncated mid-object resumes
with every earlier case; a journal with a corrupt line in the middle is refused
by name. A journal at an unknown `journal_version` is refused and **still on
disk** afterwards.

**The race.** Two `open_journal` calls for the same run: the second is refused,
and the first leg file is untouched.

**Nothing else sees it.** `scan_runs`, `list_runs`, `run_paths` and
`digline migrate` over a suite directory holding a `.pending/` with two legs
report and touch nothing; `git check-ignore` confirms the path is ignored by the
generated rule.

**The announcement matches the invoice.** A resumed plan's `target_calls` equals
the number of calls the target actually receives, asserted by counting them.

**The completed journal.** A journal whose run file exists is reported as
finished and removed, with the line asserted.

**The schema did not move.** `SCHEMA_VERSION == 10` and `run_to_dict` over a
resumed run has exactly the keys it has today — asserted as a set, so a field
added by accident fails here rather than in somebody's baseline.

## Not decided here

**Retrying a failed sample inside a case.** The honest fix for `_run_case`'s
`k - 1` lost samples is a retry policy — backoff, a ceiling, a rate-limit key,
and one layer owning it — which is the same ADR `execute()`'s docstring already
defers concurrency to. This record bounds that loss and leaves it.

**Concurrency.** Untouched, and the journal does not prejudge it: `on_case` is
called once per finished case, which stays true whatever order the cases are
finished in. What a concurrent driver would need in addition is a rule for a leg
that finished cases out of order, which is a paragraph in that ADR and not a
constraint on this one.

**Resume over MCP**, §11: it collides with the acknowledged call count rather
than merely extending it.

**A `digline pending` command.** `run` names what is pending on every launch,
which is where a user is when it matters. A command for it is a convenience, and
it waits for somebody to ask.

**A journal for the online driver.** `src/digline/online/` consumes a stream of
production responses, where "resume" means an offset into somebody else's queue
and not a set of cases left to call. Fixed decision 7 is not disturbed: nothing
here reaches the core, and a single response still runs through the same
assertions with no journal in sight.
