# ADR 0081 — Launch, and a proposal's numbers changed, from the page

- Status: accepted 2026-12-09, by Alessandro Prandini (P-1835), from the
  draft the session that wrote it put in its report on P-1834, with the
  decisions taken before it: the bench stays `digline view`, under no new
  name, and the launch lives inside it behind an explicit flag, as
  `--allow-promote` does. Accepted before any of it is built, in two parts
  that build at two different times: **Part A builds once ADR 0076 is on
  `main`; Part B after schema train 27, which carries its key,
  `partial.proposal`**
- Shipped: 1.7.0 — Part A, `view --allow-run`, `/run` and `count_refusal`.
  Part B, a proposal's numbers changed from the page and its checks
  measured, ships in 1.11.0, with schema train 27, which carries its key,
  `partial.proposal`
- Noted: 2026-12-20 (P-1977), the line above kept as written. **Part B is
  built for schema 27**, which no release carries yet; *As built*, below, says
  what it decided that this record left open
- Date: 2026-12-09
- Opens: one option on `digline view`, `--allow-run`, and one route of the
  page, `/run`, which exists only under it. Part A: no `SCHEMA_VERSION`, no
  `OUTPUT_VERSION` and no key of its own; the run it launches carries ADR
  0076's `partial`. Part B: one key, `partial.proposal`, asked of schema
  train 27. No entry in the layout of `.digline/<tenant>/`
- Amends, by a dated note beside the place it amends, the text kept as
  written: [ADR 0061](0061-a-local-page-whose-views-other-packages-may-extend.md)
  §2, the page's writes, and §3, *"No route of the page runs a suite"*;
  [ADR 0063](0063-suggest-a-first-suite-proposed-and-never-marked.md) §3,
  *"No command of digline reads that file"*, and §5, *"No third write at the
  page"*
- Depends on: [ADR 0076](0076-a-partial-measurement.md), built: `run --case
  ID… --samples N` and the `partial` key. Part A launches nothing else
- Leaves as written: [ADR 0032](0032-the-second-path-to-an-absent-tool.md)
  and [ADR 0033](0033-the-server-that-promotes-for-one-browser.md), the
  launch key and the promotion it guards; [ADR 0064](0064-a-runs-cost-estimated-before-and-capped-during.md),
  the estimate and the ceiling; [ADR 0079](0079-what-the-person-rejected-from-a-proposal.md),
  the memo of what the person rejected
- Assumes: fixed decisions 3, 4 and 9
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. The route writes a run
  into `runs/`, as `digline run` does, and Part B writes one file beside the
  suite that already exists there

## Context

The bench's second piece asks for the loop *change, try, look* without
leaving the page. Today the page writes the promotion, under `--allow-promote`
(ADR 0032, ADR 0033), and, under `--allow-record`, the recorder's switch, the
import of a recorded case and the review of one answer at a time (ADR 0061 §2,
ADR 0066 §3). The route table is `_write_route` in `src/digline/cli/view.py`.
ADR 0061 §3 rules that no route of the page runs a suite, and ADR 0063 §5 that
there is no third write at the page.

A run costs money. The command line estimates it before the first call (ADR
0064 §1) and caps it while it runs (ADR 0064 §2, `--max-cost`). The MCP server
makes its caller type back the number of planned calls to the target, and the
only way to learn that number is to be refused for not knowing it
(`acknowledge_calls`, ADR 0011 §2).

ADR 0076 gives the natural thing to launch from a page: a few cases, many
samples. The result is a run marked `partial`, which promotion and `compare`
refuse and `diff` reads.

What "change" can mean at a page was read four ways:

1. **the suite itself**, which is committed code or data;
2. **a proposal**, `suite.proposed.toml`, which `digline suggest` writes
   beside the suite;
3. **an override** of the suite in force, for one run, in no file;
4. **a declared artifact**, the prompt, which is what the bench of two
   variants side by side would change.

## Decision

### Part A — the launch

1. **`digline view --allow-run`.** It is refused without `--suite`, as
   `--allow-promote` is, and refused without `--max-cost`. It mints the launch
   key, as the other two flags do. The Claude Code plugin's hook asks about it
   as it asks about `--allow-promote`. It is the first gesture that spends
   money which the hook watches, for the reason ADR 0032 records:
   a flag that opens an act on a page is a second road to an act the command
   line would ask about.
2. **`/run` exists only under the flag.** Without it the POST gets the 404
   every unknown path gets (ADR 0032 §2). With the flag, a request without the
   session traded for the key gets a 403 (ADR 0033 §3).
3. **What it runs is a partial measurement of the suite in force** (ADR 0076
   §1). The person chooses the cases and the samples in the form. It never
   runs the whole suite: a whole run is what promotion reads, and the page
   would become a second `run` with the reference beside it.
4. **Before any call, the count is typed back.**
   - The first POST is the probe. The page shows the plan of calls and the
     estimate (ADR 0064 §1), with its words *an estimate, not a ceiling*.
   - The run starts only when the form carries back the planned calls to the
     target. The function that checks this is the MCP server's, reused, not
     copied.
5. **The ceiling is the server's.**
   - `--max-cost` caps every run the page launches, and the form cannot raise
     it.
   - The stop is ADR 0064 §2's. The page shows the line that resumes the run
     and does not resume it on its own.
6. **One run at a time per server.**
   - The page shows the run's state, then the run alone, or `diff` against
     the newest partial measurement at the same samples.
   - It returns no verdict and no exit code: the rest of ADR 0061 §3 holds.
   - Under the button, the command line that does the same, by ADR 0061 §2's
     rule.
7. **The suite's code runs inside `view`'s process.** Standard output stays
   digline's, by fixed decision 9 as added 2026-10-18: what the suite, its
   application or its target prints goes to standard error.

### Part B — a proposal's numbers

8. **Under the same flag, the page may change the numbers of a check already
   in `suite.proposed.toml`: its threshold, its tolerance, its limits.**
   - It rewrites that check's `# params_digest` line, and nothing else:
     no check is added or removed, and no comment is rewritten.
   - The file stays the person's: the page neither creates nor deletes it.
9. **It then measures the proposal's checks beside the suite in force.**
   - The cases and samples come from ADR 0076's selection, and the judge and
     the target are the suite's.
   - A proposal with no suite is never run: its judge is a placeholder.
   - `load_suite` still refuses the file by its name.
10. **The run records `partial.proposal`**: the file's digest and the
    `params_digest` of each check it measured. ADR 0076's `partial` says which
    cases and how many samples. It does not say that the checks measured were
    a proposal's, and a document that let a reader take them for the suite's
    would say something false by omission.
11. **The memo of what the person rejected (ADR 0079) is never written by the
    page.** A rejection is the person's act, written by hand. A check whose
    earlier parameters were rejected is shown with that fact, since the new
    digest is no longer covered by the rejection.

*Noted 2026-12-20, as built (P-1977).* What the four items above left open:

- **The numbers** are `threshold`, `tolerance`, `minimum`, `maximum`, `limit`,
  `max_usd` and `max_ms`, on the check or on the one it repeats, and only where
  the file already gives one. `samples` and `min_agreement` are not among them.
  A `threshold` or a `minimum` of zero is refused: the check could not fail
  (fixed decision 3).
- **Only the value moves.** A comment beside it stays, so *placeholder: yours
  to write* can stand beside a number a person wrote, and the page says so. The
  new text is parsed again before it is written, and has to differ from the
  file in those values alone. A file that changed since the page read it is
  refused, and so is a link.
- **Only the proposal's checks are asked, and the person chooses which.** *Beside
  the suite in force* is read as with its cases, its target and its judge. A run
  that mixed the two would carry a mark that is true of some of its verdicts.
  Every case at the suite's samples is allowed, because it is no run of the
  suite.
- **The suite's judge** is the one its judged checks share. With none, or with
  more than one, a judged check of the proposal is refused by name. So are an
  aggregate and a rubric that still starts with `WRITE`.
- **`run --resume` finishes one that stopped** (item 5), from the file beside the
  suite, and refuses if its digest moved. It launches none.
- **Two measurements at different numbers have two `config_hash`es**, so `diff`
  does not pair them.

## What it does not do

It does not:

- write the suite, or any file but a proposal's numbers;
- promote: ADR 0076 §3 refuses a partial measurement in the store, so the
  refusal reaches `--allow-promote` too;
- run without the typed-back count and a ceiling;
- run a proposal with no suite;
- edit a declared artifact;
- return a verdict;
- write the memo of rejections.

## Consequences

- The page spends money behind three locks: the flag, the key and the typed
  count, under a ceiling the page cannot move.
- The plugin's hook watches a spending gesture for the first time.
- User code runs inside `view`'s process, so a slow target holds one thread
  of it, and a crash in the suite's code must reach the page as a refusal, not
  as a connection closed with no answer, which is how a refused promotion
  once reached the browser.
- Part B has no command-line twin until something like `run --proposal` is
  ruled. Until then, the line under the button names the partial measurement
  of the suite, and says that the proposal's numbers are not in it.

## Alternatives considered

- **Changing the suite from the browser.** It writes what the gate reads, and
  ADR 0061 §3's *never the gate* is the reason it is refused.
- **An override for one run, in no file.** What was measured would exist in no
  file, so nobody could rebuild it from the repository. A proposal holds its
  numbers in a file the person sees, and Part B is that.
- **Changing the prompt.** digline cannot put a prompt into a target in
  general: the target reads its own file, and writing that file is writing
  the suite's world. The bench's limit stands as its record states it.
- **A whole-suite run from the page.** Ruled out under Part A, item 3.

## Test plan

- Each refusal by name:
  - no flag: 404;
  - no key: 403;
  - no `--suite`, no `--max-cost`;
  - a count that does not match;
  - a proposal with no suite;
  - a second run while one is in flight.
- The count the form must carry equals `CallPlan.target_calls` of the
  selection. A mutation that skips the check lets a run start and turns the
  test red.
- The ceiling stops a run launched from the page with ADR 0064 §2's
  sentence, and the page shows the resume line.
- The hook asks about `view --allow-run` in every spelling it already covers
  for `--allow-promote` (ADR 0032 §8).
- What the suite's code prints during a run from the page reaches standard
  error and never standard output.
- Part B:
  - only numeric fields change, and the digest line is recomputed;
  - every other line of the proposal is byte-identical;
  - `partial.proposal` crosses a projection as digests.
- A partial measurement launched from the page is refused by promotion and by
  `compare`.

## Left to schema train 27

`partial.proposal`, Part B's one key. Part A needs nothing beyond ADR 0076.
