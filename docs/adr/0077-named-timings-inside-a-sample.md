# ADR 0077 — Named timings inside a sample

- Status: accepted 2026-12-09, by Alessandro Prandini, with the way this
  record recommends: timings a target reports by name, the names the suite
  declares summarised on the run and kept by the reference, and the floor
  through `LatencyBudget` (P-1825). Proposed the same day by the session that
  wrote it, at his request (P-1824), and accepted before any of it is built
- Shipped: unreleased
- Date: 2026-12-09
- Opens: `SCHEMA_VERSION` 26, by two keys, `timings` on a recorded response
  and `timings` on a run; `JOURNAL_VERSION` 4, by `timings` on a case's
  record. Both are the schema train that leaves with 1.7.0, one bump for
  every passenger. Added keys under `OUTPUT_VERSION` 7, which does not move.
  One reserved key of `Response.metadata`, one field on `Suite`, one field on
  `LatencyBudget`. No `config_hash` moves for a suite that uses none of them
- Amends, by a dated note beside the place it amends, the text kept as
  written: `docs/api.md`, *The trajectory a function target reports*, and
  `docs/rejudge.md`, *What a check reads in a replay*, which no record rules
- Leaves as written: [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §5, a reference holds no recorded answers;
  [ADR 0025](0025-the-tokens-and-the-bill.md), the bill;
  [ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md), the noise
  floor; [ADR 0060](0060-the-steps-of-a-trajectory-live-recorded-and-collected.md)
  §5, the steps
- Assumes: fixed decisions 4 and 9;
  [ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §4 and §7, the tokens and a name that carries an answer;
  [ADR 0069](0069-an-expectation-per-case.md) §2 point 5, a field omitted
  from an identity while it is `None`; the ruling of P-1794, that `compare`
  never reads `runs/`
- Touches, in `CLAUDE.md`'s *fixed* section: decision 9, applied and not
  changed: a number is not payload, and a name crosses only where the
  suite's code declares it. Decision 4: a timing is a budget through
  `LatencyBudget` and never a metric that gates on its own
- Number: 0077. Swept on 2026-12-09 across `origin/main` (`dc6116af`), every
  branch on the remote, every worktree of this repository and the open pull
  requests: the highest number taken anywhere was 0076
- Owed: the three lines on digline.dev that every new record needs

## Context

Three frictions from a hand-written multi-turn agent in Python with a suite of
its own.

- **The latency of one call inside a sample.** The person wanted the latency
  of the call that decides, as a median and a worst, for two models and then
  for three configurations of one call. digline gives the latency of the whole
  sample, with the preparation around the call, which is tens of seconds. Both
  times the person wrote the call's milliseconds into the target's output and
  computed the figures with a script.
- **A re-judge does not hand back the answer's metadata.** A check that read
  facts the target put in `Response.metadata` saw an empty mapping in a
  re-judge and failed every case, and nothing said why.

**What was read, at `dc6116af`.** Read in the code, not measured by a run.

1. **A recorded answer's latency is the whole sample.**
   `RecordedResponse.latency_ms` (`src/digline/core/run.py:1376`) is what
   `ProviderTarget` measures around its call
   (`src/digline/targets/provider.py:252`). It is recorded only under
   `record_responses`, and it is payload with its answer: `redact()` drops
   it, and promotion strips it with the answer.
2. **`Response.metadata` is not in the run file.** `recorded()`
   (`src/digline/run/driver.py:725`) keeps only the trajectory's keys of it,
   `tool_calls`, `finish`, `tools` and `steps`. A replay rebuilds those alone
   (`src/digline/run/replay.py:90`), and `docs/rejudge.md` says every other
   key is absent there.
3. **A step carries no time.** `RecordedStep` holds `index`, `actor`,
   `finish` and `call` (`core/run.py:1166`). Steps carry no name, and their
   number moves from one sample to the next.
4. **`LatencyBudget` reads the whole sample** (`src/digline/core/assertions.py:2654`).
   It has a mandatory `tolerance` and a `floor_standard_errors`, and
   `budget_exceedances` (`src/digline/core/sampling.py:581`) already recovers,
   from its samples, the calls over the cap and the worst of them.
5. **The judge's time is counted and written nowhere.** `JudgeBase` adds up
   its `latency_ms` (`src/digline/targets/judge.py:559`), and `CallTotals`
   holds no latency (`core/run.py:1640`).
6. **A reference holds no time at all.** The per-sample line `compare` and
   `diff` print (`src/digline/report/per_sample.py`) gives the reference's
   mean cost from its bill and says it has no median and no time.
7. **The channel already exists.** A function target reports its trajectory
   through reserved keys of `Response.metadata` (`docs/api.md`, *The
   trajectory a function target reports*), and digline records them and hands
   them back in a replay.

## Decision

### 1. A target reports named timings

`Response.metadata["timings"]` is a mapping from a name to milliseconds: a
reserved key, beside `tools`, `tool_calls` and `steps`, for their reason: it
is how a function target reports what happened inside it. A value that is not
a finite, non-negative number is refused, naming the key, as a trajectory that
contradicts itself is. `default_mapper` hands it to the checks as
`metadata["response"]["timings"]`, live and in a replay.

### 2. The suite declares the names it reads

`Suite.timings: Sequence[str]`, empty by default.

- **A declared name is a word of the suite's code**, so it may cross a
  boundary, as a check's name does. Under projection it is a token (ADR 0034
  §4).
- **A name the target reports and the suite does not declare** stays on the
  recorded answer, which is payload, and enters no summary. `run` says it
  once per name: *"the target reported a timing the suite does not declare:
  NAME"*. A name chosen at run time can be built out of the answer (ADR 0034
  §7), so only a name the code declares crosses.
- `Suite.timings` is not in `config_hash`: it declares what is read, not a
  rule.

### 3. Where a timing is recorded

- **On the recorded answer**, `timings: {name: ms}`, under
  `record_responses`, whole or nothing with the answer, and payload as the
  answer is.
- **On the run**, `timings: {name: {samples, median_ms, max_ms}}`, for the
  declared names alone, over every answer the target gave in the run.
  - Absent where the suite declares none, and on every document written
    before schema 26.
  - Computed by the driver beside the aggregates, from what it already holds.
  - Kept by `promote`, as the bill is. It is not payload: numbers, and names
    the suite's code declares.
  - `samples` says how many answers reported the name, so a name some samples
    did not report says so.
- **In the journal**, a case's record carries its samples' timings for the
  declared names, whatever the suite records, so a resumed run summarises
  every leg. This is the reason the bill rides the journal
  ([ADR 0025](0025-the-tokens-and-the-bill.md) §11).

### 4. The floor goes through `LatencyBudget`

- `LatencyBudget(timing="decision", max_ms=…, tolerance=…)` reads
  `metadata["response"]["timings"]["decision"]` instead of the sample's
  latency.
- `timing` is a field omitted while `None`, so no budget declared before it
  existed changes identity.
- A sample that did not report the name is an error, by the budget's own
  rule: an unverifiable budget is not a budget met.
- The name is not written into the verdict's metadata. The check's name and
  its identity say which timing it read.
- Its samples, its tolerance and its `floor_standard_errors` give the noise
  floor (ADR 0050), and `budget_exceedances` gives the calls over the cap and
  the worst one. No key is added for either.

### 5. What is printed

- **`compare`**: one line per declared name, with both sides, and never an
  exit code: *"decision: median 812.0 ms → 930.0 ms, worst 1400.0 → 2100.0 ms
  (78 and 78 samples)"*. Against a reference that records no timings: *"the
  reference records no timings"*.
- **`diff`**: the same line, from both runs' summaries.
- **`report`** and **`explain`**: the run's summary, in a section of its own,
  in every locale.
- **`--json`** of `compare` and `explain`: `timings`, an added key.
- The per-sample line of `report/per_sample.py` does not move.

### 6. Replay and re-judge

A replay hands back the timings that were recorded, never new ones. A
re-judge's summary is computed from them and is said as replayed, as its
`latency_ms` is.

### 7. What it does not do

It does not decide that something is going wrong: that is a reading of a
series of timings, outside the core. It gives no percentile beyond the median
and the worst, no cost per named part, and not the judge's time. It does not
replay `Response.metadata` at large: every key but `timings` and the
trajectory's stays absent in a replay. No timing moves an exit code except
through a `LatencyBudget` a suite declares.

## Consequences

- The latency of the call that decides is read in `compare`, against a
  reference, in CI, without `record_responses`.
- The re-judge friction is answered for timings only. Any other key of
  `Response.metadata` stays absent in a replay, as `docs/rejudge.md` says.
- A probe on a schedule that follows timings reads the run's summary. That
  reading is not built here.

## Alternatives considered

- **A time per step.** Rejected. A step carries no name and their number
  moves between samples, so a median by index means nothing, and the call
  that matters cannot be named.
- **The sample split between the target and the judge.** Not the question
  the frictions ask. The judge's time on its line of the bill is left to a
  record of its own.
- **A typed field, `Response.timings`.** Rejected in favour of the reserved
  key. ADR 0025 §5 prefers a typed field for the token counts, but a function
  target already reports its trajectory through keys of `Response.metadata`,
  and the friction asked for exactly that. The key is validated as strictly
  as `steps` is.
- **Nothing on the reference, and the reading in `diff` alone.** Rejected by
  P-1794's reasoning: `compare` is the reading CI makes, and it must not read
  `runs/`.
- **Every reported name in the summary.** Rejected: only a name the code
  declares crosses (§2).

## Test plan

- A reported timing reaches a check live, and in a replay as it was
  recorded. The control: one that was not reported is absent.
- A malformed value is refused, naming the key.
- An undeclared name stays on the answer, is said once, and is in no summary.
- The summary: `samples`, the median and the maximum, over the target's
  answers, kept by `promote`. The mixed case first: a name some samples
  reported and others did not.
- A resumed run summarises every leg, with `record_responses` off.
- `LatencyBudget(timing=…)`: a missing name errors, and the floor and the
  exceedances come from its samples. A budget without `timing` keeps its
  identity, held by a test.
- `compare` prints the line and its exit code does not move. A reference
  written before schema 26 says that it records no timings.
- Under projection the names are tokens and the numbers are in clear.
- Every assertion is mutated once and the mutation caught, as
  `CONTRIBUTING.md` says.

## Keys for train 26

- Run document: `timings` on a recorded response; `timings` on a run.
- Journal: `timings` on a case's record.
- Migration: absent is *not recorded*, and the step invents nothing.
- Projection: the names are classified as tokens.
- `OUTPUT_VERSION` 7: added keys only.

## Not decided here

- A cost per named part.
- The judge's time.
- Percentiles beyond the median and the worst.
- A reading of timings as a series.
- A declarative target's path to its timings.
