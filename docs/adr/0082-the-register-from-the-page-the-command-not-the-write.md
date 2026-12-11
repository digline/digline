# ADR 0082 — The register from the page: the command, not the write

- Status: accepted 2026-12-10, by Alessandro Prandini (P-1844), from the
  draft the session that wrote it put in its report on P-1843, which weighed
  three options: a `/register` route under `--allow-promote`, a flag of its
  own, and the command shown and not run. The third was chosen
- Shipped: 1.7.0
- Date: 2026-12-10
- Opens: a block on the comparison page against the reference, and nothing
  else of the page. No option, no route, no key, no `SCHEMA_VERSION` and no
  `OUTPUT_VERSION`. No entry in the layout of `.digline/<tenant>/`
- Corrects: `digline register`, which recorded a disposition about a partial
  measurement that `compare` refuses
- Leaves as written: [ADR 0021](0021-the-register.md), the register, its
  command, its entry and its commit;
  [ADR 0032](0032-the-second-path-to-an-absent-tool.md) and
  [ADR 0033](0033-the-server-that-promotes-for-one-browser.md), the flags of
  the page and the launch key; [ADR 0076](0076-a-partial-measurement.md),
  whose refusal by `compare` this record extends to `register`
- Assumes: [ADR 0021](0021-the-register.md) §1–§4 (a disposition is a
  person's, a command of its own, absent from the MCP, no reason field, the
  commit the person's); [ADR 0061](0061-a-local-page-whose-views-other-packages-may-extend.md)
  §2 (the command under each button); [ADR 0076](0076-a-partial-measurement.md)
  §3 (a partial measurement is refused by `compare`)

## Context

`digline view` offers every write a person makes about a suite except one:
promotion under `--allow-promote`, the recorder and the review under
`--allow-record`, a partial measurement under `--allow-run`. `digline
register` has no place on the page, and a person reading a comparison there
must already know the verb to record what they decided.

The register is not like the other writes. A line is worth nothing until a
person commits it (ADR 0021 §4), and the reason for the disposition is not a
field: it is the message of that commit (§3). The page can write a file. It
cannot commit, and it has nowhere to put the reason.

Measured on `c25c648f`: `digline register` recorded a disposition about a
partial measurement at exit 0, and wrote the line, while `compare` refused the
same run at 64. `host.register.record` called `compare()` directly, and only
`cmd_compare` called `refuse_partial`. No release carried it: the partial
measurement is new in 1.7.0, and `v1.6.1` does not contain it.

## Decision

### 1. The comparison page shows the command, and writes nothing

The page that holds a run against the reference in force, `compare_page`,
carries a block beside the navigation bar, outside the document. It holds one
command per disposition, in the order the CLI declares them:

    digline register --suite S --run KEY --disposition accepted
    digline register --suite S --run KEY --disposition rejected
    digline register --suite S --run KEY --disposition unsure

None is marked chosen, and there is no form, no input and no button. Above
them is the sentence the CLI prints: the line is committed by the person, and
the reason belongs in that commit's message. The commands name the suite file
the server was started with and its `--root`, so they write to the store the
page reads.

There is no route, no flag and no key. A POST to `/register` gets the 404 any
unknown path gets, on every server.

*Noted 2026-12-11, by the maintainer's ruling.* The block moved: it follows
the verdict, the document's answer section, and is no longer beside the
navigation bar. Under the bar it was the first thing a reader met, before
the answer it records a decision about, and a first reading took it for a
step owed. It opens with one line saying it is optional, the verdict standing
without it, and links to [`register.md`](../register.md#from-the-page). It
is still outside the document's content: removing the bar and the block
leaves `render_html`'s document byte for byte, and the test now holds that
the block begins where the answer section ends. Nothing else in this section
moved.

### 2. Where it never appears

Not on the page of a run read alone: before the first reference, or a partial
measurement. Not on a diff between two runs. Not on the list of runs or a
tenant's pages. Each is a place where `register` would be refused, or would
record a verdict nobody saw: the entry records the comparison against the
reference in force, and that is the one page that shows it.

### 3. Register refuses a partial measurement

`host.register.record` calls `refuse_partial` on the run and on the reference,
before anything is written, at 64, in `compare`'s sentence. A disposition is
about the verdict `compare` gives, and `compare` gives none for a partial
measurement.

### 4. What is unchanged

ADR 0021 §2 stands: a person, the CLI, a file under the tenant, a commit. The
Claude Code plugin's hook already asks before `digline register`, under every
spelling it reads. The MCP server still has no writer, and its import graph
now says so for the register too.

## What it does not do

- It does not write the register, and it does not commit.
- It does not choose a disposition, or suggest one.
- It does not run the command. The person runs it in the terminal where the
  commit is made.
- It is not offered to an agent: the MCP server has no tool for it, and an
  agent that copies the command meets the hook.

## Consequences

- A person reading a verdict sees the gesture that records it, without being
  taught the verb, and its whole cost: a command, then a commit with a reason.
- `--allow-promote` keeps meaning what the hook says it means.
- It is one step more than a button, taken where the commit is made anyway.
- The byte-for-byte test of `compare_page` removes the block by its name, as
  it removes the bar.
- A partial measurement now has the same answer from `compare` and from
  `register`.

## Alternatives considered

**`/register` under `--allow-promote`.** Rejected: accepting a change and
approving a new reference are different decisions that ADR 0021 §2 keeps
apart, and one flag for both would make the hook's reason for the flag false.

**A flag of its own, `--allow-register`.** Rejected: a fourth flag, a route,
a hook rule and a launch key for a line the page cannot commit and a reason
it cannot hold. It would also need the reference the page was drawn against
in the form, as promotion has `replacing` (ADR 0031), because the reference
can move between drawing the page and the press.

**A reason field on the page.** Rejected by ADR 0021 §3: a note field is where
payload is written.

## Test plan

- The block holds one command per disposition, in `DISPOSITIONS`' order, and
  no form, input, button, `selected` or `checked`.
- Each command, read by digline's own parser, is `register` with the page's
  suite and run and that disposition; served, the suite is the file the server
  was started with and the run the one on the page.
- Removing the bar and the block leaves `render_html`'s document byte for
  byte. *Since 2026-12-11*, the block begins where the answer section ends.
- A run before the first reference, a diff, a partial measurement and the list
  of runs carry no `digline register`.
- `POST /register` is a 404 on the default server and on the servers under
  `--allow-promote` and `--allow-record`, the session's cookie included, and
  the register is unchanged.
- `digline register` on a partial measurement exits 64 in `compare`'s
  sentence and leaves the register unchanged; on a run of the suite it still
  writes one line. Mutation: remove the call to `refuse_partial` and the test
  goes red.
- The MCP server's import graph has no `digline.host.register`, and no
  `record` or `entry_for` from `digline.host`. Mutation: import one and the
  test goes red.
- The block in English and in Italian.

## Not decided here

- The median over N runs, which waits for two rounds made by hand.
- Whether the page should say "commit it" after a promotion, which today it
  does not.
