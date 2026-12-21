# ADR 0084 — Not recorded, and declared empty

- Status: accepted 2026-12-11
- Shipped: 1.8.0 — §1, and §3.2's order in `sighting` for a document that
  names no writer. The rest of §3 (`reported`, what an old store sees, the
  journal) and §4 ship in 1.11.0, with schema train 27. §2 is not built
- Noted: 2026-12-16 (P-1913). §2 is not built in 1.9.0 either:
  `judge_totals` (`src/digline/run/driver.py`) reads no verdict at
  `16221256`. ADR 0085 says in three places that §2 leaves with 1.8.0, and
  the line above says it did not. The line above is the one that holds.
  ADR 0085 takes the same note
- Noted: 2026-12-20 (P-1974). **§3 and §4 are built for schema 27**, which no
  release carries yet, so *Shipped* above does not move. §2 stays off the
  train. What the code settled is beside §3.2 and §4
- Date: 2026-12-11
- Opens: two fields of `SystemConfig`, `reported` and `reviewed`, asked of
  schema train 27; `JOURNAL_VERSION` with the same train, because the journal
  writes a configuration with the document's own serializer (§3.4). No key of
  the JSON contract of its own (§3.4). No entry in the layout of
  `.digline/<tenant>/`
- Answers: [ADR 0030](0030-the-configuration-an-application-reports.md)
  §5.1, the `unreviewed` field, owed since 2026-09-25 (§4); and the second
  half of the violation [ADR 0056](0056-a-migration-step-that-transforms.md)
  §2 declares for `_add_configs`, which its note of 2026-10-29 left
  unrepaired (`sighting`, §3.3)
- Amends, by a dated note beside the place it amends, the text kept as
  written: ADR 0030's header and §5.1 (§4); ADR 0056 §2's note of
  2026-10-29 (§3.3); [ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §2, where a projection to commit *"starts from a promotion"*, read
  through `promoted_at` (§1)
- Assumes: fixed decisions 3 and 9; [ADR 0014](0014-what-may-ride-a-schema-bump.md)
  §2 (absent is how *not recorded* is written) and §3 (`promoted_at` and
  `digline_version`, both from schema 10); [ADR 0005](0005-the-configuration-of-the-system-under-test.md)
  §6 and §8; [ADR 0020](0020-the-reading-across-runs.md) §3, `sighting`'s rows;
  [ADR 0025](0025-the-tokens-and-the-bill.md) and #563, the markers of a line
  of calls; [ADR 0038](0038-the-projection-of-a-run-nobody-promoted.md) §1, the served
  projection; ADR 0056 §1–§3
- Touches, in `CLAUDE.md`'s *fixed* section: nothing
- Number: 0084. Swept on 2026-12-11 across every ref this clone holds, every
  worktree of this repository and the open pull requests: the highest
  number taken was 0082, and 0083 is the record that lands beside this one
- Owed: the three lines on digline.dev that every new record needs

**How to read the clauses.** *Ruled* is a direction Alessandro gave before
this record and is transcribed. *Derived* follows the code or a record it names
and is checked against it. *New* is decided here. Every place cited was read
on `main` at `543222a1`.

## Context

**The shape.** A container can be empty for two reasons, and the type does
not say which. *Declared empty* is a fact somebody reported. *Not
recorded* is the absence of a report. Each reader picks one of the two. A
reader that picks *declared empty* on a document that could record nothing
states a fact nobody measured. The record that named the shape found it in
three places on 2026-10-28 and 2026-10-29. A fourth, `promoted_at`, was
dictated the same day and never had a record of its own.

**The instances, as they stand at `543222a1`.**

1. **`promoted_at`.** It is empty on a run, and on a baseline promoted
   before the field existed, schema 10 (`707e733b`, 2026-09-11, first in
   v0.10.0). The readers disagree about what empty means:
   - read as *a reference whose date was not recorded*: `cli/view.py:1101`,
     `report/log.py:1130` (*"Reference {run}, recorded {created_at}; when it
     was approved was not recorded."*), `report/render.py:3586`,
     `store/deletion.py:41`, `cli/recorder_pages.py:1634`;
   - read as *not promoted*: `core/projection.py:80`, `project`'s refusal
     *"this run was not promoted"*, and `store/file_store.py:864`,
     `read_baseline`'s `NotAReferenceError` for a projected document.
   Measured on 2026-12-11, read-only: of the baselines committed
   under `examples/`, six carry no `promoted_at`. They are external-app,
   langchain, langchain4j, llamaindex, operator and quickstart-toml, all
   added between 2026-08-27 and 2026-09-10. `project` refuses each of them
   with that sentence. The six that carry it get past that refusal.
2. **The configuration.** `SystemConfig`'s docstring makes `{}` mean three
   things at once: *"a plain function, an `HttpTarget`, a run written
   before ADR 0005"*. The judge side adds a fourth, a suite with no judge.
   `config_deltas` rule 2 reads a side with nothing as *not recorded*
   (`core/compare.py:2098`). `sighting` (`report/log.py:370`) returns
   `declared_nothing` before it looks at the writer, so `log` says
   *"declared no configuration"* of a document from before ADR 0005 and of a
   suite with no judge.
3. **A judge's counters declared zero.** A wrapper that keeps `JudgeBase`'s
   `raised_calls`, `uncounted_calls` and `unpriced_calls` at zero, around a
   judge that spends, reads as a complete line of no call: `calls` 0,
   `every_call_seen` and `every_cost_known` `true`, equal to `NO_CALLS`, and
   the terminal prints nothing (`judge_totals`, `run/driver.py:415`).
   Measured on 2026-10-29, before this record, on three shapes of wrapper;
   not measured again here.
4. **`unreviewed`** (ADR 0030 §4, §5.1). A run whose suite declares no
   `expect_config` was to record that its configuration is unreviewed. The
   field is unbuilt, so a configuration the measured application reported
   reads exactly like one a reviewed file declared.

## Decision

### 1. `promoted_at` empty: a reference whose promotion time was not recorded

*Ruled*: for a document among the baselines, empty never means *not
promoted*, because such a document is promoted by definition.
`core/projection.py` and `store/file_store.py` follow the other five
readers, and the six example baselines pass `project`. *Ruled* as well,
on this record's draft: where the document names a writer that stamps every
promotion, the two readers that guard a reference keep their refusal (point
3), and the literal alternative is rejected, with its cost.

**What those two readers guard.** Neither one asks when a promotion
happened. Each asks whether a document is a reference at all:
- `project` asks it of a value whose place nobody knows (ADR 0034 §2: a
  projection to commit starts from a promotion);
- `read_baseline` asks it of a projected document found among the baselines,
  where a *served* projection (ADR 0038 §1), which is never of a promoted
  run, must not stand.

Both read `promoted_at` as that proof. The proof is wrong for one class of
document: one written before the field existed, which is a reference whose
time was never written.

**The writer separates the two, and both fields arrived together.**
`promoted_at` and `digline_version` both arrived with schema 10 (ADR 0014
§3). A document that names no `digline_version` was written before any
promotion was stamped, so its empty `promoted_at` is *not recorded*. A
document that names its writer was written by a digline that stamps every
promotion it makes (`cli/main.py:1401`, `cli/view.py:1856`).

1. **`project`** accepts a document whose `promoted_at` is empty and that
   names no `digline_version`, as a reference whose promotion time was not
   recorded. The projection carries no `promoted_at`, as the source did, and
   a date is never written in. It still refuses a document that carries
   recorded answers, as today.
2. **`read_baseline`** accepts a projected document with an empty
   `promoted_at` that names no writer, for the same reason. It still refuses
   one that carries answers.
3. **A writer that stamps, and no stamp: refused.** A document that names
   its writer and has an empty `promoted_at` is still refused by both, with
   a sentence that no longer says *not promoted*: *"This run carries no
   promotion: it was written by digline {version}, which stamps every
   promotion, so it is not the reference `promote_baseline` returned."* The
   refusal stays only where the place is unknown or the document is a
   projection, and only for a writer that stamps. For a document known to
   sit among the baselines, which is what the other five readers read,
   empty is never *not promoted*.

   *Rejected: the literal reading.* Both readers would drop `promoted_at`
   and keep only the check on answers. Then `project` would accept every
   run that kept no answers, and `read_baseline` would accept a served
   projection of such a run among the baselines. The guard of ADR 0034 §2
   and ADR 0038 §1 would be gone, not moved, and its test deleted rather
   than kept.
4. **The other five readers do not change.** They already say *not
   recorded*.

**For an old store.** A baseline from before schema 10 that a data owner
projects is accepted where 1.7 refused it, and its projected reference
reads, in `log`, *"…when it was approved was not recorded."* No document is
rewritten. The test that holds it: `project` on each of the six example
baselines without `promoted_at` succeeds, and on a run of this version
without a promotion it is refused with the sentence above.

### 2. A judge's counters: a zero declared beside a judgement given

*Ruled*: *declared zero* and *not recorded* are two states. *New*: how the
driver tells them apart, without a key.

The run already has the word for *not recorded*: `None` on
`every_call_seen` and `every_cost_known` (`CallTotals`, #563). The defect is
believing a zero the judge declares when digline knows the judge answered.
**In `judge_totals`, a judge that reports `calls == 0` while a judged check
holding it has a verdict that is not `error` in this run is read as not
recorded.** Its two markers are `None` and its figures are not added. A
verdict that a judge produced is a call that judge made, so its zero is
declared, not measured. A judge that made no call and has no such verdict
stays `NO_CALLS`, complete, as today.

- **For an old store:** nothing changes. A run already written keeps the
  line it was written with, and no migration writes a marker it did not
  measure (§5).
- **What a person sees on a new run:** `judge: not recorded`, today's
  sentence for a marker not recorded (`wire/run.py:126`), where the
  terminal printed nothing.
- **The schema:** none. The document already writes `null` for these.

### 3. The configuration: who reported it

*Ruled*: *not recorded* and *declared empty* are two states, and `sighting`
reads the writer before it answers `declared_nothing`. *New*: the field.

#### 3.1 `SystemConfig.reported`

A fifth field, written from schema 27 on both sides of every run:

| `reported` | meaning | written when |
|---|---|---|
| `"declared"` | the instrument declared its configuration, possibly empty | the target or judge has a `config` (`HasConfig`) |
| `"answer"` | the configuration arrived in the answer, from the measured application (ADR 0005 §8) | a target that reports it per call, as `HttpTarget` with `config_path` |
| `"nothing"` | the instrument declares nothing: it has no `config` | a plain function |
| `"no_instrument"` | judge side only: the suite holds no judged check | a suite with no judge |

**Absent is *not recorded***, and is what every document before 27 holds
(ADR 0014 §2). `{}` with `reported: "declared"` is *declared empty*. `{}`
with no `reported` is not recorded, whatever the writer.

#### 3.2 The readers

- **`config_deltas`** is unchanged for values. Rule 2 keeps reading a side
  with nothing as `unknown`, for every `reported` value but one. Two sides
  that both say `"declared"` and `{}` hold the same declared configuration,
  and nothing is said, as rule 1 does today.
- **`log`'s `_why_not`** reads as `config_deltas` does, as since 2026-10-29,
  and is unchanged.
- **`sighting`** reads `reported` where it is present, and the writer where
  it is not:
  - `"nothing"` or `"declared"` with `{}`: `declared_nothing`, *"declared no
    configuration"*;
  - `"no_instrument"`: a new row, *"no judge"* and *"nessun giudice"*;
  - absent, and the document names its writer: `declared_nothing`, as today.
    From schema 10 the writer recorded what the target declared;
  - absent, and no writer: **`not_recorded`**, *"not recorded: the document
    does not name its writer"*. This is the repair of ADR 0056 §2's second
    half. It is checked before `declared_nothing`, where today it is checked
    after. A document with no writer was written at schema 7, 8 or 9 (ADR
    0056 §2), and at 8 and 9 a configuration was recorded, so some of these
    `{}` were truly declared. The reading cannot tell them from a `{}` the
    step wrote. It says *not recorded* of both, which is less than is true of
    the first and never more than is true of either.

*Noted 2026-12-20, as built.* Two rows this list did not have.
- `"answer"` with `{}` reads *"no answering model was reported"*: the
  application was asked and no answer brought a configuration, which is not a
  declaration of none.
- A target that learns its configuration says so through a protocol of its own,
  `LearnsConfig`, whose `config_reviewed` is `None` where the target declares
  its configuration itself. An `HttpTarget` without `config_path` has a
  `config`, which is empty, so it is `"declared"`.

Both fields cross in `run_document`, and `reviewed` in `log --json`, as keys
added under `OUTPUT_VERSION` 9, which is not released: they are in its folded
base and not in `_ADDED` (§3.4).

#### 3.3 What an old store sees

A run of schema 7 migrated through `_add_configs` holds `{}` and no writer.
`log` read it as *"declared no configuration"*; it reads *"not recorded: the
document does not name its writer"*. A run of schema 10 to 26 with `{}`
reads as today. A run of 27 says which of the four, and a suite with no judge
reads *"no judge"* where it read *"declared no configuration"*.

#### 3.4 The journal and the contract

**The journal.** It writes a configuration with `config_to_dict`
(`core/run.py:3793`: *"the journal records the configuration a run declared
… with the document's own serializer"*, ADR 0017 §3). A new field there is a
new key in the journal, so `JOURNAL_VERSION` 4 → 5 with the train. A journal
of 4 left by a killed run is resumed by the release that wrote it, as the
journal rule has it.

**The contract.** `run_document` carries the configuration through its own
shape in `wire/`. Whether `reported` crosses there is decided by the code
against `contract_diff.py`. If it crosses, it is an added key under
`_ADDED`, folded by train 27's bump of `OUTPUT_VERSION` to 9 (ADR 0083 §9).
No key changes meaning: `log.spread.excluded` and `sighting`'s `absence`
keep their words, and `no_instrument` is a word added to a vocabulary, which
`docs/api.md` keeps outside the rule of 2026-10-12.

### 4. `unreviewed`, ADR 0030 §5.1

*Ruled*: it enters here or beside, with a dated note. *Derived*: its shape is
ADR 0030 §5.1's, a field of `SystemConfig`.

*Noted 2026-12-11.* The field was ruled on 2026-09-25, owed at
`SCHEMA_VERSION` 17. It was amended on 2026-09-27 to
*"owed at the next schema bump, with no number"*. Ten schema bumps passed
without it, 17 to 26: 0.21.0 carried 17, and 1.7.0 carried 26 (ADR 0080,
which does not name it). It rides 27 here, because its field and §3's sit
on the same type, under the same migration step and the same ritual, which
is the window §5.1 waited for.

**`SystemConfig.reviewed`**, a sixth field, target side, written from 27
where `reported` is `"answer"` and nowhere else:
- the sorted list of the keys the suite's `expect_config` declared, and that
  the reported configuration therefore agreed with (a disagreement is refused
  at run, as today, ADR 0030 §7);
- `[]` is **unreviewed**: the suite declared no `expect_config`, and every
  name in `values` came from the measured party;
- absent, where `reported` is `"answer"`, is not recorded: every document
  before 27.

**What a reader is told.** `log` and the report say *"reported by the
application, not reviewed"* beside the target's model where `reviewed` is
`[]`, and *"reported by the application; reviewed: provider, model"*
where it names keys. `compare` does not move: a review is not a parameter,
and ADR 0030 §5.1 refused to render it as a configuration delta.

*Noted 2026-12-20, as built.* Three things this section did not say.
- `reviewed` is absent too where no answer brought a configuration: no key
  agreed with anything, and no value in the run came from anybody.
- A resumed run holds the answers of every leg, and `expect_config` is outside
  `config_hash`, so it may change between two legs. The run writes the keys
  every leg declared. A leg that had no call left heard no configuration, and
  the run keeps the one the leg before it heard.
- In `log`, two spans part where the review changed. The spread does not: two
  runs that differ in their review alone measured one system, and parting them
  would drop every run of 26 from the first comparison after the upgrade.

**For an old store:** an `HttpTarget` run of 26 reads as today, with no
review sentence, because its review was not recorded. Nothing is written
into it.

The projection: `reviewed[]` holds the configuration's keys, which are
digline's words where `named` says so and tokens otherwise, as `values`'
keys are (ADR 0034 §17.2). `reported` is digline's vocabulary, class (a) of
`tests/test_projection_gate.py`.

### 5. Migration, under ADR 0056: the step `26 -> 27`

*Ruled*: it never invents a date or a declaration, and an old document stays
*not recorded*. *Derived*: what that leaves the step to do.

**The step writes the version and nothing else for this record.** Every key
this record adds is one whose absence means *not recorded* (§1 adds none,
§2 none, §3 and §4 one each), and *not recorded* is true of every document
before 27 by construction. A schema 26 document did not record who reported
its configuration, or whether it was reviewed. So the step is not a
transformation, and ADR 0056 holds of it without exception:
- §1, its domain, is empty;
- §2, no default whose content is not true of the document, is met by
  writing none;
- §3, totality, is met because every document is accepted unchanged but for
  its version.

Specifically, the step writes no `promoted_at`, no `reported`, no `reviewed`,
and no marker of a judge's line. `_add_configs` still writes `{}` at
`7 -> 8`. With §3.2 that `{}` is read as *not recorded* wherever no writer is
named, so ADR 0056 §2's reachable violation stops being read as a fact. It
stays declared there, because the step still writes it.

Other passengers of train 27 may give the step more to do. Their records say
what.

### 6. The size, in sessions

| part | sessions | needs the train |
|---|---|---|
| §1 `promoted_at`, with the six baselines' test | 1 | no |
| §2 the judge's counters | 1 | no |
| §3.2 `sighting`'s order, for documents without the field | ½ | no |
| §3.1–3.4 `reported`, the journal, the readers, the projection gate | 2 | yes |
| §4 `reviewed`, its two sentences, `en` and `it` | 1 | yes |
| the docs, `api.md` and `log.md` | ½ | with each part |

About six. §1, §2 and §3.2's order need no schema key and can land before
the train, in 1.8.0. §3.1, §3.4 and §4 ride train 27, in 1.9.0.

*Noted 2026-12-15, by Alessandro Prandini's ruling (P-1905), the paragraph
above kept as written.* **Train 27 does not leave with 1.9.0**, which moves
no schema. It leaves with the minor that carries it, and that minor has no
number yet ([ADR 0085](0085-schema-train-27.md), *Amended* 2026-12-15).

## Not decided here

- **A suite with no judge, in older documents.** A pre-27 judge side
  with `{}` and a writer reads *"declared no configuration"* also when the
  suite held no judge. A run of schema 25 or later records each verdict's
  type, so *no judged verdict* could be read as *no judge*. Not done here:
  it reads a field to infer another, and this record writes only what was
  recorded.
- **`artifacts: {}`**, the same shape with no rule 2 in any reader, which
  `_add_artifacts` writes and which no release can meet (ADR 0056 §2).
- **The hunt for further instances** of the shape. Its closing criterion,
  *can a reader tell the two states apart from the output alone?*, is not
  run here over the whole product.
- **A served projection of a run from before schema 10** placed among the
  baselines is accepted by §1.2. It needs a run that old, unpromoted, kept
  no answers, projected and copied by hand. It is declared, not guarded.
- **Repairing documents already written**: never. Every repair here is in
  the reading.

## Consequences

- The six example baselines can be projected, and a data owner with an
  early store can project theirs.
- `log` stops calling *declared* a configuration nobody recorded.
- A wrapped judge that spends and declares zero is seen as not recorded on
  every run, where it was invisible.
- An `HttpTarget` suite without `expect_config` is told so in every reading,
  which is what ADR 0030 §4 promised in September.

## Test plan

Each test fails on the code before it, the mutation named where it is not
the absence of the code.

- **`promoted_at`.**
  - `project` on each of the six example baselines without the field
    succeeds, and the projection has no `promoted_at`.
  - `project` on a run of this version, not promoted and without answers,
    is refused with the new sentence.
  - `read_baseline` accepts the projection of one of the six. Mutation: read
    the writer as always present, and the six are refused again.
- **The counters.** A wrapper with the three counters at zero around a judge
  that answers gives `None`, `None` and `judge: not recorded`. The same
  wrapper with no judged verdict gives `NO_CALLS`.
- **`sighting`.** A schema 7 document migrated gives `not_recorded`, a
  schema 10 to 26 `{}` gives `declared_nothing`, and the four values of
  `reported` give their rows, in `en` and `it`.
- **`reported` and `reviewed`.** Written and read back on both sides. Absent
  on a migrated 26. `reviewed` present only beside `"answer"`, and refused
  elsewhere by name. `[]` beside an `HttpTarget` with no `expect_config`.
- **The step.** A schema 26 document migrated to 27 is byte-identical but for
  its version, and `report`, `explain`, `compare` and `log` say the same of
  it. The control is a step that writes `reported: "declared"`: `log`
  changes its sentence.
- **The journal.** A journal of 4 is refused by the reader of 5, by name.
- **The projection gate** classifies `reported` and `reviewed[]`.
