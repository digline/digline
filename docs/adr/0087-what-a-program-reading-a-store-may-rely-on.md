# ADR 0087 — What a program reading a store may rely on

- Status: accepted 2026-12-14
- Shipped: 1.9.0
- Date: 2026-12-14
- Amends: [ADR 0017](0017-the-journal-and-the-resumed-run.md) §5, where a
  leg's process id and host are diagnostic only
- Opens: two documents of `digline run --json` that carry no run, the plan of
  `run --check` (§4) and a run that stopped before it was written (§5), each
  a new document under the rule `promote --check --json` was added by, so
  `OUTPUT_VERSION` stays 8. No method of the `ResultStore` protocol, no key of
  the run document or of the journal, no entry in the layout of
  `.digline/<tenant>/`
- Answers: three readings a program that reads a store stopped at, named in
  `docs/api.md` with 1.8.0's successor: `Declared` and `project_declared`,
  `digline.host.diffed`, and `digline.host.unfinished_runs`
- Assumes: fixed decisions 2 and 9; [ADR 0008](0008-the-two-run-report.md) §1,
  a diff has no verdict; [ADR 0011](0011-the-mcp-server.md) §6 and §7, one
  rendering and two front ends; [ADR 0012](0012-the-reading.md) §8, a new
  command's output is not a bump; [ADR 0017](0017-the-journal-and-the-resumed-run.md)
  §5 and §11; [ADR 0043](0043-a-message-digline-did-not-write.md),
  a message digline did not write reaches the person who ran the command;
  [ADR 0049](0049-a-run-that-judged-nothing-does-not-pass.md) §3, the
  declaration; [ADR 0064](0064-a-runs-cost-estimated-before-and-capped-during.md)
  §1 and §2, the estimate and the ceiling; [ADR 0073](0073-the-cost-of-a-series-of-runs.md)
  §3, the series' ceiling
- Touches, in `CLAUDE.md`'s *fixed* section: nothing
- Number: 0087. Swept on 2026-12-14 across every ref this clone holds, every
  worktree of this repository, the open pull requests and `private/`: the
  highest number taken was 0086
- Owed: the three lines on digline.dev that every new record needs

**How to read the clauses.** *Ruled* is a direction Alessandro gave before
this record and is transcribed. *Derived* follows the code or a record it names
and is checked against it. *New* is decided here. Every place cited was read on
`main` at `edf578ce`.

## Context

A program that reads a store, using only what `docs/api.md` documents, stopped
at three places. `edf578ce` (#1205) named a reading for each:

- **`unfinished_runs(store, tenant, suite)`** returns, for each run started and
  never written, the process id and host its newest leg's journal header
  recorded, and `process`, what this process can tell of that one:
  `running`, `ended`, `elsewhere` or `unknown`. ADR 0017 §5, as annotated on
  2026-10-23 with #478, records those two fields *outside the facts
  `differences` compares*, and `protocol.py` calls them *diagnostic only*.
  A reading in `docs/api.md` makes them something a program depends on.
- **`diffed(left, right, *, keys, locale)`** returns a `Diffed`: the
  `Difference`, the two labels, and the lines `digline diff` prints, which
  that command now prints and nothing else. Its terminal text became a
  Python value.
- **`Declared`** is two sets of case ids, `subject` and `watching`. ADR 0059
  §1 put the reviewed answers in `watching` beside the canaries and the
  calibration cases, which was internal then and would be a change of a
  public shape now.

Each of the three is a promise somebody will read into the page unless the
page says what it is. And two documents a program asked for did not exist:
`run --check --json` was refused (#1174), and a run that stopped without being
written exited with stdout empty under `--json`, its cause a sentence on
stderr.

## Decision

### 1. A journal's process id and host are read by a public API

*Ruled.* `pid` and `host` in a journal leg's header are read by
`digline.host.unfinished_runs`, which is public. **They stay in the journal for
as long as `JOURNAL_VERSION` does not move.** A journal from a digline that did
not record them is still read, as it was under #478, and its row says
`unknown`.

*Ruled.* **The reading is of the moment, and at best.** `process` is what this
process can tell, when the row is built, of the process the newest leg
recorded. The page says where it is wrong without knowing it:

- `running` means a process with that id exists on a host of that name. A pid
  the system gave to another process since reads `running` too;
- two machines or two containers that report one host name and share the
  store are one host here, so `running` and `ended` can both be wrong;
- the process can end, or its pid be reused, right after the row is built.

*Ruled.* **The values of `process` may grow in a minor.** A reader treats a
value it does not know as `unknown`. `ProcessState` is a `Literal`, and a
word added to it is not a removal or a rename under RELEASING's *Choosing the
version*.

*Derived.* This amends ADR 0017 §5 where it reads the two fields as diagnostic
only. What stays of §5 is unchanged: they are outside the facts `differences`
compares, no resume is refused over them, and a running process is not a
refusal. `JOURNAL_VERSION` does not move for this record.

### 2. `Diffed`: the fields are the promise, the words are not

*Ruled.* The stability promise is on `Diffed`'s **structured fields**:
`difference`, `labels`, and the presence and types of `sides`, `header`,
`sentence`, `summary`, `per_sample` and `timing`. **The text of `lines()`,
`header`, `sentence` and `summary` may change in a minor.** A program that
needs a number or a check reads `difference`, never a sentence.

*Derived.* RELEASING's rule for a line the README quotes is about a page that
quotes digline's output. It does not make that output a contract, and this
section says the same of `Diffed`'s text. RELEASING says so beside that rule.

### 3. `Declared` may gain sets in a minor

*Ruled.* A `Declared` may gain a set beside `subject` and `watching` in a
minor, as `watching` gained the reviewed answers through ADR 0059 §1. **A
reader does not assume there are two.** `every` stays every declared case, of
whatever kind, and `of(run)` and `project_declared` keep applying to every set
the value has.

### 4. `run --check --json`: the plan, as a document of its own

*Derived*, from the precedent of 2026-12-01. `promote --check --json` was
added as a document of its own on a mode of an existing command whose
`--json` had been refused, and `OUTPUT_VERSION` stayed 6: nothing that parsed
a document before saw a byte change, because there was no document. `run
--check --json` is the same case, refused until now by #1174 with 64. It
prints the plan: `tenant`, `suite`, `cases`, `samples`, `target_calls`,
`reused`, `calibration_calls`, `reviewed_calls`, `judge_calls_at_least`, the
`sentence`, `partial`, the `max_cost` the run would be given, and `estimate`
with `from_run`, `usd`, `every_cost_known` and `same_config`, or `null` and
`no_estimate` saying why.

*New.* **`every_cost_known` is the estimated-from run's**, the only priced
calls there are before a run. It says nothing of the run about to be made: no
call of it has been priced, and none can be before it is made (ADR 0064 §1).

ADR 0012 §8 chose the words *a new command* over *additive* so that shapes
would not be added to `compare --json` under a word that was not about them.
This section does not widen that. Neither document here is added to another;
each is printed where nothing was.

### 5. A run that stopped before it was written says why under `--json`

*Derived*, by §4's rule: under `--json` a run that stops without being written
prints a document of its own where stdout was empty. **The exit code is the
one the command already gave**: 2 for a ceiling during the run, 64 for a
refusal, and what an interruption gave. The sentence on stderr is unchanged.

*New.* The document carries `tenant`, `suite`, `run`, the key the run would
have been written under, and:

- `reason`, one of `max_cost`, `series_ceiling`, `interrupted` and
  `refused`. The words may grow in a minor, as §1's do, and a reader treats
  one it does not know as a stop it cannot name;
- `journal`, the key of the journal the stop left, read through
  `unfinished_runs` after the stop, or `null` where none was left, and
  `cases_journalled` beside it;
- `spent_usd` and `ceiling_usd` for a ceiling, `series` for a series' one,
  and `refusal`, the refusal's type, for `refused`.

**The refusal's sentence is not in it.** It can quote what the suite's own
code raised, and ADR 0043 keeps such a message for the person who ran the
command, on stderr, where it already is.

**What is a stop, and what is not.** A ceiling reached during the run, and a
series already spent before its first call (`series_ceiling`, `journal`
`null`). A refusal raised inside the run once its plan was announced. Ctrl-C,
and code the suite reached that asked the process to end. Not a stop: a
request refused before the plan, as an unknown case or a refused resume is,
which still prints nothing; a failure nobody anticipated, which exits 70;
and a signal the process does not catch, after which nothing can print.

## Consequences

- `docs/api.md` says each of §1 to §3 where the reading is described, and
  documents §4 and §5 where `run --json` is.
- RELEASING says §2 beside the rule on a line the README quotes.
- `test_wire_keys.py` holds both documents to the contract, in `_ADDED` under
  `OUTPUT_VERSION` 8.
- A program reading a store now has three readings whose limits are written,
  and two documents where it had a sentence on stderr or nothing.

## Not decided here

- **What an unfinished run spent, in a series' sum.** *Built 2026-12-20, on
  schema train 27 (ADR 0085 §3): `Unfinished` gains `series` and `usage`, and
  `series_spent` adds them up. What follows is kept as written.* `series_spent`
  adds up
  finished runs only. A run stopped by `--max-cost` stops after the case that
  crossed it, so a series' ceiling can be passed with nothing saying so. The
  journal records the target's bill of each case, and not the judges': *corrected
  2026-12-14, measured on a journal `digline run` wrote with a priced judge.*
  It said *"each case's bill"*, which was never true of a judge's share.
  Whether a series' sum reads it, and what the journal would need to name its
  series and carry a judge's bill, is for a record of its own.
- ~~**`Series.unfinished` beside `unfinished_runs`.**~~ *Ruled 2026-12-14, by
  Alessandro (P-1887): a run that was written is not unfinished.*
  `Series.unfinished` is now the number of rows `unfinished_runs` returns,
  read through it. That is what `docs/api.md` and ADR 0073 had said the count
  was, so the meaning of `unfinished_runs` on `where --json` and `explain
  --json` did not move, and `OUTPUT_VERSION` stays 8: the code was brought to
  it. What this entry said, kept: *"The first counts every journal `pending`
  returns, a journal whose run file is already written included; the second
  leaves that one out. Which count is the series', and whether moving it is a
  change of meaning on `where --json` and `explain --json`, is not ruled."*
