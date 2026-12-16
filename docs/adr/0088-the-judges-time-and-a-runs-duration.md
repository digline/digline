# ADR 0088 — The judges' time and a run's duration

- Status: proposed 2026-12-16, by the session that wrote it, at Alessandro
  Prandini's request (P-1920). **Not accepted**: nothing here is ruled, and no
  code follows it until he accepts it
- Shipped: unreleased
- Date: 2026-12-16
- Opens, if accepted: keys on the run, the reference and the journal (§2),
  so `SCHEMA_VERSION`, `JOURNAL_VERSION` and added keys of `OUTPUT_VERSION`.
  Which schema train carries them is decision 5 below
- Amends, if accepted: [ADR 0017](0017-the-journal-and-the-resumed-run.md)
  §10, by a dated note beside it (§4 here)
- Assumes: [ADR 0014](0014-what-may-ride-a-schema-bump.md) §1 and §2, what
  may ride a bump and absent as *not recorded*;
  [ADR 0017](0017-the-journal-and-the-resumed-run.md) §3, §9 and §10;
  [ADR 0025](0025-the-tokens-and-the-bill.md) §11, the bill on the journal;
  [ADR 0077](0077-named-timings-inside-a-sample.md) §3, §5 and §7, timings by
  name, kept by the reference and summed across legs, *"not the judge's
  time"*; [ADR 0085](0085-schema-train-27.md) §3, `judge_usage` on a journal
  case record
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. Decision 4 is a budget,
  and this record declares none (§6)
- Number: 0088. Swept on 2026-12-16 across `origin/main` (`dcf6167e`), every
  branch on the remote, every worktree of this repository, the open pull
  requests (#1123 and #1204, neither of which adds a record) and `private/`:
  the highest number taken was 0087
- Owed: the three lines on digline.dev that every new record needs

**Asked of Alessandro, one line each:**

1. Whether a run records the judges' time and its own duration, per phase, with the names in §2.
2. Whether the reference keeps them, as it keeps ADR 0077's timings, or the run alone.
3. Whether a run records how many legs it took, which is a mark of a resume that ADR 0017 §10 says a run does not carry (§4).
4. Whether ADR 0017 §10's promise narrows from *byte for byte* to *byte for byte less the named time keys* (§4), and `tests/test_journal.py`'s assertion with it.
5. Which schema train carries the keys.

**How to read the clauses.** *Measured* names the tree it was read on.
*Derived* follows a record it names. *Proposed* is this record's, and nothing
proposed is ruled. Every place cited was read on `main` at `dcf6167e`.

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

## Decision (proposed)

### 1. Durations, never times of day

*Derived.* The `host` layer alone reads the clock, and a duration is not a
clock (`CLAUDE.md`, *Structure*): `perf_counter` is allowed in a target and in
a judge, and is what fills `latency_ms`. Every value here is a duration in
milliseconds from `perf_counter`. No timestamp is added: `created_at` stays
the launch, passed in, as ADR 0017 §8 keeps it.

### 2. What is recorded, where, under which names

*Proposed.*

- **On each case of the run, `judge_time: {samples, median_ms, max_ms}`**:
  the judges' calls for that case, in the shape of ADR 0077's summary. Not
  payload: numbers, recorded whatever the suite records, so present without
  `record_responses`, which `case_latency` is not.
- **On the run, `duration`**:

  ```json
  "duration": {
    "wall_ms": 81234.0,
    "target_ms": 60010.0,
    "judges_ms": 19020.0,
    "legs": 2,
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
  - `legs` and `legs_timed`: decision 3.
  - `left_out`: §3.
  - **No third phase.** The rest is not derived as `wall_ms − target_ms −
    judges_ms`. The driver calls in sequence today, so that difference would
    hold, but it would stop holding the day calls overlap. And it would hide
    the time of a call whose case was retried (§5).
- **On the reference**, `duration` and each case's `judge_time`, kept by
  `promote` as the bill and ADR 0077's `timings` are, if decision 2 says so.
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
- **What falls.**
  - The equality is no longer byte for byte. A duration differs between two
    executions of the same run whether or not one was killed, so no
    uninterrupted document exists to be equal to. The promise becomes *byte
    for byte less `duration` and `judge_time`*, named, and the test compares
    the two documents with those keys removed by name, so any other key is
    still compared byte for byte.
  - With `legs`, a resumed run is told apart from an uninterrupted one: a
    marker by another name. ADR 0017 §10's brief foresaw `resumed_at` as a
    passenger for a later bump. `legs` is the count without the times of
    day. Decision 3 is whether to record it. Without it, `wall_ms` cannot say
    that a leg is missing (§5).
- **What is lost.** The strongest form of the promise, that the document says
  nothing about the run's history. And a test that needed no list of
  exceptions now needs one, which a later key could be added to wrongly.
  That list is the price.

### 5. A resumed run's sums

*Proposed.*

- `target_ms` and `judges_ms` are the sums of every case record of every leg,
  as the bill is (ADR 0025 §11), so they are whole for the cases measured.
- `wall_ms` is the sum of the legs that recorded one. A leg killed before it
  ended wrote none. Then `legs_timed` is less than `legs`, and every reading
  says *"at least 81234.0 ms; 1 of 3 legs did not record its time"*, never a
  total read as whole.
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
- No time moves an exit code.
- No percentile beyond the median and the worst, as in ADR 0077 §7.
- No time of day.

### 7. What is printed

*Proposed*, in the shape of ADR 0077 §5.

- `compare`: one line for the judges and one for the run, with both sides,
  never an exit code. For example *"judges: median 410.0 ms → 980.0 ms, worst
  1200.0 → 3100.0 ms (60 and 60 calls)"*. Against a reference that records
  none, the line says *"the reference records no judges' time"*.
- `explain` and `report`: a section with the run's duration by phase and the
  legs.
- `--json` of `compare` and `explain`: `duration` and `judge_time`, added
  keys.

## Consequences

- *"The system got slower"* and *"the judge got slower"* become two lines.
- A run stopped by its ceiling says how long it ran.
- A resumed run is told apart from an uninterrupted one, if decision 3 says
  so, and ADR 0017 §10 takes a note.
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

## Test plan, if accepted

- A run with a judge that sleeps a known time: `judges_ms` at least that, and
  `judge_time` on the case.
- A run killed and resumed: `target_ms` and `judges_ms` equal the
  uninterrupted run's call counts times the known sleeps. `legs_timed` is
  less than `legs` where the killed leg wrote no end, and the line says *"at
  least"*.
- A NaN and a negative time: left out, counted, never an error.
- A document written before the keys: every reader says *"not recorded"*.
- `test_the_resumed_run_is_the_document_the_kill_prevented`, with the named
  keys removed, still byte for byte, and a mutation that writes any other key
  differently on resume turns it red.
