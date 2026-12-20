# ADR 0089 — A target that declares it replays captured answers

- Status: accepted 2026-12-16, by Alessandro Prandini, with the decisions
  listed below (P-1921). Proposed the same day by the session that wrote it,
  at his request (P-1920), and accepted before any of it is built. No code
  follows it in the prompt that accepted it
- Shipped: unreleased
- Date: 2026-12-16
- Opens: a member a target may declare, and a key on the run (§2), so
  `SCHEMA_VERSION` and an added key of `OUTPUT_VERSION`. It rides schema
  train 27 ([ADR 0085](0085-schema-train-27.md), noted 2026-12-16 for this
  record), and it **changes an exit code**: `compare` across kinds exits 64
  (§4)
- Amends: [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §7, by a dated note beside it (§4). When it is built,
  [ADR 0002](0002-three-worlds-and-where-the-data-lives.md) §8, item 4,
  which collects ADR 0015 §7 and gives its reason, takes the note with the
  change that implements it, as its other entries did; and
  [ADR 0012](0012-the-reading.md) §3, whose fact list is closed, takes a
  dated note for the fact `explain` gains (§3)
- Assumes: [ADR 0014](0014-what-may-ride-a-schema-bump.md) §2, absent as *not
  recorded*; [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §6 and §7, the declared re-judge and its refusal at promotion;
  [ADR 0022](0022-the-declared-price.md) §3 to §5 and
  [ADR 0005](0005-the-configuration-of-the-system-under-test.md) §3: the
  declared price is the only part of a target in `config_hash`, and what a
  target declares is recorded beside the hash; [ADR 0024](0024-the-judge-as-an-instrument.md)
  §4, a calibration case's answer is written with the case;
  [ADR 0059](0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md)
  §1, a suite of reviewed answers and calibration cases may declare no
  target, and *"the run, the re-judge and the promotion treat it as any
  suite"*; [ADR 0067](0067-calibrating-the-judge-against-a-person.md) §1 (d),
  a round on the reviewed answers; [ADR 0085](0085-schema-train-27.md), its
  note of 2026-12-16, the field of that round and `compare`'s refusal of it,
  ruled *"not by deduction"*; [ADR 0006](0006-repeated-samples-and-the-noise-floor.md)
  §5, a movement judged against the reference's interval
- Touches, in `CLAUDE.md`'s *fixed* section: nothing
- Number: 0089. Swept with 0088, the same day and across the same places: the
  highest number taken was 0087, and 0088 is the record beside this one
- Owed: the three lines on digline.dev that every new record needs

**Ruled by Alessandro (P-1921), one line each:**

1. A target declares that it replays captured answers, and the run records
   it; the name and the form are §2's.
2. The key rides schema train 27 (ADR 0085).
3. Such a run may be promoted. Runs are compared only with a run of the same
   kind, and across kinds `compare` exits 64. ADR 0015 §7 takes a dated
   amendment.
4. Three facts, and one reading in `digline.core` that answers *did this run
   measure the system?*
5. A suite with no target, made of reviewed or captured answers alone, is the
   same fact, and the run says it the same way. Today's document already
   tells it apart, by §5, and the one reading comprises it.
6. The limit stays written: a target that replays and stays silent is
   invisible (§6).

**How to read the clauses.** *Measured* names the tree it was read on.
*Derived* follows a record it names. *Ruled* is Alessandro's, in P-1921.
Every place cited was read on `main` at `dcf6167e` for the proposal, and at
`1762a66e` for what P-1921 added.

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

## Decision

### 1. The target declares it, and the run records what was declared

*Ruled.* Only the target knows where its answers come from, so the
declaration is the target's. A run records what was declared, as it records a
configuration the target declares (`target_config`). digline does not check
it, and §6 says what follows from that.

### 2. The form

*Ruled*, as drafted.

- **A target class** declares a class attribute,
  `answers: Literal["captured"]`. It is read with the members a target may
  declare, by `check_target` (`src/digline/run/driver.py`), which refuses a
  member of the wrong shape with `TargetShapeError`, exit 64, as it refuses a
  `preflight` that cannot be called. Like `config`, `preflight`,
  `price_digest` and `artifacts`, it is asked for and never required.
- **A target function** in a `suite.py` is wrapped:
  `target = replays_captured(read_back)`. The wrapper sets the same attribute
  and changes nothing else.
- **A `suite.toml`** has no form for it, because its two target forms call a
  system: `http` and `provider`.
- **On the run**, `answers: "captured"`, present only where the target
  declared it. Absent is *not declared*, and on a document written before the
  key it is *not recorded* (ADR 0014 §2). A reader never reads an absent key
  as a measurement vouched for: absent says what it said before this record.
- **Beside `config_hash`, never in it.** The declared price is the only part
  of a target that enters the hash (ADR 0022 §3 to §5), and what a target
  declares is recorded beside it (ADR 0005 §3). Kinds are kept apart by §4's
  pairing, not by the hash.
- **A re-judge copies `answers` from the run it replays**, because its
  answers are that run's.
- **Under projection**, `captured` is digline's word, in clear.

### 3. What each reading says

*Ruled* with decisions 1 and 5. One sentence, whichever fact says it (§5):
*"This run asked the system nothing: every answer it judged was given before
the run. It measures the checks and the judge, not the system."*

- **`compare`**: the sentence in the headline. Across kinds it refuses, with
  64 and a sentence that sends to `explain` (§4).
- **`explain`**: the same fact first. Then the run read alone, as a partial
  measurement is read (ADR 0076 §3). It is a new fact in `explain`'s closed
  list, and ADR 0012 §3 takes a dated note when it is built. It passes that
  section's test: the report states it, and a reading that left it out would
  describe as a measurement of the system a run that asked the system
  nothing.
- **`report`**: the same sentence, at the head of the document, in every
  locale.
- **`--json`** of `compare`, `explain` and `run`: `answers`, an added key.
- **`run`**: the line it prints at the end says it, so the person who ran it
  reads it before any other command.

### 4. Promotion, and a pairing by kind

*Ruled*: the second of the two answers the draft set out. The first, a
refusal as a replay, is in *Alternatives considered*.

- **`promote` accepts such a run**, and the reference records
  `answers: "captured"` as the run did.
- **A run's kind** is where its answers came from: **the system**, or
  **before the run**. A run's answers came before the run where it records
  `answers: "captured"`, or where no case of it asked the target (§5). Every
  other run's answers came from the system, a re-judge of such a run
  included: its answers are the system's, judged again (ADR 0015 §6).
- **`compare` pairs a run only with a reference of the same kind.** Across
  kinds it exits **64**, with a sentence that says which side asked the
  system and which did not, and sends to `explain`. A run that asked the
  system against a reference that did not would judge the system's wobble
  against an interval with none in it, which is the harm ADR 0015 §7 names,
  and the other way round it would read the system's whole range as a
  movement.
- **Two runs of the second kind compared** read the judge's and the checks'
  drift, which is what they measure, and the gate is theirs.
- **A round of `rejudge --reviewed`** stays refused against the reference,
  with 64, by the ruling of 2026-12-16 (ADR 0085): it is a re-judge, which
  promotion refuses, and its refusal does not wait on its kind.
- **ADR 0015 §7 takes a dated note**: its refusal is of a run that declares
  `rejudged_from`, and it is not extended to a run whose answers were given
  before it. Such a run has zero target variance too, and its harm is kept
  out by the pairing, not by the refusal. `ReplayedRunError` does not move.
- **The exit code moves.** Before the train, `compare` across kinds exits on
  the verdicts, as today. With the key it exits 64. The release that carries
  it says so.

### 5. Three facts, one reading, and the suite with no target

*Ruled*: **three facts, and one reading.**

- **`rejudged_from`** (ADR 0015 §6): digline replayed a stored run's answers,
  and the key names that run.
- **The field of a round of `rejudge --reviewed`** (ADR 0067 §1 (d), ADR
  0085, noted 2026-12-16): a re-judge that holds only the reviewed answers.
  It is a re-judge too, so such a run carries `rejudged_from` and this
  field, both.
- **`answers: "captured"`**, here: the target read answers back. It names no
  run, because none exists.

The facts carry different things: a run key, without which the re-judge's
source cannot be read; a narrowing of a re-judge, present together with
`rejudged_from` and not instead of it; a declaration that names nothing. One
field would be an enum whose members carry different payloads, and the
reviewed round would need two of its values at once.

*Noted 2026-12-18 (P-1958):* the reviewed round's field is
`rejudged_only: "reviewed"`, by ADR 0067 §1 (d) as amended that day.

**The suite with no target** (decision 5). *Measured* at `1762a66e`: a suite
may declare no target only where every case is a reviewed answer or a
calibration case (ADR 0059 §1; `no_target`, `src/digline/host/unasked.py`),
because the run never calls the target for either. Each such case is written
on the run with a key of its kind: `calibration` since schema 12 and
`reviewed` since schema 23 (`case_to_dict`, `src/digline/core/run.py`),
absent on every other case. So **a run every case of which carries one of the
two keys asked the system nothing**, and today's document says so, case by
case. Before schema 12 neither kind of case existed, so an older document
holds none. This is read from a key each case carries, not deduced: no new key
is written for it. It is the same fact as a declared `answers`, and every
reading says it with the same sentence (§3), from the same function.

**The reading** is one function in `digline.core`,
`measured_the_system(run)`. It answers whether the run asked the system for
the answers it judged, and names the facts that say it did not: a re-judge
(`rejudged_from`), a reviewed round (its field), answers given before the run
(`answers`, or no case that asked the target). Every place that asks the
question asks it there: `promote`, `compare` and its pairing, `explain`, the
report, `where`. So the question has one answer, and a fourth way, when there
is one, is added in one place.

- A suite that mixes reviewed answers or calibration cases with cases its
  target answers measured the system, on those cases. Its reviewed and
  calibration cases are read case by case, as today, and the reading says
  nothing new of it.
- ADR 0059 §1 holds: such a suite is run, re-judged and promoted as any
  suite, and its runs and its reference are of one kind, so they pair.

### 6. What a declaration cannot do

*Ruled* (decision 6). A target that replays captured answers and does not
declare it writes a run that reads as a measurement, as today. This record
gives an honest target the way to say it. It does not detect one that stays
silent, and the docs that present it say so where they present it.

### 7. As built (2026-12-20, P-1976)

*Noted with the code that implements this record, on schema train 27.* What the
text above left open, and one thing it did not see:

- **The wrapper takes a function.** Given an object with members of its own it
  would hide its `config` and its `preflight`, so `replays_captured` refuses one
  with `TargetShapeError` and says to declare the attribute on the class.
- **`measured_the_system(run)`** returns a value, true or false, whose `facts`
  name what says *no*: `rejudged`, `reviewed_round`, `captured`,
  `no_case_asked`. Its `answers_from` is the kind. §4 makes a re-judge of a
  measured run one of the system's kind, so the kind is not the answer, and both
  are there.
- **`unpairable(run, reference)`** decides the two refusals of `compare`, and
  `compare()` itself raises `UnpairableRunError`. So `digline-mcp` and
  `pytest-digline` refuse without a change of their own. Promotion calls
  `compare()` to read the pins of the reference it replaces, and passes
  `across_kinds=True`: a reference is replaced by a run of the other kind as by
  any.
- **Read alone** where the two are not paired: `explain`, `report` and the
  comparison page of `view`, each with the reason where a reference would have
  been named. `where` gives no compared exit code and says the same sentence.
- **`explain`'s fact** is the tally `given_before`.
- **A run with no case** is not said to have asked nothing: nothing was judged,
  which its exit code already says.
- **A round of `rejudge --reviewed` written before schema 27** carries no
  `rejudged_only`. None of its cases asked the target, so `compare` refuses it
  for its kind against a measured reference, where 1.10.1 gave a verdict.
  `explain` exits on it as before.
- **What is still open.** A run interrupted under one target and resumed under
  another records the second's declaration, whatever the first's was. The
  journal's header records the target's configuration, which a resume is refused
  over where it moved, and not its `answers`: two targets that differ in the
  declaration alone are not told apart.

## Consequences

- A suite that watches a system with a target that reads answers back says
  so in every reading, and its watcher can tell.
- A suite with no target says the same, from what its cases already record.
- `docs/calibration.md`'s example declares it, and its output gains the
  sentence.
- Such a suite can hold a reference, and `compare` gains a refusal across
  kinds, which moves an exit code.
- ADR 0015 §7 takes a note, and ADR 0002 §8 and ADR 0012 §3 one each when it
  is built.

## Alternatives considered

- **Refused at promotion, as a replay.** The first of the draft's two
  answers. ADR 0015 §7 would hold as written, extended to a declared target,
  and a suite whose only target replays would never have a reference.
  Not chosen (P-1921): the drift of the judge and the checks is a real
  question, and the pairing by kind gives it a gate.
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
- **`answers: "captured"` written on a run of a suite with no target too.**
  The cases already say it, so a second key could disagree with them, and a
  document written before the key would still need the reading from the
  cases.

## Test plan

- A target class and a wrapped function that declare it: the run records
  `answers: "captured"`, and `compare`, `explain`, `report` and `--json` say
  the sentence.
- A suite with no target, of reviewed answers and calibration cases: the
  same sentence, from the cases, with no `answers` key; and a mixed suite,
  without it.
- A member of the wrong shape: `TargetShapeError`, exit 64.
- Promotion of each kind accepted. `compare` across kinds exits 64, from the
  CLI, both ways; within a kind it exits on the verdicts. A re-judge of a
  measured run still pairs with a measured reference.
- `measured_the_system`: false for each of the three facts and for a run of
  a suite with no target. A mutation of each branch turns a reading red.
- A run written before the key: read as before, with no sentence.
