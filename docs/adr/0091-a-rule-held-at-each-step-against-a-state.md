# ADR 0091 — A rule held at each step, against a state

- Status: accepted 2026-12-18, by Alessandro Prandini, with the decisions
  below (P-1955), in the pull request that builds them
- Shipped: unreleased
- Date: 2026-12-18
- Opens: a count and a flag in `compare --json`, as added keys under
  `OUTPUT_VERSION = 8` (§5). `SCHEMA_VERSION`, `JOURNAL_VERSION` and
  `OUTPUT_VERSION` do not move
- Assumes: [ADR 0001](0001-verdict-not-score.md) §1 (a check is a pure function
  of its inputs, with three outcomes);
  [ADR 0060](0060-the-steps-of-a-trajectory-live-recorded-and-collected.md) §1, §4, §5 (the
  steps, the checks on them, and the steps a run records)
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. Decision 1 holds: the
  check is callable on its own. Decision 3 is answered in §3
- Number: 0091. Swept on 2026-12-18 across every ref of this repository
  (`git log --all` on `docs/adr/0091*`, empty; the positive control,
  `docs/adr/0090*`, found `9cd59777`)
- Owed: the three lines on digline.dev that every new record needs

## Context

The checks on the steps name tools. `Before(first, then)` asks whether one
call came before another, and it passes where the earlier call no longer
counts: an authorisation granted, then expired, then used. Whether a step is
allowed there depends on a **state** that the earlier steps made, and no check
of digline's computes one. A suite could write its own, and each one had to
decide again what to do where the rule applied to nothing.

## Decisions

### 1. The check: `EachStep`

`EachStep(name, state, when, rule, must_apply=False)`. `state` is given the
steps before the one in hand and returns whatever the rule needs. `when` is
given a step and that state, and says whether the rule applies there. `rule`
is given the same two, and says whether the step keeps it.

`name` has no default. An identity reduces a function to its type, so two
rules under one name would be one check, and a rule rewritten under the same
name moves neither the identity nor the `config_hash`. The same is true of any
check a suite writes, whose code no digest reads. The name is how a suite says
the rule is another one.

It is written in Python only: a data file holds no function.

### 2. The state comes from the recorded steps

Code computes the state, from the steps before each step. The target does not
report it and a judge does not say it. A run records the steps and not a state
a target computed, so a state from the target is gone in a re-judge, and one
computed here is computed again.

For that to hold, the functions have to be given the same thing both times. A
target may report a call's arguments as a mapping and its result as anything;
a run records both as text. So the check reads the steps through the run
document's own reader and hands over a `Step`, whose `arguments` is the
decoded mapping and whose `result` is text. A key a target adds to a step and
a run does not record is not in it.

### 3. Where the rule applies to no step

The check passes, and its metadata says `steps_checked: 0`. It is `Before`'s
answer where `then` was never called, for the same reason: the check fails on
a step that breaks the rule, so it can fail, and here there was no such step
(fixed decision 3).

With `must_apply=True` the same case is a failure. It is for a suite whose
every case has to reach the step the rule is about.

A `when` or a `rule` that returns something other than a `bool` is an `error`.
A function that forgot its `return` gives `None`, and read as false that would
be a rule that never applies, and passes.

*Noted 2026-12-18 (P-1958), the section kept as written:* from schema 27 the
case where the rule applies to no step is an outcome of its own, and a pass
recorded with `steps_checked: 0` is read as it
([ADR 0092](0092-not-applicable-a-third-outcome.md) §9). `must_apply` does not
move.

### 4. One verdict per case

The verdict is one for the case, and it fails where one step broke the rule.
Its metadata holds `steps_checked`, `steps_not_applicable`, and, on a failure,
`first_failed_step`, the index of the first step that broke it. All three are
numbers and hold nothing of the steps. Over a case's samples the counts are
averaged, as every check's are; the index is kept only where the samples
agree, because the mean of two positions is a position nobody measured.

### 5. A rule that stops applying is said, and moves no exit code

A rule that applied in the reference and applies to no step in the run leaves
the check green, and the comparison reads `unchanged`. `compare` names each
such check in its sentence and on its row. In `--json` each row carries
`stopped_applying` and the headline carries `rules_stopped_applying`, the
count. The exit code does not move, unless `must_apply` has made the case a
failure, which is a regression like any other.

It is read from the two verdicts' `steps_checked`, and only where digline
wrote the metadata.

### 6. What waits for the next schema

- **A third outcome.** *The rule did not apply* is a pass with a count beside
  it here. An outcome of its own is a word that a reader of schema 26 refuses,
  so it is decided with the schema train
  ([ADR 0085](0085-schema-train-27.md)) and not here.
- **The type on the verdict.** `check_type` is a closed word, and a reader of
  26 refuses a run that holds one it does not know. An `EachStep` verdict
  records none until the schema moves, as `OneOf`'s did at 25
  ([ADR 0069](0069-an-expectation-per-case.md) §2, as amended 2026-12-06).

*Noted 2026-12-18 (P-1958), the two items kept as written:* both are decided by
[ADR 0092](0092-not-applicable-a-third-outcome.md), the first as
`not_applicable`, and ride schema train 27.

## Alternatives

- **A state the target reports.** Rejected: a re-judge loses it (§2).
- **One verdict per step.** Rejected for now: a case would hold a number of
  verdicts that changes with the path, and two runs would pair some of them
  and not others.
- **An error where the rule applies to nothing.** Rejected: an error exits 2
  and keeps the run from being promoted, for a case that did nothing wrong.

## Consequences

- A suite declares a rule on a state without writing a check.
- A green `EachStep` may have checked nothing. The metadata, the reason and
  the comparison say so; a reader of the status alone does not see it.
- `TRAJECTORY_CHECKS` holds seven checks: a reviewed answer that carries its
  steps is asked this one too, and a replay refuses it by name over a run that
  recorded no steps.

## Test plan

`tests/test_each_step.py`: the rule kept, broken, applied to no step, the same
under `must_apply`, a state that changes within the episode, and a re-judge
that gives the live run's verdict over arguments and a result the run records
as text. `tests/test_steps_page.py` runs the example on `docs/steps.md`.
