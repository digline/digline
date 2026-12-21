# ADR 0085 — Schema train 27

- Status: accepted 2026-12-11
- Shipped: unreleased
- Date: 2026-12-11
- Opens: `SCHEMA_VERSION` 26 → 27; `JOURNAL_VERSION` 4 → 5; `OUTPUT_VERSION`
  8 → 9. The train leaves with 1.9.0, after 1.8.0, which moves no schema.
  The passengers' records decide *what* each key is, and this record decides
  *how they land together*
- Amended: 2026-12-15, by Alessandro Prandini's ruling (P-1905), the line
  above kept as written. **The train does not leave with 1.9.0**, which
  moves no schema either: `SCHEMA_VERSION` 26, `JOURNAL_VERSION` 4 and
  `OUTPUT_VERSION` 8. The train has no date and is built when it is needed.
  It leaves with the minor that carries it, and that minor has no number
  yet. Wherever this record names 1.9.0 for the train, read that minor:
  §4, §6 (`RELEASED["1.9.0"]`, and the workspace the bump moves to 1.9.0)
  and §7 (*nine for 1.9.0*). No decision moves
- Carries: [ADR 0081](0081-launch-and-a-proposals-numbers-changed-from-the-page.md)
  Part B, `partial.proposal`;
  [ADR 0083](0083-rejudging-another-suites-recorded-answers.md),
  `rejudged_from_suite`; [ADR 0084](0084-not-recorded-and-declared-empty.md)
  §3 and §4, `SystemConfig.reported` and `SystemConfig.reviewed`, the second
  of which is the `unreviewed` field of
  [ADR 0030](0030-the-configuration-an-application-reports.md) §5.1;
  and, *added 2026-12-14 by Alessandro's ruling (P-1890)*, two journal keys
  of its own, the judges' bill on each case record and the series on the
  header (§1, §3, §8; #1208)
- Does not carry: ADR 0084 §1, §2 and the order of `sighting` in §3.2, which
  need no key and leave with 1.8.0; the rest of §9 below
- Noted: 2026-12-16 (P-1913), the line above kept as written. **ADR 0084
  §2 did not leave with 1.8.0**, nor with 1.9.0: ADR 0084's *Shipped* line
  says it is not built, and `judge_totals` (`src/digline/run/driver.py`)
  reads no verdict at `16221256`. This record says it leaves with 1.8.0
  here, in §7 step 0 and in §9. Read in the three places that it has not
  left. It still opens no key, so it stays off the train, as *Alternatives
  considered* rules. ADR 0084 takes the same note
- Noted: 2026-12-16, by Alessandro Prandini's ruling of that day (P-1919),
  the lines above kept as written. **One more passenger**: a field on the run
  that says it is a round of `rejudge --reviewed`, and the refusal it carries
  (§1, noted the same day). It **changes an exit code**, which this record
  says of no other passenger
- Noted: 2026-12-16, by Alessandro Prandini's ruling of that day (P-1921),
  the lines above kept as written. **Two more passengers**:
  [ADR 0088](0088-the-judges-time-and-a-runs-duration.md), a run's duration
  and the judges' time, on the run, the reference and the journal, and
  [ADR 0089](0089-a-target-that-declares-it-replays-captured-answers.md),
  `answers` on the run and the reference, whose pairing by kind **changes an
  exit code** too (§1, §7 and §8, noted the same day). The estimates are
  revised in §7. *Noted again the same day (P-1922):* ADR 0088's decision 3
  is ruled, so the train also begins to write `Run.resumed_at`, a key of
  schema 11 that nothing wrote (§1, §7)
- Amended: 2026-12-18, by Alessandro Prandini's ruling of that day (P-1958),
  the lines above kept as written. **One more passenger**,
  [ADR 0092](0092-not-applicable-a-third-outcome.md), a third outcome, which
  **changes an exit code** too (§1). **`OUTPUT_VERSION` moves in that
  passenger's pull request and not in the bump** (§4, §7). `judge_usage` and
  `series` have a pull request, the durations' (§7). The order of the code is
  §7's, as amended that day. The reviewed round's field has a name and
  `explain` of it a ruling (§1). **1.10.1 is cut before the bump**, as §6 asks
  of the last release that writes 26. ADR 0084 §2 stays off the train
- Assumes: [ADR 0014](0014-what-may-ride-a-schema-bump.md),
  [ADR 0055](0055-a-migration-step-that-renames.md) and
  [ADR 0056](0056-a-migration-step-that-transforms.md), the steps that change
  what is written; [ADR 0080](0080-schema-train-26.md), the train this one
  follows in shape; [ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §4, the projection gate
- Touches, in `CLAUDE.md`'s *fixed* section: nothing beyond what each record
  it carries touches
- Number: 0085. Swept on 2026-12-11 across every ref this clone holds, every
  worktree of this repository and the open pull requests: the highest number
  taken was 0082, and 0083 and 0084 land beside this one
- Owed: the three lines on digline.dev that every new record needs

## Context

Three records ask the run document for keys, and a schema moves once per
release that moves it. Each record names its keys, and none says how they
meet: one migration step, one bump of each version, one set of old readers,
one order of landing. This record says that. It was read at `543222a1`, and
every place cited is in that tree.

## Decision

### 1. The passengers

| Key | Documents | Decided by |
|---|---|---|
| `partial.proposal`: the proposal file's digest and the `params_digest` of each check it measured | run; journal header; never in a reference, since promotion refuses a partial measurement | ADR 0081 §10 |
| `rejudged_from_suite: {suite, verified[]}`, present only beside `rejudged_from` | run; reference never, since promotion refuses a re-judge; `--json` of `compare`, added | ADR 0083 §4, §9 |
| `reported` on a `SystemConfig`: `declared`, `answer`, `nothing`, `no_instrument` | run, both sides; reference; journal header and case records | ADR 0084 §3.1 |
| `reviewed: [key]` on the target's `SystemConfig`, present only beside `reported: "answer"` | run; reference; journal | ADR 0084 §4 |
| `judge_usage` on a journal case record: what that case's judge calls consumed, the bill line `usage` is for the target's | journal only | this record, added 2026-12-14 (§3) |
| `series` on the journal header: the series the run names, absent where it names none | journal only | this record, added 2026-12-14 (§3) |

*Noted 2026-12-16, by Alessandro Prandini's ruling of that day (P-1919), the
table above kept as written.* **A seventh passenger: the field that says a run
is a round on the reviewed answers.** His words: *a round of `rejudge
--reviewed` is not a measurement of the suite: it does not call the target
and carries only the reviewed answers. `compare` refuses to compare it with
the reference, with 64 and a sentence that sends to `explain`, as it refuses
a partial measurement. It is built when the run carries a field that says it
is such a round, not by deduction: the field and the refusal ride the schema
train. Until then `compare` does not change its exit code.*
- **The key.** Its name and shape are decided when it is built. It is
  written by `rejudge --reviewed` and absent on every other run, so absent
  is *not such a round*, as `rejudged_from_suite` is absent on a re-judge of
  the suite's own runs. Promotion already refuses a re-judge (ADR 0015 §7),
  so it never reaches a reference.
- **The exit code moves.** `compare` on such a round exits `2`, or `1` where
  a judge contradicted a person, at the head of this note. With the field it
  exits `64`. This record names no code another passenger changes; whether
  their records do was not read for this note. The release that carries it
  says the code moved.
- **It asks for an amendment to ADR 0067 §1 (d)** when it is built, which
  says *"`compare` is unchanged"*.
- **`explain` of such a round is not ruled here.** The refusal sends to it.
  What it reads the round against, and the code it returns, are owed a
  ruling before the passenger is built.
- **What does not wait for the train.** Of a re-judge beside the reference,
  `compare` and `explain` no longer say that the cases changed, and no
  sentence names `promote` for it. That is text, ruled the same day, and
  ADR 0065 §2 takes the note.

*Noted 2026-12-16, by Alessandro Prandini's ruling of that day (P-1921), the
table and the note above kept as written.* **An eighth and a ninth
passenger**, each decided by its record:

| Key | Documents | Decided by |
|---|---|---|
| `duration: {wall_ms, target_ms, judges_ms, legs_timed, left_out}` on the run, and `resumed_at` written on a resumed run (P-1922), and `judge_time: {samples, median_ms, max_ms}` on each case | run; reference; `--json` of `compare` and `explain`, added | ADR 0088 §2 |
| `target_ms` and `judge_ms` on each journal case record, and `wall_ms` on each leg | journal only | ADR 0088 §2 |
| `answers: "captured"`, present only where the target declared it | run; reference; `--json` of `compare`, `explain` and `run`, added | ADR 0089 §2 |

- **ADR 0088's decision 3 is held**: whether a resumed run records its legs,
  and under which key. `Run.resumed_at`, boarded with schema 11 by ADR 0018
  §3, is one of the ways, and opens no key. Whichever way is ruled boards
  this train if it is ruled before the train's step for ADR 0088.
  *Ruled the same day (P-1922), the item above kept as written:* the way
  (a). The train begins to write `Run.resumed_at`, one time of day per leg
  after the first, and `duration` carries `legs_timed`. No key opens for
  it: `resumed_at` is schema 11's, absent on every document digline has
  written, and the projection gate already classifies it as a time
  (`$.resumed_at[]`, `tests/test_projection_gate.py`). ADR 0018 §3 takes a
  dated note (done, the same day), and `resumed_at` joins ADR 0017 §10's
  named keys.
- **The exit code moves for a second passenger.** With ADR 0089, `compare`
  of a run against a reference of the other kind, the system's answers
  against answers given before the run, exits 64 where it exits on the
  verdicts today. The reviewed round's refusal and this one are read from
  the same function, `measured_the_system` (ADR 0089 §5).
- **Every key here is absent on a schema-26 document**, and absent is *not
  recorded*, or *not declared* for `answers`. So §2 holds of them, and the
  step of §5 still writes nothing.
- **Under projection**: `answers`' value is digline's word, in clear; the
  times are numbers, which the projection gate does not classify (ADR 0034
  §4).
- **The journal**: the two lists and the leg's time are keys of the journal's
  own, like `judge_usage`, and ride the move to 5 that §3 already makes.
- **ADR 0017 §10** takes a dated note for ADR 0088 (done, the same day),
  **ADR 0015 §7** one for ADR 0089 (done), and, each with the change that
  builds it, ADR 0012 §3 for both and ADR 0002 §8, item 4, for ADR 0089.

*Noted 2026-12-18, by Alessandro Prandini's ruling of that day (P-1958), the
tables and the notes above kept as written.* **An eighth passenger, the third
outcome.** Eighth counting by decision, as the ruling does: ADR 0081 Part B,
ADR 0083, ADR 0084, this record's two journal keys, the reviewed round, ADR
0088, ADR 0089, and this one. The notes above number the rows of the tables
instead, and by that count it is the tenth.

| Key | Documents | Decided by |
|---|---|---|
| `not_applicable`, a word of a verdict's `status` | run; reference; journal case records; `--json` of every reading | ADR 0092 §1 |
| `not_applicable_excluded` among an aggregate's counts, and `not_applicable_at` on a score | run; reference; `--json`, added | ADR 0092 §2, §4 |
| `check_type` on an `EachStep` verdict, a word the key did not hold | run; reference | ADR 0092 §9 |

- **It is the one passenger that is not an absent key.** A word in an existing
  key is what a reader of 26 would misread or refuse, which is why it waited
  for the number. §2 holds of a schema-26 document all the same: it holds
  none of the three.
- **The step of §5 still writes nothing.** A pass recorded with
  `steps_checked: 0` is read as not applicable and not rewritten (ADR 0092 §9).
- **The exit code moves.** A pass that becomes not applicable exits `0` as it
  did. What was not applicable and now fails exits `1`, as a pass that fails
  did. A run in which no check applied exits `2`, where its passes exited `0`.
  The release that carries it says so.
- **§8's *a migrated document reads as before* has one exception**, and it is
  this one: a document that holds such a pass reads as not applicable.
- **The reviewed round's field has a name and a form**,
  `rejudged_only: "reviewed"`, and **`explain` of such a round is ruled**: both
  in ADR 0067 §1 (d), as amended the same day. Its passenger owes nothing
  before it is built.

### 2. `SCHEMA_VERSION` 26 → 27

Each key above is one whose absence means *not recorded* on a document
written before it, or *not this case*: a re-judge of the suite's own runs,
a partial measurement of the suite's own checks. Both are true of every
schema-26 document by construction.

### 3. `JOURNAL_VERSION` 4 → 5

Measured at `543222a1`, two passengers reach the journal:

- **`partial.proposal`.** The journal header holds a partial measurement
  (`JournalHeader.partial`, `src/digline/store/protocol.py`), written by
  `partial_to_dict` (`src/digline/store/file_store.py:2032`), the run
  document's own serializer. A key inside `partial` is a key of the header.
  `JournalHeader.differences` compares `partial` on resume, so a measurement
  of a proposal resumed as a measurement of the suite's checks would be a
  second measurement. A reader at 4 that ignored the key would do exactly
  that, which is a misreading and not a miss.
- **`reported` and `reviewed`.** The header writes `target_config` and
  `judge_config` with `config_to_dict` (`file_store.py:2022`), and so does
  each case's observed configuration (`:2180`).

`rejudged_from_suite` does not reach it: `rejudge` writes no journal.

*Added 2026-12-14, by Alessandro's ruling (P-1890).* Two keys of the journal's
own ride the same move, so that a run that did not finish is billed whole and
named by its series (#1208). Each was measured on a journal a real `digline
run` wrote, at `5f9a9588`, with a local target and a priced local judge:

- **`judge_usage` on each case record.** A case record carries `usage`, which
  is the target's calls alone (`CaseProgress.usage`, ADR 0025 §11). The
  judges' share is in no record. A three-case run stopped by `--max-cost`
  after two cases and finished with `--resume` writes a judges' line of 1 call
  and 0.01 USD, where 3 calls and 0.03 USD were made. Since `4424e3e1` that
  line says `every_call_seen: false`, and `digline run` says why. The key
  restates it whole, as `usage` restates the target's. A reader at 4 that
  ignored it would resume and write the short line, which is a misreading:
  the move to 5 is what refuses it by name.
- **`series` on the header.** The journal names no series, so `series_spent`
  can add up finished runs only, and a series' ceiling can be passed by runs
  that did not finish with nothing saying so. With the key, `series_spent`
  adds what each unfinished run of the series spent, the target's and the
  judges', read through `unfinished_runs`, so a run resumed and then written
  is counted once, as a written run. A journal without the key, written
  before it, enters no sum, and the reading says how many such journals there
  are. Alone, this key would not move the journal: digline 1.8.0, run from
  its tag's source, resumed a journal whose header carried `series` and a key
  no digline knows, with exit 0, as it resumed the same journal unmodified.

A journal at version 4 is refused by name by a reader at 5, as every journal
of another version is. A run interrupted under 1.8 is finished by 1.8, or
started again.

### 4. `OUTPUT_VERSION` 8 → 9

By ADR 0083 §9. Where `rejudged_from_suite` is present,
`run_document.rejudged_from` names a run of another suite, and two suites of
one tenant can each hold a run with that key. That is a value whose meaning
changes under the same key and type, the rule of 2026-10-12 as extended on
2026-10-25 (`RELEASING.md`). The keys the passengers add to the contract go
to `_ADDED` and are folded by this bump. Whether ADR 0084's `reported` and
`partial.proposal` cross the wire at all is measured by `contract_diff.py`
in the pull request that writes each.

A bump of `OUTPUT_VERSION` is a minor, so the train leaves with 1.9.0.

*Noted 2026-12-18 (P-1958), the section above kept as written.* **A second
reason, and it is the one that lands first**: what a count of passed checks
holds (ADR 0092 §8). The version moves, and `_ADDED` is folded, in the pull
request of the third outcome. ADR 0083's change of meaning rides the same 9,
because no release has written it by then.

### 5. Migration

- **One step, `_STEPS[26]`, which writes the version and nothing else.**
  No passenger gives it a value to write. Absent is *not recorded*, and
  nothing is invented: no `reported` on a configuration whose source was
  not recorded, no `reviewed`, no `rejudged_from_suite`, no `proposal`, and
  no `promoted_at` (ADR 0084 §5). Its nature is `WritesNothing()`, the one
  the steps from 22 to 24 declare (`src/digline/store/migrate.py`).
- **ADR 0056 holds of it without exception.** The step transforms nothing,
  so the domain of ADR 0056 §1 is empty, ADR 0056 §2 is met by writing no
  default, and §3 by accepting every document.
- **Idempotent.** `digline migrate` on a schema-27 document writes nothing.
- **Old readers.** A schema-27 document and a version-5 journal are refused
  by 1.7.1 and by 1.8.0 **on their version**, never on a key. The job *The
  old readers, built from their tags* holds it.
- **The projection gate** classifies every new string:

  | Key | Under projection |
  |---|---|
  | `partial.proposal`'s digests | digests, in clear (ADR 0081 §10) |
  | `rejudged_from_suite.suite` | in clear, the committing party's own string, as `$.suite` |
  | `rejudged_from_suite.verified[]` | in clear: digline's words |
  | `reported` | in clear: digline's words |
  | `reviewed[]` | as the configuration's keys: in clear where `named` holds them, tokens otherwise (ADR 0034 §17.2) |

### 6. The ritual

**Both halves land with the bump, in the first pull request of the
train**, as with schema 26. The gates refuse a schema that no release row
admits: `tests/test_example_caps.py::test_the_schema_this_workspace_writes_belongs_to_a_release`
goes red the moment `SCHEMA_VERSION` moves while `pyproject.toml` names a
release that wrote 26. So **1.8.0 is tagged before the train's first pull
request lands**. Once the bump moves the workspace to 1.9.0, no release can
be cut at 1.8 from `main`.

- **The schema half.**
  - `_STEPS`.
  - The twelve example references, migrated: one line each, the version.
  - `tests/test_example_caps.py` gains `RELEASED["1.9.0"] = 27`. The
    examples' caps, `<2`, admit a minor and do not move.
  - The tests that assert `SCHEMA_VERSION == 26` and `OUTPUT_VERSION == 8`,
    and the pair `(26, 4)` in `tests/test_schema_train_26.py`, which a
    `tests/test_schema_train_27.py` holds at `(27, 5)`.
- **The version half**, by `RELEASING.md`, *Before the tag: moving the
  number*.
- **The plugins.** The floor does not move. Searched at `543222a1` for
  `rejudged_from`, `.partial`, `target_config`, `judge_config`,
  `config_to_dict`, `SystemConfig(` and `JOURNAL_VERSION` outside their
  tests, `packages/` holds one comment and two token kinds named after
  `target_config`, none of which reads a passenger. `from digline` is found
  in 27 files, as the control. The plugins' tests read `OUTPUT_VERSION` and
  `SCHEMA_VERSION` as names, never as numbers.
- **The site.** The three lines for this record.
- **An open pull request** whose fixtures write schema 26 takes the train by
  merging `main`.

### 7. The order of the code

Four pull requests of code after the records, then the cut. Each commit is
green on its own.

0. **The records.** ADR 0083, 0084 and this one, and their site lines. Then
   **1.8.0** is cut, carrying ADR 0084 §1, §2 and §3.2's order, which open
   no key.
1. **The bump.**
   - The three versions move.
   - `_STEPS[26]` is written.
   - The tests move.
   - The old readers turn around.
   - Both halves of the ritual (§6).
   - No new key is written yet.
2. **ADR 0084 §3 and §4.**
   - `reported` and `reviewed` on `SystemConfig`, the serializer, and the
     journal.
   - The readers: `config_deltas`, `sighting` from the key, `log` and the
     report's review sentence, in `en` and `it`.
   - The projection gate.
3. **ADR 0083.**
   - `--from-suite` and `rejudged_from_suite`.
   - The readers, and the refusal of a rubric comparison across suites.
   - `OUTPUT_VERSION` 9 with `_ADDED` folded, and `contract_diff.py`
     against `543222a1` in the pull request's description.
4. **ADR 0081 Part B.**
   - The page's numbers of a proposal.
   - The measurement beside the suite.
   - `partial.proposal` in the run and in the journal header.
5. **The cut**, by `RELEASING.md`: the `Shipped:` lines, the changelog's
   date, and what follows the tag. The references are migrated again only
   if a passenger after the bump changed what they hold.

2 goes before 3 because 3 reads the configuration that 2 types: the identity
check of ADR 0083 §3 compares a `target_config` that from 27 says who
reported it.

**In sessions**, estimated rather than measured: 1 for the bump, 3 for
ADR 0084's keys, 2 for ADR 0083, 2 for ADR 0081 Part B, and 1 for the
cut. That is nine for 1.9.0. The 2½ that 1.8.0 carries for ADR 0084 are
not counted here.

*Noted 2026-12-16, by Alessandro Prandini's ruling of that day (P-1921), the
order and the estimate above kept as written.* **Two steps more, before the
cut**, which becomes step 7:

5. **The reviewed round's field and ADR 0089.**
   - The field of a round of `rejudge --reviewed`, and its refusal.
   - `answers` on a target and on the run, `replays_captured`, and the
     reference's copy.
   - `measured_the_system` in `digline.core`, with the suite whose cases
     asked no target.
   - The pairing by kind, its 64, and the sentence in `compare`, `explain`,
     the report and `run`.
   - ADR 0002 §8's and ADR 0012 §3's notes.

   One step, because both refusals are read from one function.
6. **ADR 0088.**
   - The driver's timing of each call.
   - `duration` and `judge_time` on the run and the reference.
   - The journal's lists and each leg's time.
   - The resumed run's sums.
   - ADR 0017 §10's test with its two keys.
   - The lines of `compare`, and the section of `explain` and the report.
   - ADR 0012 §3's note.
   - The legs: `resumed_at` written by the host on each leg after the first
     (decision 3, ruled in P-1922), and removed by name in ADR 0017 §10's
     test.

5 goes before 6 because nothing in 6 reads 5, and 5 moves an exit code,
which is the step a release note has to name first.

**The estimate, revised**, still estimated rather than measured:
- the nine above;
- 1 for the reviewed round's field and refusal, which the note of P-1919
  did not count;
- 3 for ADR 0089;
- 3 for ADR 0088, and ½ more for the legs under whichever way decision 3
  rules.

That is sixteen, and sixteen and a half with the legs, for the minor that
carries the train.

*Revised again the same day (P-1922), the estimate above kept as written:*
decision 3 ruled the way (a), so the ½ for the legs is counted. Writing
`resumed_at` opens no key and reuses a time the host already passes in, so
it stays ½. **Sixteen and a half sessions** for the minor that carries the
train, estimated rather than measured.

*Amended 2026-12-18, by Alessandro Prandini's ruling of that day (P-1958), the
orders and the estimates above kept as written.* **The order of the code, in
nine pull requests**, which replaces the two lists above. What each step holds
is as they say, except where this says otherwise.

0. **The records.** ADR 0092, and the notes of this date here and in the
   records it touches. Before the next step, **1.10.1** is tagged (§6).
1. **The bump.** `SCHEMA_VERSION` 27, `JOURNAL_VERSION` 5, `_STEPS[26]`, and
   both halves of the ritual. **`OUTPUT_VERSION` does not move here**: step 1
   of the first list says that the three versions move, and its step 3 that
   `OUTPUT_VERSION` moves there, and both are replaced.
2. **The third outcome** (ADR 0092), with `OUTPUT_VERSION` 9 and `_ADDED`
   folded.
3. **`reported` and `reviewed`** (ADR 0084 §3 and §4).
4. **`rejudged_from_suite`** (ADR 0083).
5. **The reviewed round's field, and `answers`** (ADR 0067 §1 (d), ADR 0089),
   with the two refusals.
6. **The durations** (ADR 0088), `resumed_at`, and **`judge_usage` and
   `series`** (§3), which no step above had. They go together because they are
   the journal's: the same case record and the same header, written and read by
   the same code, and the resumed run whose sums both restate.
7. **`partial.proposal`** and the page (ADR 0081 Part B). *Built 2026-12-20
   (P-1977).*
8. **The cut.**

- **2 goes first after the bump** because every reader the later steps touch
  asks what a verdict's status is, and they are then written against the
  outcomes there will be.
- **3 goes before 4**, for the reason given above, and **5 after 4**, because
  the reviewed round is a narrowing of the re-judge that 4 extends.
- **The estimate above counts neither the third outcome nor the two journal
  keys**, and is not revised here.
- **ADR 0084 §2 is in none of them.** It opens no key and stays off the train.

### 8. The train's test plan

- **Each passenger's own test plan**, in its record.
- **A migrated document reads as before.** A schema-26 document migrated to
  27 gives the same `report`, `explain`, `compare` and `log` output, byte for
  byte. The control: the same document migrated by a step that writes
  `reported: "declared"` changes `log`'s sentence.
- **`migrate` on 27** writes nothing.
- **A suite that uses no new feature** writes a run whose new keys are
  absent, except `reported`, which a run of 27 writes on both sides because
  it records what happened, not a feature asked for. `tests/test_schema_train_27.py`
  holds both halves.
  *Noted 2026-12-16 (P-1921), the item above kept as written:* `duration`
  and each case's `judge_time` are written on every run of 27 too, for the
  same reason as `reported`: they record what happened, not a feature asked
  for. `answers` is absent unless the target declares it.
- **The old readers**, as §5 says.
- **The projection gate** classifies every new string.
- **Under `OUTPUT_VERSION` 9**, `_ADDED` is empty.
- **The journal's two keys** (§3, added 2026-12-14). On stores a real
  `digline run` writes:
  - a run stopped and resumed has the judges' line it would have had in one
    leg, with `every_call_seen` true again;
  - a series stopped at its ceiling counts the spend of its unfinished run;
  - a run resumed and written is counted once;
  - a journal without `series` enters no sum and is said.

  One mutation each.

### 9. What the train does not carry

- ADR 0084 §1, §2 and §3.2's order: in 1.8.0, without a key.
- Replaying a tool's recorded result inside an application: no record yet.
- Two suites run in one execution, and promoting a cross-suite re-judge
  (ADR 0083, *Not decided here*).
- `artifacts: {}` read as *not recorded* (ADR 0084, *Not decided here*).
- ADR 0075's band.
- A store-side read of a reference without its run: a change to the
  `ResultStore` protocol, which opens no key.

## Consequences

- One release moves the schema once, for three records, and the code lands
  in four pull requests whose order this record fixes.
- An old run migrated to 27 reads as it did. A run written at 27 says who
  reported each configuration, whether an application's was reviewed, and
  which suite a re-judge's answers came from.
- A program reading `--json` meets `OUTPUT_VERSION` 9 from the third pull
  request on.
- 1.8.0 is the last release that can resume a journal of version 4.
  *Noted 2026-12-16 (P-1913), the line kept as written:* 1.9.0 can too.
  It moved no version, by the amendment of 2026-12-15, and its
  `JOURNAL_VERSION` is 4, read at the tag `v1.9.0`. The last release that can
  resume a journal of version 4 is the last minor before the train.

## Alternatives considered

- **One schema bump per record.** Rejected: three bumps in one release for
  keys that land within days of each other, three steps and three rounds of
  the ritual.
- **ADR 0084 §1 and §2 on the train.** Rejected: they open no key, and
  holding them for a schema bump would hold corrections a person meets
  today.
- **Keep `OUTPUT_VERSION` 8.** Rejected in ADR 0083 §9.
