# ADR 0088 — The judges' time and a run's duration

- Status: accepted 2026-12-16, by Alessandro Prandini, with the decisions
  listed below (P-1921). Decision 3, the legs of a resumed run, was held
  that day, because it was ruled on a claim of this record's draft that was
  false and an accepted record it did not name already holds a field for the
  same fact (§4); it was ruled the same day, the way (a): `Run.resumed_at`
  is written (P-1922). Proposed the same day by the session that wrote it,
  at his request (P-1920), and accepted before any of it is built. No code
  follows it in the prompts that accepted it
- Shipped: unreleased
- Date: 2026-12-16
- Opens: keys on the run, the reference and the journal (§2), so
  `SCHEMA_VERSION`, `JOURNAL_VERSION` and added keys of `OUTPUT_VERSION`.
  They ride schema train 27 ([ADR 0085](0085-schema-train-27.md), noted
  2026-12-16 for this record)
- Amends: [ADR 0017](0017-the-journal-and-the-resumed-run.md) §10, by a
  dated note beside it, with the list of the keys (§4);
  [ADR 0018](0018-the-recorded-trajectory-and-the-agent-under-test.md) §3,
  by a dated note saying when `resumed_at` begins to be written. When it is
  built,
  [ADR 0012](0012-the-reading.md) §3, whose fact list is closed: the
  section `explain` gains (§7) takes a dated note there, as ADR 0085 asks of
  ADR 0067 §1 (d)
- Assumes: [ADR 0014](0014-what-may-ride-a-schema-bump.md) §1 and §2, what
  may ride a bump and absent as *not recorded*;
  [ADR 0017](0017-the-journal-and-the-resumed-run.md) §3, §9 and §10;
  [ADR 0018](0018-the-recorded-trajectory-and-the-agent-under-test.md) §3,
  `Run.resumed_at`, boarded with schema 11 (§4);
  [ADR 0025](0025-the-tokens-and-the-bill.md) §11, the bill on the journal,
  and its *Context*, on fixed decision 4: a recorded total with no threshold
  is a fact on the document, not an assertion;
  [ADR 0077](0077-named-timings-inside-a-sample.md) §3, §5 and §7, timings by
  name, kept by the reference and summed across legs, *"not the judge's
  time"*; [ADR 0084](0084-not-recorded-and-declared-empty.md) §2, *declared
  zero* and *not recorded* are two states;
  [ADR 0085](0085-schema-train-27.md) §3, `judge_usage` on a journal case
  record
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. Decision 4 is a budget,
  and this record declares none (§6)
- Number: 0088. Swept on 2026-12-16 across `origin/main` (`dcf6167e`), every
  branch on the remote, every worktree of this repository, the open pull
  requests (#1123 and #1204, neither of which adds a record) and `private/`:
  the highest number taken was 0087
- Owed: the three lines on digline.dev that every new record needs

**Ruled by Alessandro (P-1921), one line each:**

1. A run records its total duration, the target's time, the judges' time,
   and the judges' time on each case, with the names in §2.
2. The reference keeps them.
3. A run records the legs of a resumed run by writing `Run.resumed_at`,
   the field ADR 0018 §3 boarded with schema 11: one time of day per leg.
   No field `legs`. *Held in P-1921*, because the draft said `resumed_at`
   was only foreseen, and *ruled in P-1922*: the way (a) of §4.
4. ADR 0017 §10's promise narrows to *byte for byte, less the named time
   keys*, by a dated note on ADR 0017 with the list of the keys, and
   `resumed_at` joins that list (P-1922).
5. The keys ride the schema train: 27 (ADR 0085).

**How to read the clauses.** *Measured* names the tree it was read on.
*Derived* follows a record it names. *Ruled* is Alessandro's, in P-1921,
or in P-1922 for decision 3. Every place cited was read on `main` at
`dcf6167e` for the proposal, and at `1762a66e` for what P-1921 and P-1922
added.

## Context

*Measured.* A run says how long its target took and never how long its judges
took, or how long the run took.

- The target's time is read from the answers: `case_latency`
  (`src/digline/core/run.py`) is the median and the worst of the `latency_ms`
  each recorded answer carries. Its docstring: *"The judge's time is not in
  it: no answer records it."* It exists only under `record_responses`, in a
  complete run.
- The judges are timed already. `JudgeBase._answered_reply`
  (`src/digline/targets/judge.py`) wraps each call in `perf_counter` and adds
  the time to the judge's `latency_ms`. Nothing writes that sum: no key of the
  run, the reference or the journal holds it.
- No duration of the run is recorded. ADR 0017 §10: *"There is no per-case
  timestamp and no duration; `created_at` is the launch."*
- ADR 0077 §7 left the judge out on purpose: *"no cost per named part, and not
  the judge's time"*.

So a suite that got slower cannot say whether the system or the judge got
slower, and a run stopped by its ceiling cannot say how long it ran.

## Decision

### 1. Durations, never times of day

*Derived.* The `host` layer alone reads the clock, and a duration is not a
clock (`CLAUDE.md`, *Structure*): `perf_counter` is allowed in a target and in
a judge, and is what fills `latency_ms`. Every value here is a duration in
milliseconds from `perf_counter`. `created_at` stays the launch, passed in,
as ADR 0017 §8 keeps it. The one time of day this record has written is
not new: `resumed_at`, ADR 0018 §3's field, one entry per leg after the
first, read by the host as `created_at` is and passed in (decision 3, §4).

### 2. What is recorded, where, under which names

*Ruled*, decisions 1 and 2.

- **On each case of the run, `judge_time: {samples, median_ms, max_ms}`**:
  the judges' calls for that case, in the shape of ADR 0077's summary. Not
  payload: numbers, recorded whatever the suite records, so present without
  `record_responses`, which `case_latency` is not.
  - **A case that made no judge call** carries `judge_time: {samples: 0}`:
    a zero declared, complete. Absent is *not recorded*, never *no call*.
    They are two states, as ADR 0084 §2 rules for a judge's counters.
- **On the run, `duration`**:

  ```json
  "duration": {
    "wall_ms": 81234.0,
    "target_ms": 60010.0,
    "judges_ms": 19020.0,
    "legs_timed": 2,
    "left_out": 0
  }
  ```

  - `wall_ms`: from the start of measuring to the document written, summed
    over the legs that recorded one.
  - `target_ms`: the target's calls, each timed by the driver around the call.
    It is not the sum of `Response.latency_ms`, which the target reports and
    may leave out.
  - `judges_ms`: the judges' calls, the sum `JudgeBase` already keeps.
  - `left_out`: §3.
  - `legs_timed`: how many legs recorded their wall time. How many legs
    there were is `resumed_at`'s length plus one (decision 3, §4), so no
    field `legs`.
  - **No third phase.** The rest is not derived as `wall_ms − target_ms −
    judges_ms`. The driver calls in sequence today, so that difference would
    hold, but it would stop holding the day calls overlap. And it would hide
    the time of a call whose case was retried (§5).
- **On the reference**, `duration` and each case's `judge_time`, kept by
  `promote` as the bill and ADR 0077's `timings` are.
- **In the journal**, on each case record: `target_ms: [ms, …]` and
  `judge_ms: [ms, …]`, one entry per call, whatever the suite records, as
  ADR 0077 §3 puts a case's timings there and ADR 0085 §3 puts
  `judge_usage`. On each leg, its `wall_ms`, written when the leg ends.
- **A document written before the keys** has them absent, which is *not
  recorded* (ADR 0014 §2). Every reader says *"not recorded"*, never `0`.
  Migration invents nothing.

### 3. A time that is not a time

*Derived* from `case_latency`, whose rule is applied as it stands.

- A value that is not a finite, non-negative number is left out: a clock can
  step back, and a division can give NaN.
- It is counted: `samples` counts the times read, and the run's `left_out`
  counts what was left out. A summary whose every time was left out is
  absent, which is *not recorded*.
- It is never an error, because the run it is read from may have been paid
  for, and never a zero.

### 4. ADR 0017 §10: what of the promise stands, and what falls

ADR 0017 §10 says *"A resumed run is byte-for-byte the run that would have
been written had nothing killed it"*, and that a resumed run carries no marker
because *"the wall-clock spacing between calls … the document has never
recorded … for any run"*. `tests/test_journal.py`,
`test_the_resumed_run_is_the_document_the_kill_prevented`, asserts it byte
for byte.

- **What stands.** Every fact of the measurement is the uninterrupted run's:
  the answers, the verdicts, the configuration, the cases and their order,
  `created_at`, the bill. §6's guarantee, that every fact the document asserts
  is true of both halves, is untouched.
- **What falls**, *ruled* (decision 4). The equality is no longer byte for
  byte. A duration differs between two executions of the same run whether or
  not one was killed, so no uninterrupted document exists to be equal to. The
  promise becomes *byte for byte, less the named time keys*: **`duration` on
  the run, `judge_time` on each case, and `resumed_at` on the run** (the
  third by decision 3, P-1922). The test compares the two documents with
  those keys removed by name, so any other key is still compared byte for
  byte. ADR 0017 §10 carries the note, dated, with the list.
- **What is lost.** The strongest form of the promise, that the document says
  nothing about the run's history. And a test that needed no list of
  exceptions now needs one, which a later key could be added to wrongly.
  That list is the price.

**The legs: decision 3, held in P-1921 and ruled in P-1922.**

*Corrected 2026-12-16 (P-1921), the draft's sentence was never true:* it
said *"ADR 0017 §10's brief foresaw `resumed_at` as a passenger for a later
bump. `legs` is the count without the times of day."* ADR 0017 §11's brief was
taken: ADR 0018 §3 boarded `Run.resumed_at: tuple[str, ...]`, one entry per
leg, with schema 11, checked against ADR 0014 §1's three conditions.
*Measured* at `1762a66e`: the field is on `Run` (`src/digline/core/run.py`),
`run_to_dict` writes it where it is not empty and `_run_from_mapping` reads
it back, and **nothing writes it**. The only assignments are the redaction's copy
and the reader. So ADR 0017 §10's byte-for-byte test holds today because the
field is always empty, and a run records no legs although a field for them
exists.

A count `legs` beside it, as the draft proposed, would be a second place for
one fact. The ruling on decision 3 was given on the draft's sentence, so it
was held in P-1921, with these ways:

- **(a) Write `resumed_at`, as ADR 0018 §3 boarded it.** One time of day per
  leg after the first, read by the host as `created_at` is and passed in.
  No new key, and the leg count is its length plus one. ADR 0017 §11 and ADR
  0018 §3 already judged that it travels in clear. The cost: a time of day in
  the document, which §1 adds for nothing else, and the key joins ADR 0017
  §10's list. `duration` then needs only `legs_timed`, for §5's *at least*.
- **(b) `legs` and `legs_timed` in `duration`, as drafted, and `resumed_at`
  left unwritten.** No time of day. The cost: two fields of `Run` for one
  fact, one of them never filled, which a reader of the type cannot tell
  from a run nobody resumed.
- **(c) `legs` and `legs_timed` in `duration`, and `resumed_at` retired** by
  a note on ADR 0018 §3. No time of day and one field. The cost: a field a
  release shipped is removed. No document digline wrote holds it, because
  nothing writes it, but a reader of `Run` loses an attribute.

*Recommended:* (a), because the fact then has the one place two accepted
records gave it, and the time of day it costs was already judged to travel.

*Ruled 2026-12-16, by Alessandro Prandini (P-1922), the ways above kept as
written:* **(a).** The legs of a resumed run are recorded by writing
`Run.resumed_at`, one time of day per leg after the first. No field `legs`.
`resumed_at` joins ADR 0017 §10's list of named keys. It begins to be
written by the change that builds this record on schema train 27, and ADR
0018 §3 carries a dated note that says so. `duration` carries `legs_timed`
for §5's *at least*.

### 5. A resumed run's sums

*Ruled* with decisions 1 and 3.

- `target_ms` and `judges_ms` are the sums of every case record of every leg,
  as the bill is (ADR 0025 §11), so they are whole for the cases measured.
- `wall_ms` is the sum of the legs that recorded one. A leg killed before it
  ended wrote none. Then `legs_timed` is less than the legs, which are
  `resumed_at`'s length plus one, and every reading says *"at least 81234.0
  ms; 1 of 3 legs did not record its time"*, never a total read as whole.
- A case retried on resume (ADR 0017 §9) has its errored record replaced, and
  the calls of the replaced record are in no phase sum. They are in the wall
  time of the leg that made them, if that leg recorded one. This is why no
  third phase is derived (§2).
- A journal written before the keys has none. A run resumed from it records
  no `duration`, which is *not recorded*, rather than a duration of the last
  leg presented as the run's.

### 6. What this does not do

- **No budget on the judges' time while the external pull request #1123 is
  open.** It touches `src/digline/core/assertions.py` and
  `src/digline/core/sampling.py`, where a budget would go, as
  `LatencyBudget` does. A budget is also decision 4 of `CLAUDE.md`'s fixed
  section, so it would need a record of its own.
- No time moves an exit code. A recorded time with no threshold is a fact on
  the document, as ADR 0025 reads fixed decision 4, not a metric gated on.
- No percentile beyond the median and the worst, as in ADR 0077 §7.
- No time of day beyond `resumed_at`, which ADR 0018 §3 already boarded.

### 7. What is printed

*Ruled* with decision 1, in the shape of ADR 0077 §5.

- `compare`: one line for the judges and one for the run, with both sides,
  never an exit code. For example *"judges: median 410.0 ms → 980.0 ms, worst
  1200.0 → 3100.0 ms (60 and 60 calls)"*. Against a reference that records
  none, the line says *"the reference records no judges' time"*.
- `explain` and `report`: a section with the run's duration by phase, and
  the legs, each with its time of day. It is a new fact in `explain`'s closed
  list, so ADR 0012 §3 takes a dated note when it is built. It passes that
  section's test: the report states it, and a reading that left it out would
  give a slower suite no way to say which part slowed.
- `--json` of `compare` and `explain`: `duration` and `judge_time`, added
  keys.

### 8. As built

*Added 2026-12-20, with the code, on schema train 27.*

- **`wall_ms` ends when the run is ready to be written**, not when it is: a
  document cannot hold the time its own writing took. The leg's time in the
  journal is written where a leg ends and leaves the run unwritten: a ceiling,
  an interruption, a refusal. The last leg's is in the document, and its journal
  is gone.
- **`compare`'s judges' line is not a median over the calls.** A document holds
  each case's median and no call, so the line §7 gives as an example cannot be
  computed from two documents. It says *the median case*, the median of the
  cases' medians, the worst call and how many calls: *"judges: the median case
  410.0 ms → 980.0 ms, worst call 1200.0 → 3100.0 ms (calls: 60 and 60)"*.
- **`judges_ms` is absent where a judge kept no time**, and so is that case's
  `judge_time`: a judge written as a function, or one that keeps no `call_ms`.
  A sum of the others would read as whole. `JudgeBase` gains `call_ms`, each
  answered call's time, of which `latency_ms` is the sum. A call that raised is
  not in it, as it is not in `latency_ms`.
- **§5's sentence contradicts itself on a retried case**, and the code follows
  the third point: *"the sums of every case record of every leg"* and *"the
  calls of the replaced record are in no phase sum"* cannot both hold. The
  phases are summed over the record kept of each case. The bill counts every
  record.
- **The times are out of a run's equality**, as a Python value: two runs that
  answered and judged alike are equal. They are in the document, and a
  comparison of two documents byte for byte leaves them out by name, as §4 says.
- **A program that resumes through `execute()`** passes `earlier`, from the
  journal, beside `done` and `spent`. Without it the run records no `duration`.
- **`explain --json` carries `resumed_at`** beside the two keys of §7, because
  the legs are in the section `explain` prints.
- **A document of 26** carries neither key, and the migration writes none. A
  journal of 1.10 is refused by name, so no run resumed here lacks its earlier
  legs' times for that reason.

## Consequences

- *"The system got slower"* and *"the judge got slower"* become two lines.
- A run stopped by its ceiling says how long it ran.
- ADR 0017 §10 takes a note, and its test a list of three keys.
- A resumed run is told apart from an uninterrupted one, by `resumed_at`,
  which a run of 27 is the first to write. ADR 0018 §3 takes a note.
- The journal's case record grows by two lists of numbers per case.

## Alternatives considered

- **`Run.metadata`.** Refused for the reason ADR 0017 §10 and ADR 0014 §3
  give: it is governed as payload, so the fact would vanish at the boundary
  where it matters, and it could collide with a key the user chose.
- **A start and end time on each case.** It would read the clock in the
  driver, where `created_at` is passed in so that a run is reproducible. It
  would also put a time of day the host owns into a document that crosses.
  Durations answer the question without it.
- **The wall time alone.** It cannot say whether the system or the judge got
  slower, which is the question.
- **A derived third phase.** Refused in §2: wrong the day calls overlap, and
  it hides the calls of a replaced case record.
- **The judges' time on each verdict.** A verdict is what crosses (fixed
  decision 9), and a time on every verdict would multiply the key by the
  checks of a case. The case is where the calls are counted.
- **The journal alone.** The run is the document every reader reads, and the
  journal is a work file (ADR 0017 §2).
- **`judge_time` absent on a case with no judge call.** Refused by ADR 0084
  §2: absent is *not recorded*, and a case that called no judge recorded
  that it called none.

## Test plan

- A run with a judge that sleeps a known time: `judges_ms` at least that, and
  `judge_time` on the case.
- A case whose checks call no judge: `judge_time: {samples: 0}`, and a reader
  that says *no call*, not *not recorded*.
- A run killed and resumed: `target_ms` and `judges_ms` equal the
  uninterrupted run's call counts times the known sleeps. `resumed_at` holds
  one entry per leg after the first, each the time passed in to that leg,
  and the *at least* line appears where the killed leg wrote no end.
- A run nobody resumed writes no `resumed_at`, as today.
- A NaN and a negative time: left out, counted, never an error.
- A document written before the keys: every reader says *"not recorded"*.
- `test_the_resumed_run_is_the_document_the_kill_prevented`, with `duration`,
  `judge_time` and `resumed_at` removed by name, still byte for byte, and a mutation that
  writes any other key differently on resume turns it red.
