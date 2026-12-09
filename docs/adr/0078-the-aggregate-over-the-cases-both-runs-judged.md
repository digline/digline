# ADR 0078 — The aggregate over the cases both runs judged

- Status: accepted 2026-12-09, by Alessandro Prandini, as drafted: the five
  aggregates digline ships recounted on the cases both runs judged, from three
  keys the documents record, with the causes of a moved count said (P-1827).
  Proposed the same day by the session that wrote it, at his request
  (P-1825), and accepted before any of it is built
- Shipped: unreleased
- Date: 2026-12-09
- Opens: `SCHEMA_VERSION` 26, by three keys, `label` and `group` on a case's
  result, each omitted while `None`, and `over` on an aggregate's verdict;
  `JOURNAL_VERSION` 4, by `label` and `group` on a case's record. Both are the
  schema train that leaves with 1.7.0, one bump for every passenger. One added
  key under `OUTPUT_VERSION` 7, which does not move: `common` on an
  aggregate's delta
  *Corrected 2026-12-09 by [ADR 0080](0080-schema-train-26.md) §4, the line
  above kept as written:* `OUTPUT_VERSION` moves to 8 with this record's
  code. §4 makes the comparison on the common cases the delta's `outcome`,
  so a delta that read `not_compared` reads `regressed` or `unchanged`:
  a change of what an existing key holds, after 1.6.0 wrote 7, is a bump
  by the rule above `_BASE` in `src/digline/wire/contract.py`. `common`
  stays an added key
- Amends, by a dated note beside the place it amends, the text kept as
  written: [ADR 0012](0012-the-reading.md) §3, as amended 2026-12-07, the
  outcome `not_compared`
- Leaves as written: [ADR 0065](0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md),
  `compare` reads two documents and is pure;
  [ADR 0027](0027-the-run-reconciles.md) §6, an aggregate finds its verdict by
  identity; [ADR 0049](0049-a-run-that-judged-nothing-does-not-pass.md); the
  rule that a flip from `pass` to `fail` over a moved denominator stays
  `regressed` and exits `1`, pinned by `tests/test_denominator.py`
- Assumes: fixed decision 9; [ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §4, a group label is a token under projection;
  [ADR 0076](0076-a-partial-measurement.md), a partial measurement never
  reaches `compare`
- Touches, in `CLAUDE.md`'s *fixed* section: decision 9, applied and not
  changed. A case's label is a word of digline's vocabulary and crosses as a
  status does; a group crosses as it does today
- Number: 0078. Swept on 2026-12-09 across `origin/main` (`0f44d896`), every
  branch on the remote, every worktree of this repository and the open pull
  requests: the highest number taken anywhere was 0077
- Owed: the three lines on digline.dev that every new record needs

## Context

Two frictions from a hand-written multi-turn agent in Python with a suite of
its own.

- **A grown suite.** The suite grew after its reference. `compare` set the
  aggregate over the reference's cases beside the aggregate over the larger
  set, in one line, as a flip from pass to fail, and the line did not say
  that the two counted different cases. On the cases both held the figure
  barely moved. The person computed it with a script, from the reference and
  the runs.
- **Two cases not judged.** A run held the reference's cases, two of them not
  judged because the judge errored. Its aggregate was declared *not the same
  measurement* as the reference's, as though the suite had grown.

**What was read, at `0f44d896`.** Read in the code, not measured by a run.

1. **A moved count, whatever moved it.** `_denominator_moved`
   (`src/digline/core/compare.py`) compares the two matrices' `considered`.
   A case added and a case not judged move it alike: a case in error is
   counted under `Matrix.errored_excluded` (`src/digline/core/aggregate.py`)
   and leaves `considered`.
2. **What it decides.** From 1.6 the delta reads `not_compared` and exits `0`
   (ADR 0012 §3, as amended 2026-12-07). A flip from `pass` to `fail` stays
   `regressed` and exits `1`, on purpose: red is the side this product chooses
   to be wrong on.
3. **What it says.** `fact.denominator_moved` and
   `explain.tally.denominator_moved` (`src/digline/report/text.py`) say that
   the count moved and not why. The cause can already be read off the two
   documents: `Comparison.cases` holds the cases added and removed, and each
   side's matrix its `errored_excluded`.
4. **No recount is possible from a document.** `CaseResult`
   (`src/digline/core/run.py`) records no label and no group. An aggregate's
   verdict records its own identity, a digest, and not which check it
   counted: the driver finds that check by `over_id` (`src/digline/run/driver.py`,
   ADR 0027 §6) and writes it nowhere. And `compare` may not read the suite
   (ADR 0065).
5. **A check of the user's own.** `RunAssertion` is a `Protocol`
   (`src/digline/core/aggregate.py`), and its code is not in a document. The
   five aggregates digline ships carry a `check_type` word on their verdict.

## Decision

### 1. What a document records

- `CaseResult.label`: `"positive"` or `"negative"`, as the suite declared it.
- `CaseResult.group`: the case's group.
- An aggregate's verdict gains `over`: the `assertion_id` it counted, the
  identity `Suite` resolved `over` to.
- `label` is digline's vocabulary and crosses in clear, as a status does.
  `group` is a token under projection, as it is in an aggregate's name.
  `over` is an identity and crosses as `assertion_id` does.

### 2. The common cases

The common cases of an aggregate are the cases its matrix counted on **both**
sides: held by both runs, judged on both, and set aside on neither (canary,
calibration, reviewed, not asked, suspended). For a grouped aggregate they
are its group's. `compare` rebuilds each side's outcomes on those cases from
the document alone, through `over` and `label`, and applies the formula its
`check_type` names. It is a pure function of the two documents.

### 3. When it applies

- Only where the two sides counted different cases (`denominator_moved`).
- Only to the five aggregates digline ships, recognised by `check_type`. A
  `RunAssertion` of the user's own is said and not computed: its code is not
  in a document.
- A side written before schema 26 records no labels. The line says so, and
  the delta stays what it is today.

### 4. The delta

- The common-case figure is compared against the tolerance and each side's
  threshold, as any delta is, and its outcome becomes the delta's outcome:
  `regressed` exits `1`, `unchanged` exits `0`. This is a red that
  `not_compared` did not give, and it is meant: it is a comparison.
- A flip from `pass` to `fail` over the whole runs keeps its rule and its
  exit `1`, and the line says both figures.
- `AssertionDelta` gains `common: {cases, score_now, score_before}`, an added
  key under `OUTPUT_VERSION` 7.

### 5. What is printed

- `compare`, `explain`, `report` and `diff`: *"accuracy, on the 32 cases both
  runs judged: 0.937500 → 0.875000 (whole runs: 0.968750 over 32 → 0.886364
  over 44)"*.
- The sentence on a moved count names its causes: *"{added} added, {removed}
  removed, {errored_now} not judged in this run, {errored_before} not judged
  in the reference"*. This needs no key, and is said wherever a count moved,
  for every aggregate.

### 6. What it does not do

- It never reads the suite.
- It does not recompute a check of the user's own.
- It does not recompute from samples: it reads each case's verdict, as the
  aggregate does.
- It does not relax the flip from `pass` to `fail`.
- It does not compare against a reference without labels.
- It does not judge whether a suite should have grown.
- A partial measurement never reaches `compare` (ADR 0076). In `diff`, a
  partial measurement against a whole one is read on the common cases by
  this same rule.

## Consequences

- The grown suite reads its figure on the line. The run with two cases not
  judged reads *"2 not judged in this run"*, and is compared over the cases
  both runs judged.
- A grown suite stops reading as unmeasurable for the five aggregates digline
  ships, and can exit `1` on the cases it shares with the reference.
- A run's case results grow by two words each where the suite declares
  labels or groups. A suite with neither writes the bytes it wrote before.
  *Noted 2026-12-09, by the session that built this record (P-1836), the
  two sentences above kept as written:* the second holds only for a suite
  with no aggregate as well. `over` is written on every aggregate's
  verdict, so a suite with an aggregate and no label, a pass rate, writes
  `over` from 26 on.

## Alternatives considered

- **Say only the counts and their causes.** Taken as part of §5, rejected as
  the whole answer: the friction asks for the number.
- **Recount in `diff` alone.** Rejected: it needs the same keys, since a run
  records no labels either, and `compare` is the reading CI makes.
- **Read the labels from the suite in `compare`.** Rejected by ADR 0065: the
  same two runs would compare differently on two checkouts.
- **Recount every aggregate, a user's own included, by calling it.**
  Rejected: its code is not in a document.

## Test plan

- A grown suite: the common figure. The control: the same runs without the
  added cases give the same number.
- Cases not judged on one side leave the common set and are said as not
  judged, never as added.
- A grouped aggregate counts its group alone.
- A check of the user's own is said and not computed.
- A reference before schema 26 says it records no labels, and the exit code
  is today's.
- A flip from `pass` to `fail` still exits `1`. A common-case regression
  exits `1`. Unchanged on the common cases exits `0`.
- Under projection: groups are tokens; labels and `over` are in clear.
- Each of the five formulas on the common cases is mutated once and the
  mutation caught, as `CONTRIBUTING.md` says.

## Keys for train 26

- Run document: `label` and `group` on a case's result; `over` on an
  aggregate's verdict.
- Journal: `label` and `group` on a case's record.
- Migration: absent is *not recorded*, and the step invents nothing.
- `--json`: `common` on an aggregate's delta, an added key.

## Not decided here

- A recount over samples.
- A recount of a check of the user's own.
