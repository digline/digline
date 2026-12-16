# ADR 0089 — A target that declares it replays captured answers

- Status: proposed 2026-12-16, by the session that wrote it, at Alessandro
  Prandini's request (P-1920). **Not accepted**: nothing here is ruled, and no
  code follows it until he accepts it
- Shipped: unreleased
- Date: 2026-12-16
- Opens, if accepted: a member a target may declare, and a key on the run
  (§2), so `SCHEMA_VERSION` and an added key of `OUTPUT_VERSION`. Which schema
  train carries it is Alessandro's, as for the field of the reviewed round
  (ADR 0085, noted 2026-12-16)
- Amends, if accepted: [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §7 under one of the two answers in §4, and none under the other
- Assumes: [ADR 0014](0014-what-may-ride-a-schema-bump.md) §2, absent as *not
  recorded*; [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §6 and §7, the declared re-judge and its refusal at promotion;
  [ADR 0067](0067-calibrating-the-judge-against-a-person.md) §1 (d), a round
  on the reviewed answers; [ADR 0085](0085-schema-train-27.md), its note of
  2026-12-16, the field of that round and `compare`'s refusal of it, ruled
  *"not by deduction"*; [ADR 0006](0006-repeated-samples-and-the-noise-floor.md)
  §5, a movement judged against the reference's interval
- Touches, in `CLAUDE.md`'s *fixed* section: nothing
- Number: 0089. Swept with 0088, the same day and across the same places: the
  highest number taken was 0087, and 0088 is the record beside this one
- Owed: the three lines on digline.dev that every new record needs

**Asked of Alessandro, one line each:**

1. Whether a target may declare that it replays captured answers, in the form of §2.
2. The name of the key on the run, and the train that carries it.
3. Whether such a run may be promoted: the two answers of §4, neither chosen here.
4. Whether `compare` refuses such a run against a measured reference with 64, as it will refuse a round of `rejudge --reviewed`, or only says it.
5. Whether the three ways of not calling the system are one field or three. §5 argues for three facts and one reading.

**How to read the clauses.** *Measured* names the tree it was read on.
*Derived* follows a record it names. *Proposed* is this record's, and nothing
proposed is ruled. Every place cited was read on `main` at `dcf6167e`.

## Context

*Measured.* A target is whatever a suite names. Nothing stops it from
answering with something it did not ask the system for. `docs/calibration.md`
shows one that answers with a stored answer:

```python
def target(case: Case) -> Response:
    return Response(output=str(case.vars["answer"]), input=QUESTION)
```

A suite whose target reads captured answers back, from a file, a recording or
a case's variables, writes a run that is indistinguishable from a measurement
of the system. Its run declares no `rejudged_from`. Its configuration names a
target. `compare` reads it against the reference and says what moved. Nothing
in the document says the system was not asked. Someone who watches such a
suite cannot tell, from the document, that it does not ask the system. A drift
of the system it was set up to watch never reaches it.

digline cannot see this. A target that answers from a file looks, from
outside, like a fast and very stable system. Deducing it from a zero latency
or from identical samples would be the deduction the ruling on the reviewed
round refused (ADR 0085, noted 2026-12-16). So the target says it.

## Decision (proposed)

### 1. The target declares it, and the run records what was declared

*Proposed.* Only the target knows where its answers come from, so the
declaration is the target's. A run records what was declared, as it records a
configuration the target declares (`target_config`). digline does not check
it, and §6 says what follows from that.

### 2. The form

- **A target class** declares a class attribute,
  `answers: Literal["captured"]`. It is read with the members a target may
  declare, by `check_target` (`src/digline/run/driver.py`), which refuses a
  member of the wrong shape with `TargetShapeError`, exit 64, as it refuses a
  `preflight` that cannot be called.
- **A target function** in a `suite.py` is wrapped:
  `target = replays_captured(read_back)`. The wrapper sets the same attribute
  and changes nothing else.
- **A `suite.toml`** has no form for it, because its two target forms call a
  system: `http` and `provider`.
- **On the run**, `answers: "captured"`, present only where the target
  declared it. Absent is *not declared*, and on a document written before the
  key it is *not recorded* (ADR 0014 §2). A reader never reads an absent key
  as a measurement vouched for: absent says what it said before this record.

### 3. What each reading says

*Proposed.*

- **`compare`**: a sentence in the headline, *"This run's answers were
  captured earlier and read back by its target: it measures the checks and
  the judge, not the system"*. Whether it also refuses is decision 4: with
  64, as `compare` will refuse a round on the reviewed answers, and with a
  sentence that sends to `explain`. Until then, the exit code does not move.
- **`explain`**: the same fact first. Then the run read alone, as a partial
  measurement is read (ADR 0076 §3).
- **`report`**: the same sentence, at the head of the document, in every
  locale.
- **`--json`** of `compare`, `explain` and `run`: `answers`, an added key.
- **`run`**: the line it prints at the end says it, so the person who ran it
  reads it before any other command.

### 4. Promotion: the two answers

ADR 0015 §7 refuses every replay: *"A replay has zero target variance by
construction … A replay promoted as a reference is a noise floor measured
without the noise."* A run of a target that declares captured answers has the
same property: its answers are fixed.

- **A. Refused, as a replay.** `promote` refuses it, beside
  `ReplayedRunError`, with its own sentence.
  - ADR 0015 §7 holds as written, extended to a declared target.
  - A suite whose only target replays captured answers never has a
    reference. `compare` has nothing to read it against, and it is read alone
    with `explain`. It is then a suite for the judge and the checks, read
    round by round, which is what it measures.
  - Nothing new is needed in `compare`'s pairing.
- **B. Allowed, and the pairing narrowed.** `promote` accepts it, and the
  reference records `answers: "captured"`.
  - `compare` pairs such a run only with a reference of the same kind. Each
    pairing across kinds is refused with 64. A measured run against a
    captured reference would judge the system's wobble against an interval
    with none in it, which is the harm ADR 0015 §7 names.
  - Two captured runs compared read the judge's and the checks' drift. That
    is a real question, and B gives it a gate.
  - ADR 0015 §7 takes an amendment, and `compare` gains a refusal that
    changes an exit code.

### 5. Three ways of not calling the system: one field or three

*Measured and proposed.* Three ways exist or are ruled:

- **`rejudged_from`** (ADR 0015 §6): digline itself replayed a stored run's
  answers, and the key names that run. `promote` refuses it, and `compare`'s
  pairing and its re-judge sentences read the source by that key (P-1919).
- **The field of a round of `rejudge --reviewed`** (ADR 0067 §1 (d), ruled
  2026-12-16, ADR 0085): a re-judge that holds only the reviewed answers.
  **It is a re-judge too**, so such a run carries `rejudged_from` and this
  field, both.
- **`answers: "captured"`**, here: the target read answers back. It names no
  run, because none exists.

*Proposed:* **three facts, and one reading.**

- The facts carry different things:
  - a run key, without which the re-judge's source cannot be read;
  - a narrowing of a re-judge, which is present together with `rejudged_from`
    and not instead of it;
  - a declaration that names nothing.

  One field would be an enum whose members carry different payloads, and the
  reviewed round would need two of its values at once.
- The reading is one function in `digline.core`, `measured_the_system(run)`,
  false where any of the three is present. Every place that asks whether a
  run measured the system asks it there: `promote`, `compare`, `explain`, the
  report, `where`. So the question has one answer, and a fourth way, when
  there is one, is added in one place.

### 6. What a declaration cannot do

A target that replays captured answers and does not declare it writes a run
that reads as a measurement, as today. This record gives an honest target the
way to say it. It does not detect one that stays silent, and the docs that
present it say so where they present it.

## Consequences

- A suite that watches a system with a target that reads answers back says
  so in every reading, and its watcher can tell.
- `docs/calibration.md`'s example declares it, and its output gains the
  sentence.
- Under A, such a suite has no reference. Under B, `compare` gains a refusal
  across kinds.

## Alternatives considered

- **Detecting it.** From a zero latency, identical samples or answers equal
  to a recording. Refused: the ruling on the reviewed round builds on a
  field, *"not by deduction"*. And a fast, stable system is what every
  target wants to be.
- **A flag on the suite.** The suite is not what reads answers back, the
  target is, and `--target` can name another target for the same suite.
- **`rejudged_from` with an invented key.** It would name a run that does not
  exist, and every reader that follows the key would fail.
- **`Run.metadata`.** Governed as payload, so the fact would vanish at the
  boundary where it matters (ADR 0014 §3).
- **One field for all three ways.** §5.

## Test plan, if accepted

- A target class and a wrapped function that declare it: the run records
  `answers: "captured"`, and `compare`, `explain`, `report` and `--json` say
  the sentence.
- A member of the wrong shape: `TargetShapeError`, exit 64.
- Promotion under the answer chosen, with the refusal or the pairing tested
  from the CLI.
- `measured_the_system`: false for each of the three. A mutation of each
  branch turns a reading red.
- A run written before the key: read as before, with no sentence.
