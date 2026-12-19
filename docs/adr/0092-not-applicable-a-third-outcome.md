# ADR 0092 — Not applicable, a third outcome

- Status: accepted 2026-12-18, by Alessandro Prandini, with the decisions
  listed below (P-1958), before its code. What this record adds to them is
  marked *decided here*. Ruled the same day (P-1959): decision 12, and
  accepted as written, §4, the aggregate's row of §7 and the two keys beside it
- Shipped: unreleased
- Date: 2026-12-18
- Opens: a word in `Status`, so `SCHEMA_VERSION`; two counts (§2, §4); and a
  change in what a count of passed checks holds, so `OUTPUT_VERSION` 8 → 9
  (§8). It rides schema train 27 ([ADR 0085](0085-schema-train-27.md), noted
  the same day for this record)
- Amends: [ADR 0001](0001-verdict-not-score.md) §1, by a dated note beside it:
  *this assertion does not apply to this case* becomes a state of the core.
  [ADR 0091](0091-a-rule-held-at-each-step-against-a-state.md) §3 and §6,
  which left the outcome to this record. When it is built,
  [ADR 0012](0012-the-reading.md) §3, whose fact list is closed, takes a dated
  note for the facts of §7
- Assumes: [ADR 0006](0006-repeated-samples-and-the-noise-floor.md) §5 and
  §12, the interval and the vote of a check's samples;
  [ADR 0049](0049-a-run-that-judged-nothing-does-not-pass.md) §3, a run that
  measured nothing is not green;
  [ADR 0069](0069-an-expectation-per-case.md) §2, a case asked no check;
  [ADR 0078](0078-the-aggregate-over-the-cases-both-runs-judged.md), an
  aggregate compared on the cases both runs judged
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. Decision 1 holds: the
  check returns the outcome itself, and is callable on its own. Decision 3 is
  answered in §3
- Number: 0092. Swept on 2026-12-18 across every ref of this repository
  (`git log --all` on `docs/adr/0092*`, empty; the positive control,
  `docs/adr/0091*`, found `35be832c`), its worktrees, and the one open pull
  request, which touches no record
- Owed: the three lines on digline.dev that every new record needs

**Ruled by Alessandro (P-1958), one line each:**

1. The word in `Status` is `not_applicable`. It has no score and a mandatory
   reason. Only the check, having read the steps, knows whether its rule
   applies.
2. In the counts and in a `PassRate` it is left out, with a count of its own
   beside `not_asked_excluded`.
3. An aggregate whose every case is not applicable is not applicable: named,
   exit 0. It is not an error. Under `must_apply` it is a failure.
4. A run in which no check applies, in any case, exits 2.
5. Of mixed samples, those where the rule applied are judged, and how many
   they are is said.
6. On a reviewed answer, a check that does not apply neither agrees with the
   person nor contradicts them.
7. The comparison, pair by pair, is §7's table. Becoming *not applicable*
   exits 0, except under `must_apply`.
8. `OUTPUT_VERSION` moves to 9 in the pull request of this outcome, not in the
   bump's.
9. `EachStep` keeps its signature, its identity and the `config_hash`. A pass
   recorded with `steps_checked: 0` is read as not applicable, and `migrate`
   rewrites no verdict.
10. `EachStep` records its `check_type` from here.
11. The other checks that pass having checked nothing stay off the train.
12. `pytest-digline` shows a verdict that is not applicable as a skipped test,
    with the reason. Under `must_apply` it is a failure.

## Context

`EachStep` holds a rule at each step the rule applies to. Where it applies to
none, the check passes and its metadata says `steps_checked: 0` (ADR 0091 §3).
So a green check can mean *every refund was authorised* or *nobody asked for a
refund*, and everything that counts greens counts both. A `PassRate` over ten
cases, nine of which never reached the rule, reads 0.9 and more on the strength
of nine cases it did not measure.

The word did not exist for a reason. ADR 0001 §1 gave a check three outcomes
and put *this assertion does not apply to this case* outside them, as a
decision of the driver, which chooses not to ask. That is right where the case
says so in advance, and ADR 0069 §2 does exactly that: a check that reads a key
the case does not declare is not asked. Here nothing says it in advance. The
answer is in the trajectory, the driver does not read trajectories, and the
check that does had no word to give it.

## Decisions

### 1. The word, and who may say it

`Status` gains **`not_applicable`**, beside `pass`, `fail` and `error`. A
verdict that holds it has no score and a reason, as an error has, and
`Verdict` refuses one with a score or without a reason. `Verdict.passed` is
false: the check did not pass, it did not apply.

**The check says it, and nothing else does.** Not the driver, not a judge and
not an adapter. `AssertionBase` gains a method that builds the verdict, beside
the one that builds an error, so a check a suite writes can return it too.
*Decided here.*

- **Not a way out of an error.** A check that could not read what it needs
  still errors. *Does not apply* is an answer: the check read everything and
  found nothing its rule is about.
- **ADR 0001's rule for `autoevals` holds.** A scorer whose `score` is `None`
  has skipped for a reason it does not give, and stays an `error`.

### 2. The counts, and an aggregate over it

A case whose check did not apply is left out of every aggregate over that
check, as one it was not asked is. The exclusion has a count of its own,
**`not_applicable_excluded`**, written beside `not_asked_excluded` and read
wherever the exclusions are. They are two facts: one is declared in the case
and known before the run, the other was found in the answer.

A `PassRate` counts a case that errored as not passed. It does not count this
one at all.

A case leaves the denominator when its check stops applying, so two runs can
count different cases. That is what ADR 0078 is for, and it needs nothing new:
the comparison is made on the cases both runs judged.

### 3. An aggregate nothing applied to, and `must_apply`

An aggregate every one of whose cases was not applicable is itself
**`not_applicable`**, with a reason that says so. It is named in every reading
and moves no exit code.

It is not the `error` an empty denominator gives today (ADR 0002 §10), because
nothing went wrong. *Decided here:* it is this outcome only where the
aggregate had no case to count, at least one was left out as not applicable,
and no other was left out because it could not be judged or has no label. With
one of those the answer is still owed, and the aggregate errors as today. A
case left out because the suite says so, suspended, a canary, a calibration
case, a reviewed answer, or not asked, does not change it.

`must_apply=True` stays where a suite says a rule has to be reached, and it
makes this a failure with no rule of its own: the check fails on each case, so
those cases are counted, as not passed, and there is something for the
aggregate to fail on. This is what keeps fixed decision 3: a suite that would
take *nothing applied* for a green has the parameter that turns it red, and
§5 holds without it.

### 4. The samples of one case

Where the rule applied in some of a case's samples and not in others, the
verdict is judged on those where it applied: the mean, the interval and the
agreement are theirs. The metadata says how many they were, beside `samples`,
and so does the reason.

*Decided here*, and all of it follows:

- **No sample applied:** the verdict is not applicable.
- **No sample applied and at least one errored:** the verdict is an error. The
  one that errored might have been the one the rule was about.
- **An errored sample among those that applied** counts against agreement, as
  today (ADR 0006 §12). One that did not apply does not count at all: it is not
  a vote.
- **Where they were is recorded**, as `not_applicable_at` on the `Score`,
  beside `errored_at` and for its reason (ADR 0080 §3). A score is put against
  its sample by knowing which samples the scores leave out, and there are now
  two ways to be left out.

### 5. A run in which nothing applied

It exits **2**. ADR 0049 §3 stands: a run that measured nothing is not green.
A run judged something when a case that counts holds a `pass` or a `fail`, and
this is neither, so `nothing_judged` is true of it with no change to its
definition. `promote` refuses it, under the condition that refuses any run
that judged nothing.

This outranks the 0 of §3 and of §7. A suite with one check and one case whose
rule stopped applying has an unchanged row and a run that measured nothing,
and it exits 2.

A run in which something was judged can be promoted with verdicts of this
outcome in it. They are then what the reference says.

### 6. A reviewed answer

A check that does not apply to a reviewed answer neither agrees with the
person's verdict nor contradicts it. `contradicted` leaves it out, as it
leaves an error out, and the agreement figures count it apart and not as
disagreement. So a person's *no* expected of a check that did not apply is not
met by it, and is not said to be.

### 7. The comparison

| Reference | Run | Reads | Exit |
|---|---|---|---|
| pass | not applicable | `unchanged`, and a sentence names the rule that stopped applying | 0 |
| fail | not applicable | `unchanged`, never `improved`, and the same sentence | 0 |
| not applicable | pass | `unchanged`, and a sentence names the rule that started applying | 0 |
| not applicable | fail | `regressed` | 1 |
| not applicable | not applicable | `unchanged`, no sentence | 0 |

Under `must_apply` the second column of the first two rows is a `fail`, and
they read as any two verdicts do.

- **`unchanged` beside a failure that is gone** is said on purpose. The check
  did not get better: the case stopped reaching it. The sentence says it, and
  it names the failure the reference held.
- **An `error` on either side** is `errored`, as today.
- **An aggregate's row** *(decided here)*. Not applicable on one side and a
  figure on the other is a count that moved from nothing, with no case judged
  in both, so it reads `not_compared`, by ADR 0078, and is named. No movement
  is hidden by that: each case that moved has its own row, by the table.
- **In `--json`**, `stopped_applying` and `rules_stopped_applying`
  (ADR 0091 §5) are read from the outcome, and gain their inverses,
  `started_applying` and `rules_started_applying`. *Decided here.*

### 8. What moves, and an old reader

- **`SCHEMA_VERSION` 27.** A reader of 26 refuses the document on its version,
  before it meets the word.
- **`OUTPUT_VERSION` 9**, and it moves in the pull request that writes this
  outcome, not in the one that bumps the schema (ADR 0085 §7, noted the same
  day). No key is renamed. What moves is what a count holds: a check that did
  not apply was among those that passed, and is now under a count of its own.
- **Every place that reads a verdict has to say what it does with a third
  answer.** Read at `04a20fd3`, `src/` asks in many places whether a status is
  `pass` and takes everything else for a failure, or asks for `fail` and takes
  everything else for a pass. The pull request enumerates them all, and a test
  fails on one added without an answer.
- **Under projection** the word is digline's, in clear.

### 9. `EachStep`, and the runs already written

The signature, the identity and the `config_hash` do not move: the check asks
the same question, and a suite keeps its reference.

**A pass recorded with `steps_checked: 0` is read as not applicable.** It says
what the rule found, in the same words, under the outcome that existed then.
It is read so only where digline wrote the metadata, as ADR 0091 §5 already
asks. A verdict over several samples is read so only where the rule applied in
none of them: the count is a mean, and a mean above zero does not say in which
samples it applied.

**`migrate` rewrites no verdict** (ADR 0055, ADR 0056). What a run recorded is
what it found, and the reading is the reader's.

*Noted 2026-12-19, as built.* The document is read into the new outcome once,
where it is parsed, so no reader after that knows the old form. `Verdict`
keeps that it was a pass in `recorded_pass`, and writing the verdict back
writes the pass.

**A `PassRate` over the check can change value**, with no change in the
system: cases it counted as passed are left out. The comparison with an older
reference is made on the cases both judged, read by the rule above. The
release notes say so, and say what to do where a threshold was set on the
older figure.

`EachStep` records **`check_type`** from here, as ADR 0091 §6 left to the
schema that can hold the word. A verdict written before records none, and none
is invented for it.

### 10. What `pytest-digline` shows

A row whose verdict in the run is not applicable is **`SKIPPED`, with the
verdict's reason**, whatever the reference held. It is not a `PASSED`, for the
reason the word exists: the rule was not met anywhere. An aggregate that is
not applicable has a row like any other, and is skipped too.

Under `must_apply` there is nothing to add. The check returns a `fail`, and
its row is read as any failure is.

**The session's status does not come from the rows.** ADR 0049 §7 stands: a
session does not end green where digline, for the same runs, does not exit 0.
So a run in which nothing applied (§5) shows every row skipped, and its
session ends `1`.

**A `pytest-digline` that does not know the word shows `PASSED`.** Read in its
source at `04a20fd3`: a row that neither got worse, nor errored, nor is
missing from the run passes. Its range, `digline<2`, admits the core that
writes the outcome, so the two can be installed together. The pull request
that writes the outcome changes the plugin too, and the plugin's release
follows the core's, with its floor raised to it.

## Not decided here

- **The other checks that pass having checked nothing.** `Before` passes where
  `then` was never called, and it has company. Each needs its own answer to
  *is this not applicable, or is it kept?*, and each would change what a
  released check says. They are listed in an issue and stay off the train.

## Alternatives considered

- **A pass with a count beside it**, which is what there is. It says the truth
  to whoever reads the metadata, and everything that counts passes does not.
- **`skipped`.** It says nobody asked. The check was asked and answered.
- **An error.** Rejected in ADR 0091 already: it exits 2 and blocks a
  promotion, for a case that did nothing wrong.
- **A run where nothing applied exits 0**, as an aggregate does. One aggregate
  that does not apply stands beside checks that did. A run where none did
  measured nothing.
- **`improved` from a failure to not applicable.** A case that stops reaching
  the rule would turn a red into good news.
- **Rewriting the old passes in `migrate`.** A migration that changes a
  verdict makes the reference say something nobody promoted.

## Consequences

- A green check on the steps means the rule was met somewhere.
- A figure over a rule that rarely applies is over fewer cases, and noisier.
  That is the figure it always was.
- A check a suite writes can say *does not apply*, and so can misuse it. The
  readings name every one, and a run of nothing else exits 2.

## Test plan

- `Verdict`: the word with a score refused, and without a reason refused.
- `EachStep` over a case it does not apply to, and the same under
  `must_apply`. Its identity and a suite's `config_hash` equal to the ones
  1.10 computes.
- Each aggregate over some, all and none; all but one that errored; a
  `PassRate` equal to one over a suite without the cases that do not apply.
- Samples that apply in some, in none, and in none beside an error; scores put
  against their samples.
- A run in which nothing applied: `run`, `compare`, `report` and `explain`
  exit 2, and `promote` refuses it. With a judged canary beside it, the same.
- A reviewed answer, a yes and a no, under a check that does not apply: no
  contradiction, and the agreement unchanged.
- Every row of §7's table, from the command line, with its exit code and its
  sentence in `en` and `it`.
- A document of 26 with a pass at `steps_checked: 0`: read as not applicable,
  and byte for byte the same verdict after `migrate`. The control: the same
  metadata on a verdict a suite's own check wrote, read as a pass.
- `pytest-digline`: a check that does not apply, and an aggregate, `SKIPPED`
  with the reason under `-rs`; the same check under `must_apply`, `FAILED`; a
  session in which nothing applied, every row skipped and the status `1`.
- The released 1.10 refuses a document of 27 on its version.
- One mutation each.
