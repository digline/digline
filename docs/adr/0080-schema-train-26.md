# ADR 0080 — Schema train 26

- Status: accepted 2026-12-09, by Alessandro Prandini, as drafted: the
  passengers below, one migration step, `OUTPUT_VERSION` 8 for the reason §4
  gives, and the order of §7 (P-1830). Proposed the same day by the session
  that wrote it, at his request (P-1827), and accepted before any of it is
  built
- Shipped: unreleased
- Date: 2026-12-09
- Opens: `SCHEMA_VERSION` 25 → 26; `JOURNAL_VERSION` 3 → 4; `OUTPUT_VERSION`
  7 → 8. The train leaves with 1.7.0. This is the record the code follows to
  the letter: the records it carries decide *what* each key is, and this one
  decides *how they land together*
- Amends, by a dated note beside the place it amends, the text kept as
  written: [ADR 0078](0078-the-aggregate-over-the-cases-both-runs-judged.md)'s
  header, which says `OUTPUT_VERSION` 7 does not move (§4); and
  [ADR 0056](0056-a-migration-step-that-transforms.md) §6, *a removal is not
  a transformation* (§5, by the ruling of P-1830)
- Carries: [ADR 0076](0076-a-partial-measurement.md),
  [ADR 0077](0077-named-timings-inside-a-sample.md),
  [ADR 0078](0078-the-aggregate-over-the-cases-both-runs-judged.md); the
  word `one_of`, held back by the ruling of P-1796
  ([ADR 0069](0069-an-expectation-per-case.md) §2, noted 2026-12-06); #1062
  and its comment of 2026-12-01
- Does not carry: the band of
  [ADR 0075](0075-the-distance-between-two-outputs-measured-and-deferred.md),
  deferred by that record; [ADR 0079](0079-what-the-person-rejected-from-a-proposal.md),
  which opens no key
- Assumes: [ADR 0055](0055-a-migration-step-that-renames.md) and
  [ADR 0056](0056-a-migration-step-that-transforms.md), the steps that change
  what is written; [ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §4, the projection gate
- Touches, in `CLAUDE.md`'s *fixed* section: nothing beyond what each record
  it carries touches
- Number: 0080. Swept on 2026-12-09 across `origin/main` (`c10d212c`), every
  branch on the remote, every worktree of this repository and the open pull
  requests: the highest number taken anywhere was 0079
- Owed: the three lines on digline.dev that every new record needs

## Context

Four records and one issue ask the run document for keys, and a schema moves
once per release that moves it. Each record names its keys; none of them says
how the keys meet: one migration step, one bump of each version, one set of
old readers, one order of landing. This record says that. It was read at
`66f5ef85`, and every place cited is in that tree.

## Decision

### 1. The passengers

| Key | Documents | Decided by |
|---|---|---|
| `partial: {cases, samples, suite_samples, suite_config_hash}` on a run | run; journal header; `--json` of `run` and `list`, added. Never in a reference: promotion refuses a partial measurement | ADR 0076 §2 |
| `timings: {name: ms}` on a recorded response | run, payload, under `record_responses`; stripped from a reference with the answer | ADR 0077 §3 |
| `timings: {name: {samples, median_ms, max_ms}}` on a run | run; reference; `--json` of `compare` and `explain`, added | ADR 0077 §3 |
| `timings` on a case's record | journal | ADR 0077 §3 |
| `label` and `group` on a case's result, omitted while `None` | run; reference; journal case record | ADR 0078 §1 |
| `over` on an aggregate's verdict | run; reference | ADR 0078 §1 |
| `common: {cases, score_now, score_before}` on an aggregate's delta | `--json` of `compare` and `explain`, added | ADR 0078 §4 |
| `one_of`, a word of `CheckType` | run; reference: `check_type` on a verdict | P-1796 |
| `tolerance`, omitted where `None` | run; reference; journal, whose verdicts share the writer | #1062; §2 |
| `errored_at: [int]` on a folded verdict's score | run; reference; journal | #1062, comment of 2026-12-01; §3 |

### 2. A tolerance written as `0` and one never written (#1062)

The issue's proposal holds on three points and is corrected on three.

**It holds:**
- `Verdict.tolerance: float | None`, and an assertion's default `None`.
- The writer omits the key where it is `None`. `_verdict_to_dict` writes it
  always today (`src/digline/core/run.py:3028`).
- `uncertain_cases` uses `DEFAULT_MARGIN` only for `None`. Today it reads
  `verdict.tolerance > 0` as *declared* (`src/digline/core/uncertain.py:88`).

**It is corrected:**
- *"Identity reads `None` as `0`."* An identity reads no tolerance at all: it
  is in `IDENTITY_EXCLUDED` (`src/digline/core/assertions.py:328`). Only
  `config_hash` reads it (`core/run.py:2643` and `:2650`), and it reads
  `None` as `0`, so no hash moves.
- *"The reader is unchanged: a `0` written is a tolerance declared 0."* Not
  of a migrated document. Before schema 26 every verdict wrote `0`, declared
  or not, so a schema-25 document migrated to 26 would read its `0` as
  declared, and `uncertain` would lose its margin on every old run: the
  report of an old run would change. So the step from 25 removes
  `"tolerance": 0` from each verdict. That keeps today's reading, *declared
  none*, and invents nothing. It is the first step that removes a value. A
  removal is not a transformation: it writes nothing in place of what it
  takes away, and the gate [ADR 0056](0056-a-migration-step-that-transforms.md)
  §6 asks for cannot hold it, because that gate requires every position of
  the domain to hold the written path afterwards. So it is a nature of its
  own, `Removes`, with a gate of its own (§5). A tolerance other than `0` is
  kept as written.
- **The wire.** `tolerance` is typed `number` in `_VERDICT`
  (`src/digline/wire/contract.py:932`) and in `diff.check` (`:1071`). The
  wire writes `0` for `None` and keeps the type: a `null` would be a change
  of type, and a bump of its own.

`RunAssertion` keeps `tolerance: Ratio`, mandatory: an aggregate's tolerance
is never `None`.

### 3. Each sample's state: a field, `Score.errored_at`

`Score.errored_at` is the indices, in sample order, of the samples that
errored. It is written only where at least one sample errored, beside
`samples`, by `combine_samples` and by nothing else.

It is a field and not a key of `metadata`, for three reasons:
1. `Score`'s own rule (`src/digline/core/types.py:597`): a reading that
   decides from a bag of string keys is one typo from silence. `explain`
   decides which answer it shows from this one.
2. `metadata` is the assertion's namespace. A check of the user's own can
   write any key there, and under projection a foreign verdict's metadata
   is tokens and withheld values. A field written only by the fold is
   neither.
3. `explain` reads it without ambiguity:
   - `errored_samples` is `0`: the samples line up with the recorded
     answers, as today;
   - it is above `0` and `errored_at` is present: the sample is named;
   - it is above `0` and `errored_at` is absent: the document is from
     before schema 26, and the line says *"which sample disagreed is not
     recorded"* (`src/digline/report/text.py:1933`).

A nested fold (`sample_means`) indexes its outer samples.

*Noted 2026-12-09, by the maintainer's ruling that day (P-1836), the text
above kept as written:* `errored_at` is also written on the fold refused for
disagreement, the verdict in `error` whose samples did not agree, beside
`metadata["scores"]`. That verdict has no `samples`, because its score is
`None`, and `metadata["scores"]` is where its judged values are, so the
indices sit beside those. `combine_samples` writes both, and nothing else
does.

### 4. `OUTPUT_VERSION` 7 → 8

[ADR 0078](0078-the-aggregate-over-the-cases-both-runs-judged.md) §4 makes
the comparison on the common cases the delta's `outcome`, so a delta that
read `not_compared` reads `regressed` or `unchanged`. That changes what an
existing key holds. 1.6.0 has written 7, and by the rule above `_BASE`
(`src/digline/wire/contract.py:2414`) a change of meaning is a bump. It is
the reading [ADR 0012](0012-the-reading.md) §3 gave `not_compared` itself
on 2026-12-07.

The other passengers only add:
- `partial`, `timings` and `common` are added keys;
- `one_of` is a new value of a string key, `check_type` (`:2133`), and not
  a word of a map's key vocabulary;
- `tolerance` keeps its type.

The bump folds `_ADDED` into `_BASE`, and
`tests/test_wire_keys.py::test_a_bump_since_the_last_release_leaves_added_empty`
holds that. The bump lands with ADR 0078's code, not before it.

**Kept at 7, rejected.** `outcome` could stay `not_compared` with the
comparison read in `common.outcome`. Then the exit code would follow a key
that `counts` and `worse` do not read, and a consumer would see a
`not_compared` that exits `1`.

### 5. Migration

- **One step, `_STEPS[25]`.**
  - Nothing written for any key above. Absent is *not recorded*, and
    nothing is invented: no label, no group, no `over`, no timing, no
    `errored_at`, no `partial`, no `one_of` on a verdict written without a
    type. A key the step does not write is not declared as one it adds:
    the steps from 22 to 25 declared theirs the same way.
  - The removal of `"tolerance": 0` (§2). The step's nature is
    `Removes(results[].verdicts[].tolerance, 0)`, a fifth nature beside the
    four of `src/digline/store/migrate.py`: it removes the key at that path
    where it holds exactly that value, and touches nothing else. An
    aggregate's tolerance is outside its path and is kept.
  - **Its gate**, in `tests/test_migration_steps.py`, beside the gates of
    ADR 0055 §7 and ADR 0056 §6. Applied to documents of version 25, each
    ends in exactly one outcome:
    - **the value declared**: the key is gone;
    - **any other number**: the key is kept as written;
    - **the key absent, or not a number**: the step refuses, with a
      sentence it declares, and the document is left byte-identical;
    - **no position at the path**: the document is identical but for
      `schema_version`.

    Nothing outside the removed positions changes, and an outcome that is
    none of these, or a refusal with a sentence the step did not declare,
    is red.
- **Idempotent.** `digline migrate` on a schema-26 document writes nothing.
- **The journal.** A journal at version 3 is refused by name by a reader
  at 4, as every journal of another version is: a journal is a work file
  and nothing migrates it (`src/digline/store/file_store.py`, ADR 0017).
  A run interrupted under 1.6 is finished by 1.6 or started again. The
  version moves because a reader at 3 that ignored `partial` in a header
  would resume a partial measurement as a whole one, which is a misreading
  and not a miss.
- **Old readers.** A schema-26 document and a version-4 journal are refused
  by 1.5.3 and by 1.6.1 **on their version**, never on a word:
  `tests/test_one_of.py::test_a_1_5_3_reader_reads_a_run_with_one_of`
  turns around, and a schema-25 run without the word is still read.
- **The projection gate** classifies every new string:

  | Key | Under projection |
  |---|---|
  | `partial.cases` | tokens |
  | `partial.suite_config_hash` | a digest, in clear |
  | the names in `timings` | tokens |
  | `label` | in clear: digline's words |
  | `group` | a token |
  | `over` | in clear, as `assertion_id` is |
  | `one_of` | in clear |
  | `errored_at` and every count | numbers, the gate's one exclusion |

### 6. The ritual

**Both halves land with the bump, in the first pull request.** The gates
refuse a schema that no release row admits:
`tests/test_example_caps.py::test_the_schema_this_workspace_writes_belongs_to_a_release`
goes red the moment `SCHEMA_VERSION` moves while `pyproject.toml` names a
release that wrote 25. Schema 25 did the same: #1034 moved it and the
version to 1.5.0 on 2026-11-19, and 1.5.0 was tagged on 2026-12-04. The
version moves early only because the schema does, and what stays for the
cut is in §7, step 8.

- **The schema half.**
  - `_STEPS`.
  - The twelve example references, migrated.
  - `tests/test_example_caps.py` gains `RELEASED["1.7.0"] = 26`. The
    examples' caps, `<2`, admit a minor and do not move.
  - The tests that assert `SCHEMA_VERSION == 25` and the journal at 3.
- **The version half**, by `RELEASING.md`, *Before the tag: moving the
  number*: 1.7.0, the claims `LIVE` pins, `docker/README.md`'s minor tag,
  and the literals of 1.6.1 registered in `RECORDED`.
- **The plugins.** The floor does not move. No source under `packages/`
  reads a passenger. Searched for `.tolerance`, `check_type`,
  `TYPE_OF_CLASS`, `CaseResult`, `timings`, `uncertain_cases`,
  `errored_samples`, `.label` and `.group`, it finds nothing, with
  `from digline` found in 23 files as the control.
- **The site.** The three lines for this record.
- **An open pull request** whose fixtures write schema 25 takes the train
  by merging `main`.

### 7. The order of the code

Three pull requests. Each commit is green on its own.

1. **The bump.**
   - Both versions move.
   - `_STEPS[25]` is written.
   - The tests move from 25 to 26 and from 3 to 4.
   - The old readers turn around.
   - Both halves of the ritual (§6).
   - No new key is written yet.
2. **#1062.**
   - `tolerance: float | None`.
   - `config_hash` reads `None` as `0`.
   - `uncertain` uses its margin only for `None`.
   - The wire writes `0`.
3. **`errored_at`**, and `explain` names the sample.
4. **`one_of`** in `CheckType` and `TYPE_OF_CLASS`.
   *Corrected 2026-12-09, before this record landed:* step 8 was *the
   ritual*, the references, the caps, `RELEASED` and the version, and the
   gates put all of it in step 1 (§6).
5. **ADR 0078.**
   - `label`, `group` and `over`.
   - The recount and `common`.
   - The sentence that names a moved count's causes.
   - `OUTPUT_VERSION` 8, with `_ADDED` folded.
6. **ADR 0077.**
   - `timings` on a response, on a run and in the journal.
   - `Suite.timings`.
   - `LatencyBudget(timing=)`.
7. **ADR 0076.**
   - `run --case` and `--samples`.
   - `Suite.partial`.
   - The `partial` key and the refusals.
   - `--run latest`.
8. **The cut**, by `RELEASING.md`: the `Shipped:` lines, the changelog's
   date, and what follows the tag. The references are migrated again only
   if a passenger after the bump changed what they hold.

Commits 1 to 4 are the first pull request, 5 the second, 6 to 8 the third.

### 8. The train's test plan

- **Each passenger's own test plan**, in its record.
- **A migrated document reads as before.** A schema-25 document migrated
  to 26 gives the same `report`, `explain` and `compare` output, byte for
  byte, `uncertain` included. The control: the same document migrated
  without the removal of `0` changes the `uncertain` section.
- **`migrate` on 26** writes nothing.
- **A suite that uses no new feature** writes a run whose new keys are all
  absent.
  *Noted 2026-12-09, by the session that built ADR 0078 (P-1836), the line
  above kept as written:* `label`, `group` and `over` record what a suite
  already declares, a mark, a group and an aggregate, and ask for nothing
  new. So the line holds for a suite with no aggregate, no mark and no
  group. A suite that declares any of them writes them from 26 on, and
  `tests/test_schema_train_26.py` holds both halves.
- **The old readers**, as §5 says.
- **The projection gate** classifies every new string.
- **Under `OUTPUT_VERSION` 8**, `_ADDED` is empty.

### 9. What the train does not carry

- ADR 0075's band.
- A cost per named part.
- The judge's time.
- A recount over samples, or of a check of the user's own.
- `null` for `tolerance` on the wire.
- Any key for ADR 0079.

## Consequences

- One release moves the schema once, for five reasons, and the code lands in
  three pull requests whose order this record fixes.
- An old run migrated to 26 reads as it did. A run written at 26 tells a
  tolerance declared `0` from none declared.
- A program reading `--json` meets `OUTPUT_VERSION` 8 from the second pull
  request on.

## Alternatives considered

- **One schema bump per record.** Rejected: five bumps in one release,
  five steps and five rounds of the ritual, for keys that land within days
  of each other.
- **Keep `OUTPUT_VERSION` 7.** Rejected in §4.
- **Read `0` by the document's schema instead of removing it.** Rejected:
  `migrate` rewrites the schema number, so after a migration the reader
  could no longer tell.
- **`errored_at` as a key of `metadata`.** Rejected in §3.
- **The removal held as a transformation.** Rejected, by Alessandro
  Prandini's ruling of 2026-12-09 (P-1830): a transformation that may write
  *absent* would loosen the rule that holds every transformation, for a case
  that is not one. A removal is not a transformation, and its gate says so.
- **A flag on the document instead of the removal**, read by `uncertain` as
  *a `0` here may not have been declared*. Rejected by the same ruling: it
  hides the question behind a key this record did not name.
