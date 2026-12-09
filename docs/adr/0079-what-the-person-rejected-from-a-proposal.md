# ADR 0079 — What the person rejected from a proposal: a file beside the suite, read by `suggest`

- Status: accepted 2026-12-09, by Alessandro Prandini (P-1828), from the
  draft the session that wrote it put in its report on P-1826. Built in the
  same pull request
- Shipped: unreleased
- Date: 2026-12-09
- Opens: one file `digline suggest` reads, `suite.rejected.toml`, beside the
  suite or beside the proposal where no suite exists yet, and one comment on
  each check of a proposal. No `SCHEMA_VERSION`, no `OUTPUT_VERSION`, no key
  in the MCP server's `suggest`, and no entry in the layout of
  `.digline/<tenant>/`
- Amends, by a dated note beside the place it amends, the text kept as
  written: [ADR 0063](0063-suggest-a-first-suite-proposed-and-never-marked.md),
  *Not decided here*, *"A memory of what the person accepted and rejected"*
- Leaves as written: ADR 0063 §3, no command of digline reads the proposal
  and `suggest` writes nothing but it; ADR 0063 §5, where the proposal is
  written; ADR 0063 §6, what the streams carry
- Assumes: fixed decisions 2, 3 and 9; [ADR 0023](0023-capture.md) §8, the
  regime a capture declares
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. The file sits beside the
  suite, as `suite.proposed.toml` does, and not in `.digline/<tenant>/`

## Context

`digline suggest` proposes again every check the suite does not hold by name.
A check the person read in a proposal and refused comes back in the next one,
and in every one after it, and nothing records why it was refused. What the
person accepted is already readable: it is in the suite, and `suggest` skips a
check the suite declares under the same name.

ADR 0063 left the rest open, in its *Not decided here*: *"A memory of what the
person accepted and rejected. A file on the model of the register (ADR 0021),
in a record of its own: it adds an entry to the layout, which is fixed decision
2."* The sentence assumed the memory would live in the store. It need not: the
proposal itself is written beside the suite, and the record of what was
refused from it can be too.

*Measured at `dc6116af`, by session B for P-1826:* none of the thirteen
example suites declares a `[capture]`, so `suggest` refuses each of them as
they stand; the only proposals in the repository are the two fixtures of
`tests/fixtures/suggest`, made from three synthetic recordings. What this
record rules is therefore built and tested on those, not observed in use.

## Decision

1. **`suite.rejected.toml`, beside the suite**, or beside the proposal where
   no suite exists yet: the directory `suite.proposed.toml` is written to.
   **Written by the person, never by digline.** ADR 0063 §3 stands: `suggest`
   writes nothing but its proposal, and no command of digline reads the
   proposal. The memo is committed with the suite; what it holds is the
   person's, as the suite's lines are.

2. **Its form.** A top-level `suite`, the name of the suite it is for, and one
   `[[rejected]]` table per rejected check, with five keys, each a string and
   none empty: `type`, `name`, `params_digest`, `reason` and `by`. `type` is
   the check's TOML type, `name` its name as standard error numbers it,
   `params_digest` the digest the proposal wrote beside it. Nothing else is
   read, and any other key is refused by name.

3. **The digest, on every check of every proposal.** Each check carries one
   comment line, `# params_digest = "<16 hexadecimal characters>"`: the
   SHA-256 of the check's type and parameters in their canonical form, the
   form a baseline fingerprints an assertion by. It is computed from what the
   rules proposed, **before an assistant writes into it**, so the same
   recordings and runs give the same digest, with or without `--assist`. A
   limit read from new runs gives a new one.

4. **What `suggest` does with it.** A check whose `type`, `name` and
   `params_digest` match an entry is **not proposed**, and is not given to the
   assistant either. A check whose `type` and `name` match an entry no check
   matched whole is **proposed, and marked** in the file as rejected before
   with other parameters, its reason left in the memo. An entry no check
   matches, whole or by name, is counted and never deleted.

5. **What it says.** Where a memo is there, one line on standard error counts
   the three: the checks not proposed, the checks proposed again and marked,
   and the entries that matched nothing. Digline's words and counts alone:
   **the reason is never quoted**, on either stream or in the proposal. It is
   the person's text, and under a `"public"` capture it may be what the file
   of proposal is held not to quote (ADR 0063 §6). Without a memo, nothing
   standard error says changes.

6. **A malformed memo is refused by name, and no proposal is written.** Not
   TOML, a key missing or unknown, a value that is not a string, a digest that
   is not sixteen hexadecimal characters, the same entry twice, a memo for
   another suite, and **an empty `reason`**: a rejection with no reason is the
   memory this record exists to keep. The refusal names the file, the entry
   by its number and the key, never a value.

7. **The MCP server's `suggest`** reads the same memo and returns the checks
   it leaves. The three counts are standard error's alone: the output's
   contract has no key for them, and one is asked of the train that moves
   `OUTPUT_VERSION` keys when a program needs them.

## Consequences

A person who refused a check is not asked again, and the next person reads
why in the memo, beside the suite, in the same commit history. A check whose
limits moved comes back once, marked, so the change is the person's to read.
The proposal grows by one comment line per check.

## Alternatives considered

- **In `.digline/<tenant>/`**, on the register's model, as ADR 0063 assumed.
  It adds an entry to the layout, fixed decision 2, and a file behind
  `ResultStore` for something the person writes by hand. The suite's
  directory holds it with no amendment.
- **Matching by name alone.** A check whose limits moved would be dropped in
  silence, and two checks that share a name, two `before` checks, would be
  one rejection.
- **A command that writes the memo.** It would be a write of digline's
  carrying the person's reason; ADR 0063 §3 keeps `suggest` to one file.

## Not decided here

- **The person's corrections given to the assistant as examples**, the other
  reading of the design: a cost in tokens on every `--assist`, in a record of
  its own.
- **A command that writes the memo.**
- **The rubric's noise and its agreement with the person before adoption**,
  each in a record of its own.

## Test plan

- A rejected check is not proposed, and the line on standard error counts it.
- The same check with a changed limit is proposed and marked in the file.
- A memo with an empty `reason` is refused, and no proposal is written.
- Under `"public"`, the reason reaches neither stream nor the proposal.
- **Mutation:** matching by name alone turns red the test where the
  parameters changed.
- Without a memo, standard error is byte for byte what it was (the fixtures
  in `tests/fixtures/suggest`), and the file differs by one digest line per
  check.
