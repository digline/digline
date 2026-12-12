# ADR 0086 — Checking a reference without its run

- Status: accepted 2026-12-12
- Shipped: unreleased
- Date: 2026-12-12
- Opens: a command, `digline reference`, and its `--json`, a new command's
  output under the contract's rule for a new command, so `OUTPUT_VERSION`
  stays 8 (§6). No method of the `ResultStore` protocol, no key of the run
  document, no entry in the layout of `.digline/<tenant>/`
- Answers: #1175, a reference that cannot be checked again once the run it
  was promoted from is gone from the store
- Assumes: fixed decisions 2 and 9; [ADR 0002](0002-three-worlds-and-where-the-data-lives.md)
  §8, the promotion's conditions; [ADR 0012](0012-the-reading.md) §8, a new
  command's output is not a bump; [ADR 0014](0014-what-may-ride-a-schema-bump.md)
  §4 and §5, a document from a newer digline and one that needs `migrate`;
  [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md) §5, a reference carries no answer;
  [ADR 0029](0029-the-artifact-that-must-not-drift.md), the pins;
  [ADR 0031](0031-the-reference-promote-replaces.md) §2, condition 8;
  [ADR 0034](0034-the-store-outside-and-the-reference-that-names-nothing.md)
  §4 and §5, what a projection carries; [ADR 0053](0053-promote-refuses-a-pin-nobody-named.md),
  condition 11; [ADR 0065](0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md) §1 and
  §2, exclusions and condition 13; [ADR 0067](0067-calibrating-the-judge-against-a-person.md)
  §6, condition 14
- Touches, in `CLAUDE.md`'s *fixed* section: nothing
- Number: 0086. Swept on 2026-12-12 across every ref this clone holds, every
  worktree of this repository, the open pull requests and `private/`: the
  highest number taken was 0085
- Owed: the three lines on digline.dev that every new record needs

**How to read the clauses.** *Ruled* is a direction Alessandro gave before
this record and is transcribed. *Derived* follows the code or a record it names
and is checked against it. *New* is decided here. Every place cited was read,
and every command quoted was run, on `main` at `332eca4e`.

## Context

`runs/` is ignored by git and `baselines/` is committed. In a fresh clone, and
on a CI runner, the reference is there and the run it was promoted from never
is. Measured in such a clone, holding `baselines/` and nothing else:

- `digline promote --check --run KEY --replacing KEY` exits 64 with
  `RunNotFoundError: run not found: …/runs/<suite>/<KEY>.json`. `check_promotion`
  (`host/promotion.py`) reads the run first, and the store's
  `_prepared_reference` reads it again: every condition is asked of the run.
- `digline compare`, with `--run latest` or a key, exits 64: there is no run to
  compare.
- `digline where --tenant T --suite S` exits 0 with *"Nothing recorded yet"* and
  *"this suite has never run"*. It reads the reference only beside a run, and
  says nothing of the one committed.
- `digline log` and the suite's page in `digline view` read the reference's
  document alone: its key, when it was measured and approved, what it recorded
  of the configurations. Neither holds it against the suite in force.

The only way to ask whether a committed reference still stands is to run the
suite and compare. With a threshold moved from 0.7 to 0.75 since the
promotion, `digline run` and then `digline compare --run latest` said:

    Nothing got worse compared with the reference. Every case could be judged. 1 case is suspended. The suite changed since the reference, so these numbers compare different rules.
      rules · threshold of llm_rubric 0.7 → 0.75 (stricter)

and exited 0, where a promotion under the same configuration is refused with
`ConfigMismatchError`. The answer is in the sentence and not in the code, and
it costs a call to the target per case and sample.

**Two questions, not one.** *Would this promotion be accepted?* is asked of a
run, and `promote --check` answers it. *Does this reference still stand for the
suite in force?* is asked of the reference. No command answers the second
without running the suite.

**What the document can answer** (derived). A reference is the run it was
promoted from, less two things: its recorded answers (ADR 0015 §5) and the
cases left out at promotion (ADR 0065 §1). It records those exclusions in
`excluded_at_promotion`, and the contradictions accepted at promotion in
`accepted_contradictions` (ADR 0067 §6), so nothing the conditions read is
lost. No condition of `refusals_for` (`store/promotion.py`) reads a recorded
answer, and neither do `unreconciled`, `scale_lost` or `cases_changed`, the
functions it leans on. So the conditions a promotion asks of a document give
the same answer asked of the reference as asked of its run.

**The protocol already reads it** (derived). `ResultStore.read_baseline(tenant,
suite)` (`store/protocol.py`) returns the reference without the run, after
refusing a tenant or a suite the document does not declare, and a projection
that is not a reference. Nothing in the store changes for this record.

## Decision

### 1. A command for the second question (ruled)

`digline reference --suite SUITE` reads the reference in force from its
document alone and holds it against the suite in force. It takes `--root`,
`--tenant`, `--env` and `--target` as `promote` takes them, and `--json`. It
reads no run, calls no target and writes nothing.

`promote --check` does not change. The alternative, `promote --check` falling
back to the reference's document when the run it names is not stored, was
rejected: it would answer the second question under the first's name, and its
exit 0 says *promote would write*, which a document that is not the run cannot
say.

### 2. What it asks, and the line each condition gets (ruled)

One line per condition, in this order, each beginning with one of four words:

| Word | What it says |
|---|---|
| `holds` | the condition was asked of the document and held |
| `does not hold` | the condition was asked and did not hold, followed by its sentence |
| `not asked` | the condition cannot be asked of the document, followed by why |
| `not applicable` | the condition is a relation with a run, and there is no run |

What is asked:

1. **`config_hash`**: the reference's against the one in force, computed as
   `promote` computes it, over the target's declared price.
2. **`cases`**: the cases the reference carries, with those left out at
   promotion, against the cases the suite declares now (condition 13).
3. **`pins`**: each file the suite declares not to change, its digest now
   against the digest the reference recorded, and the paths declared on each
   side.
4. **The conditions a promotion asks of a document today**: every other
   condition of `refusals_for`, asked with the reference's recorded exclusions
   and accepted contradictions.

What is not asked, always:

- **the cases' text**: a run document carries case ids, never their text, and
  `config_hash` never covers cases. `promote --check` does not ask it either;
- **whether the target answers as it did**: only a run asks the target;
- **the target's configuration**: the reference records it, and nothing here
  reads the target's again, as nothing in `promote` does.

What is not applicable, always: condition 8, a reference that moved since a
comparison (ADR 0031 §2); condition 11, a pin's movement accepted against the
reference (ADR 0053); condition 14, the stability of an accepted
contradiction across the suite's runs (ADR 0067 §6). Each is a relation
between a run and the reference, or between a run and the runs beside it.

**The sentence of a condition that does not hold is the sentence of the
corresponding promotion refusal** (ruled): `ConfigMismatchError`'s for
`config_hash`, `CasesChangedError`'s for `cases`, and for the fourth line the
sentence of each refusal `refusals_for` returns, every one of them and not
only the first. For `pins`, which has no refusal of its own outside condition
11, the sentence is condition 11's clause on a moved or a lost pin, without
the part about `--accepting-pin`, since nothing is being promoted (ruled).

**Every `does not hold` line ends with the next step** (ruled), as the `not
asked` line on the target already does:

- for `config_hash` and `cases`, measure again and promote: `digline run,
  then digline promote --run latest --replacing <KEY>`;
- for `pins`, a run and then the promotion that accepts the pin: `digline
  run, then digline promote --run latest --replacing <KEY> --accepting-pin
  <PATH>`, one `--accepting-pin` for each path the line names;
- for a condition of the fourth line, the step its refusal's sentence already
  gives. Every refusal `refusals_for` returns today ends with one, so nothing
  is added to them.

For example:

    does not hold · config_hash: run <KEY> was produced with config_hash <HASH>, the current configuration is <HASH>: promoting it would record scores obtained under a configuration other than the one in force. Measure again and promote: digline run, then digline promote --run latest --replacing <KEY>
    does not hold · pins: <PATH> declared not to change moved since baseline <KEY>. Run, then promote accepting the pin: digline run, then digline promote --run latest --replacing <KEY> --accepting-pin <PATH>

**What the pins line says where the plain sentence would say too much**
(new). A file the suite declares not to change now and the reference never
recorded has no digest to be held against, and moves nothing, as a pin with
no reference moves nothing in `compare` (ADR 0029): the `holds` line names how
many such files there are, `, <U> declared now that the reference does not
record, so not compared`. A suite and a reference that declare no such file
read `holds · pins: neither the suite nor the reference declares a file not to
change`. A reference that is redacted without being a projection carries no
digest either, and reads `not asked · pins: a redacted reference carries no
digest of a file`.

The text, on a reference that holds:

    tenant 'northwind' · support: reference <KEY>, read from its document alone: no run was read
    holds · config_hash: the reference was promoted under <HASH>, the configuration in force
    holds · cases: the suite declares the <N> case(s) the reference carries, <M> left out at promotion
    holds · pins: the <N> file(s) declared not to change have the digest the reference recorded
    holds · the conditions a promotion asks of a document today: none refuses it
    not asked · the cases' text: a run document carries case ids, never their text, and config_hash never covers cases
    not asked · whether the target answers as it did: only a run asks the target. digline run, then digline compare
    not asked · the target's configuration: the reference records it, and nothing here reads the target's again
    not applicable · a moved reference, a pin accepted against it, a contradiction's stability: each is a relation between a run and the reference
    asked <K> of <K+U>: what was not asked is listed above, and "holds" is said of none of it

`, <M> left out at promotion` is written only where `M` is not zero. In
English, as every line of `promote --check` is: the command prints to a
terminal and has no `--locale`.

### 3. A projected reference (ruled)

A projection carries its case ids as tokens, resolved only where the store is,
and carries no digest of a file (ADR 0034 §4, §5). On a projected reference
two lines change:

    not asked · cases: the reference's case ids are tokens, resolved only where the store is
    not asked · pins: a projection carries no digest of a file

`config_hash` is asked as on any reference. The fourth line asks the
conditions without the suite's declaration, as `refusals_for` asks them when
none is handed in, because the declaration's case ids are in clear and the
reference's are not.

### 4. The exit codes (ruled)

| Code | When |
|---|---|
| 0 | every condition asked holds |
| 1 | a condition asked does not hold |
| 64 | there is no reference, or its document cannot be read |

**0 is never a complete answer, and says so.** The three `not asked` lines are
there on every reference, so the 0 of this command means *what the document
can say holds* from its first release, and the last line says how much was
asked. In `--json`, `not_asked` is a list that is never empty.

The 64 carries `read_baseline`'s own refusal: a reference of an older schema
is refused with *"Run `digline migrate` to bring it up to date"*, one from a
newer digline with *"Upgrade digline to one that reads it"* (ADR 0014 §5). A
document from a newer digline that this one reads takes the warning on
standard error every other reader gives (ADR 0014 §4). With no reference, the
sentence is `need_baseline`'s, as `compare` gives it.

### 5. The effect on an upgrade (new)

The fourth line asks the conditions **of the digline that runs the command**,
not of the one that promoted the reference. A release that adds a condition
to `refusals_for`, or narrows one, can turn a reference promoted before it
from 0 to 1 without any change to the suite, the reference or the files.
That is the command working: the reference would not be promoted today. **The
changelog of such a release says it**, in the entry that adds the condition:
which condition, and that a reference promoted before the release may now
exit 1 under `digline reference`. `RELEASING.md` gains that line in its
checklist with the code of this record.

### 6. No store method, no schema key, no bump (ruled; derived)

The reference is read with `read_baseline`, which the protocol already has
(§ Context). The conditions are pure functions beside `refusals_for` in
`store/promotion.py`, and the comparison of the pins is a pure function in a
module of its own under `core/`, handed the digests the host reads from the
files. No document gains a key, so `SCHEMA_VERSION` stays 26.

`digline reference --json` is a new command's output. Under the contract's
rule for a new command (ADR 0012 §8, written in `wire/contract.py`'s record of
version 1), its arrival is not a bump: nothing a consumer parses today sees a
byte change. `OUTPUT_VERSION` stays 8, and `tools/contract_diff.py` between
the tree before and after shows the new shape and no change to an existing
one. Its keys: `output_version`, `tenant`, `suite`, `reference`, `projected`,
`every_asked_holds`, `asked` (each `{condition, holds, message}`),
`not_asked` and `not_applicable` (each `{condition, why}`).

**`every_asked_holds`, not `holds`** (ruled), in the style of
`every_call_seen` and `every_cost_known`. `not_asked` is never empty, so the
key at the top never says that the reference stands, and its name must not
let a program read it that way: it says that every condition asked held, and
no more. Inside `asked`, each entry's `holds` keeps its name, because there it
is about the one condition the entry names.

## Not decided here

- **Whether the action runs `digline reference` by default.** The command
  exits 1 on a reference that no longer stands, so a default run would turn a
  pipeline red that is green today; and §5 says it can do so on an upgrade
  alone.
- **The exit of `compare` when the suite changed since the reference.** It is
  0 today with *"The suite changed since the reference"* in the sentence. This
  record adds a command beside it and moves nothing of `compare`.
- **What `where` says in a clone with a reference and no run.** It says the
  suite has never run and does not name the reference. The change is to
  `host/where.py`, made beside this record or after it.
- **An MCP tool of the same name.** The MCP server has no `promote --check`
  either.

## Consequences

- A CI runner, or anybody with a fresh clone, can ask whether the committed
  reference still stands for the suite in force, without the run and without
  calling the target, and gets a code a pipeline can read.
- The answer is partial by construction, and says which parts it did not ask
  on every run. A 0 here is not the 0 of `promote --check`.
- A release that adds a promotion condition can move this command's code on
  an unchanged repository (§5).

## Test plan

- On a directory holding `baselines/` and no `runs/`: a reference that holds
  (0); a configuration moved (1, `ConfigMismatchError`'s sentence); a case
  added and a case removed (1, `CasesChangedError`'s); a case left out at
  promotion and still declared (0); a pinned file changed and a pin lost (1);
  a reference that fails a condition the document carries (1, every refusal
  named); a projected reference (cases and pins `not asked`); no reference,
  and a reference of an older schema (64).
- From the command line, in a `git init` directory where a run was promoted
  and `runs/` then removed: 0, 1 and 64, and `--json` read against the
  contract, `not_asked` non-empty on each.
- `promote --check` unchanged: its tests pass untouched.
- A mutation on every branch: each condition removed or inverted, a `not
  asked` line dropped, the projected branch taken on an unprojected reference,
  each exit code moved.
