# `digline view` — the local browser UI

```console
$ digline view --suite suite.py
digline view on http://127.0.0.1:7373/ — read-only; --allow-promote to promote — ctrl-c to stop
```

Open the address it prints. The pages read what is under `.digline/`: the
runs, the reference, the cases and the recordings. The server keeps nothing
of its own, no session, no preference and no cache, so stopping and starting
it again loses nothing. Stop it with Ctrl-C.

- **It listens on `127.0.0.1` and nowhere else.** There is no `--host`, and a
  command that passes one is refused.
- **It only reads, unless you start it with a flag that says otherwise.**
  `--allow-promote` adds the button that keeps a run as the reference,
  `--allow-record` the recorder's switch and the review's yes and no, and
  `--allow-run` a form that launches a few cases, and the numbers of a
  proposal. Each is
  [described below](#promotion-and-the-flag-that-enables-it), and each works
  only for the browser that opens the address the server prints.
- **`--port`** chooses the port. `--port 0` lets the operating system choose,
  and the printed line carries the port it chose.
- **`--root`** names the directory that holds `.digline/`. Without it, the
  root is the working directory, or, where a `digline.toml` at the
  repository's top declares roots, the declared root the command was started
  in, or the only one the file declares ([where digline lives in a
  repository](repository.md)).

The bar at the top of every page is the menu: *The suite*, *Where you are*,
*Runs*, *Recordings*, *Review*, *Across setups*, *Proposal*, *Recorder*, the
suite's name, and the language switch, `en` or `it`.

## The runs

*Runs*, at `/`, lists the suite's runs, newest first. Each row is one run:

| Column | What it shows |
|---|---|
| *Run* | when it was recorded, as a date you can read, and its key underneath; one click on the key selects it whole. A `%` beside the date marks a partial measurement. Where the suite declares files under test, a short digest of them, `prompt a1b2c3`, tells two prompts apart |
| *Environment* | where it ran, as the suite declared it |
| *Code version* | the commit it was made from, with *uncommitted changes* where the tree was dirty, or *no commit recorded* where the run names none: a directory outside git, or a repository with no commit yet |
| *Cases* | how many cases it holds |
| one column per aggregate | only where the suite declares an aggregate, such as precision or accuracy: its value, and its change against the reference. A suite that declares none has no such column, and the page says so under the table |
| *Against the reference* | only where there is a reference: what `digline compare` would answer for this run, *exits 0*, *exits 1 · 2 got worse*, *exits 1 · a canary moved, so the measure is not reliable* or *exits 2*, with `compare`'s sentence when you hold the pointer over it. *reference* on the reference's own row, *—* on a partial measurement, which is not held against it, and *not comparable* where `compare` would refuse the pair, with its reason. A re-judge is compared like any run. Read at each opening, and written nowhere |
| *Actions* | what you can do with this run, below |

**The actions belong to the row**, and there is nothing to select first.

| On the row | What it does |
|---|---|
| *Compare* | this run held against the reference |
| *Open* | before any reference exists, in place of *Compare*: the run on its own |
| *Read alone* | on a partial measurement, in place of *Compare*: the measurement on its own, because compare refuses it |
| *Keep as reference* | keeps this run as the reference; only on a server started with `--allow-promote` |

The reference's own row carries *baseline* and no link. Where a run cannot
become the reference, a short marker stands where the button would be, and
holding the pointer over it gives the reason:

| Marker | Why there is no button |
|---|---|
| *older suite* | made under an earlier version of the suite; it can still be compared, and its row is dimmed |
| *N not judged* | N cases could not be judged, and an error is not a reference |
| *nothing judged* | the run judged none of the cases |
| *not measured* | a check does not reconcile with the suite, or an aggregate could not be computed |
| *scale lost* | a calibration case fell outside its band, so the judge lost its scale |
| *contradicts a person* | the judge contradicted a person's yes or no on a reviewed answer |
| *other cases than the suite's* | the run holds a case the suite no longer declares, or lacks one it added |
| *artifact held* | a file the suite declares may not leave the perimeter, and a reference would carry it into git |
| *pin moved* | a file declared not to change moved since the reference; compare it, and promote from the command line if the change was meant |
| *partial* | a partial measurement, which a reference never is |
| *replay* | the recorded answers of another run judged again, which measured nothing |
| *refused* | the store would refuse it for a reason the page has no marker for; `digline promote` names it |

On a server started without `--allow-promote` there is no *Keep as
reference* anywhere, and the header says once, beside the suite's name, that
the server is read-only and which flag to add. The markers stay, because
they are about the run, not the server.

Under the table, two lists compare **any two runs**: pick one in each and
press *Show*. That is the question no row asks, such as run 1 against run 3
of a calibration.

## A run, held against the reference

*Compare* opens `/compare?run=KEY`. It is the same document `digline report`
writes to a file, with the bar on top:

- **the verdict first**: *Did it get worse?*, the answer, the exit code
  `digline compare` returns for the pair and what decides it, the sentence
  that says why, and a count of the system's checks by what happened to them: *got
  worse*, *not compared*, *could not be judged*, *added*, *removed*, *got
  better*, *stayed the same*. Where the pair exits 1 because a canary moved or
  the judge contradicted a person, the reason is said beside the answer, which
  may then be *No*: a canary that moved says the measure is not reliable, not
  that the system got worse. One whose score dropped is also counted among the
  checks that got worse, and the reason says so. The answers where the judge contradicted a person
  have a count of their own, only where there are any. A check under *What got worse* also says
  whether it passes or fails now. The uncertain verdicts have a section of
  their own, which says they move no exit code
  ([`explain.md`](explain.md#a-verdict-that-is-not-firm));
- then the aggregates, the files under test with a line-by-line diff where
  one changed, and each case that moved, with the check, what it scored on
  each side and the judge's reason;
- the header names both runs, their environments and code versions, and what
  each cost: *target … · judge …*. A side reads **unknown** where not every
  call on it was priced, so a sum would read lower than the bill, and **not
  recorded** where it reports no calls at all: a judge, or a target, written
  as a plain function gives digline no calls or cost to count.

**Every case id is a link** to that case's history, here and on a run read
alone, a diff between two runs and the suite's page.

**Under the verdict, the register.** One `digline register` command for each
of the three dispositions, *accepted*, *rejected* and *unsure*, none chosen.
It is optional: the verdict stands without it. If you want what you decided
kept in git, run one in the terminal where you commit, and write the reason
in the commit's message ([`register.md`](register.md#from-the-page)). The
page writes nothing, and shows these commands on this comparison only.

## A run read alone

The same address shows a run on its own in four cases, and the page says
which.

- **No reference yet.** The verdict reads *No reference to compare against*:
  the page is the run as measured, every case and what it scored, and it is
  what you read before keeping a first run as the reference.
- **A partial measurement**, a few cases at the samples you chose
  (`digline run --case … --samples …`). The verdict reads *Not compared with
  the reference*, whether a reference exists or not: compare refuses a
  partial measurement, because the reference measures the whole suite. To
  compare, run the suite whole, `digline run` without `--case` and
  `--samples`, and compare that run.
- **A round of `rejudge --reviewed`**, with the same verdict line: it measures
  the judge against a person, and the reference measures the suite.
- **A run of another kind than the reference**: one of the two asked the system
  for its answers and the other judged answers given before it
  ([calibration](calibration.md#a-run-that-asks-the-system-nothing)).

  Under the title, a partial measurement says what it chose, and that its
  configuration is its own: the samples and the floor it was launched with
  are among the rules it was measured under, so its configuration differs
  from the suite's wherever they do. It is read beside another partial
  measurement taken the same way, with the same cases, samples and floor.
  The [diff](diff.md) between two runs of different configurations is
  refused, and the refusal gives the command that makes the pair.

## Two runs, neither a reference

The two lists under the table open `/compare?run=A&against=B`. Neither run
was approved by anybody, so the page is the [diff](diff.md), not a verdict:
how many checks differ, which run each favours, and how many are *unchanged*
(the same score on both sides) or *within tolerance* (moved, by less than
the check's tolerance). Where one side is a partial measurement, it says so
first; how an aggregate is read across the two appears only where the runs
carry one. Two runs measured under different rules are refused here in the
same sentence the command prints, with the command that would make them
comparable.

## A case

`/case/<id>` is one case across every run: a row per run, a column per
check, and for a check sampled more than once the raw votes under the
combined score. That is where the judge's noise is visible.

`/suspend/<id>` writes the line that suspends a case in the suite, for you
to paste. It writes nothing itself: a suspension lives in the suite's code,
reviewed with everything else.

## The suite

*The suite*, the first entry of the menu, says the state of the suite whole:

- the cases it declares, each a link to its history, with the checks a run
  asks of it;
- the answers a person reviewed, good and bad;
- the newest run, its key and exit code, and the series it belongs to with
  what that series spent;
- the reference in force, when it was promoted, and the cases left out of it
  or the contradictions accepted at its promotion, each with who;
- the recordings since the last import;
- the next step, its command shown and never run.

Each line says what a command says about the same store, so the page and the
command cannot disagree. The page reads and writes nothing.

## Where you are

*Where you are*, the second entry, says where the project is and what comes
next: one state, two sentences, the command for the next step, and the page
of these docs that says more.

**Without `--suite`** the server serves a tenant's pages, and *Where you are*
is its `/`:

```console
$ digline view --tenant acme
digline view on http://127.0.0.1:7373/ — tenant 'acme', no suite: where you are, and the recorder — ctrl-c to stop
```

The tenant is `--tenant`, or the one tenant `.digline/` holds; with two, or
none, the command says so and names them. Wherever the tenant's store holds a
suite, the page lists the suites, each with its recordings and runs, and the
command that serves one, `digline view --suite` and its file. The recorder's
page and a proposal are served too. `--allow-promote` is refused here,
because a promotion belongs to a suite.

**With `--suite`, the server reads the suite again when it changes.** A
capture declared, or a case imported, while the server is up shows on the
next page, with no restart. It watches the files in the suite file's
directory, and loads the suite again when one of them changes. A file the
suite imports from another directory is not watched. A suite that no longer
loads is said on the page, as the command would say it.

| State | When it holds | The next step |
|---|---|---|
| *Nothing recorded yet* | no recording, and the suite has never run | one of two roads: start recording, with the three lines for Python, Java, Node or any other language quoted from [`record.md`](record.md), [digline for Java](record-java.md) and [digline for Node](record-node.md); or write cases by hand in a suite and `digline run` it, as [Working with digline](guide.md) begins |
| *Runs, and no recording* | no suite named, no recording, and some suite of the tenant has runs | each suite with runs: how many, the newest one's exit code, and the newest run compared with the reference where one stands; `digline where --suite` and its file |
| *A reference, and no run here* | a suite named, no recording, no run in this store, and a reference of the suite committed: a fresh clone, or a CI runner | the reference, by its key and the time it was promoted where its document records one; `digline reference`, which says whether it still stands for the suite in force, or `digline run` then `digline compare`, which measures |
| *Recording is off* | the switch says off, every recording has been imported, and the suite has never run | `digline record on`; a button only with `--allow-record` |
| *N calls named no suite* | every recording named no suite | the suite at the call site, or `--from _unassigned` |
| *N recordings in S, no suite yet* | the suite has recordings and no capture declaration | the recordings counted by the shape of their output, and [an agent's proposal](proposing-a-suite.md) or [the capture declaration](declarative.md#capture); where `digline suggest` wrote a proposal nobody adopted, its path and the Proposal page |
| *N since the last import* | recordings after the last import, or never imported | the Recordings page |
| *The suite has never run* | no run | `digline run` |
| *The newest run was made with other cases* | the newest run holds a case the suite no longer declares, or lacks one the suite added | `digline run`; for a case the suite dropped, `digline promote --exclude` ([When a case leaves the suite after the run](guide.md#when-a-case-leaves-the-suite-after-the-run)) |
| *The judge disagrees with a person on N* | the newest run has a contradicted reviewed answer or a calibration case outside its band | [Calibrating a judge](calibration.md), `digline explain` |
| *Green without a red* | the newest run exits 0 and no run ever failed a check | a counterexample, as [an agent's proposal](proposing-a-suite.md) adds one |
| *N answers from a new setup* | the setup in force first answered after the newest run, on cases an earlier setup answered too | the Across setups page |
| *No reference yet* | the suite has runs, the newest exits 0, and no reference was promoted | read the runs, pick the one at the median ([Promote the median](guide.md#6-promote-the-median-not-the-first-green-run)), and promote it |
| *Worse than the reference*, or *Not green against the reference* where no check got worse | the newest run exits 0, a reference stands, and compared with it the newest run exits 1 or 2 | `digline compare --run latest`, which names the checks that got worse |
| *Nothing to do* | the newest run exits 0, a reference stands, and compared with it the newest run exits 0 | none: the counts, and the last import |
| *The newest run exits N* | the newest run exits 1 or 2 for a reason none of the above names | `digline explain` |

Every command the page names is shown and never run.

**Compared with the reference, not with now.** Where a reference stands, the
page reads the exit code `digline compare` would return for the newest run.
It does not measure the target as it is now: a target changed since that run
is not seen here. Run the suite again to measure it.

### On the command line: `digline where`

The same reading, printed, in English or with `--locale it`:

```console
$ digline where --tenant acme
Nothing recorded yet
digline holds no recording of tenant acme. Record what the application asks the model, from its own language, and the calls become the material a suite is made of.
The command: digline record on --tenant acme
The page that says more: https://digline.dev/product/record/
```

`--tenant` is mandatory; with `--suite` and its file it reads the suite's
state, and checks the suite's tenant against it. `--json` gives the same
reading to a program, field for field with the MCP server's `where`
([digline over MCP](mcp.md)). It exits 0 whenever it could read the store:
it is a reading, not a gate.

## The recorder's views

Four entries of the menu are about what your application said to the model,
as [`digline record`](record.md) captured it. Each shows what a command
prints about the same recordings.

**Recordings** — what
[`digline record import`](record.md#from-recordings-to-cases-digline-record-import)
lists. At the head, where a case would go; then each group of answers, with
its count and the setup in force. Each answer is a row: its id, when it was
first recorded, the setups it was recorded under, its first 200 characters,
and how many recordings gave the same answer. A longer answer links to a page
that shows it whole, with its input. Nothing is ranked, scored or chosen in
advance.

**Across setups** — what
[`digline record compare`](record.md#comparing-setups-digline-record-compare)
shows: per case, the answers under each setup in the order they were
recorded. Choose one case, or two setups to see side by side with the keys
they differ on. For one case, a chart draws each answer's length over time,
one colour per setup. It shows, and judges nothing.

**Recorder** — what [`digline record status`](record.md#switching-it-on)
says: the size of the recordings, the ceiling, the recordings held and those
still to import; then the switch, its values, where the recorder writes, and
the recordings by suite.

**Proposal** — the file [`digline suggest`](suggest.md) wrote,
`suite.proposed.toml`, read and never loaded as a suite: what it declares, each check
with why it is there, each value marked as *a placeholder: yours to write* or
*from the assistant, not measured*, the counterexample and the calibration
skeleton, and the command that writes one, shown and never run. Where there
is no file, the page says where it looked.

**A suite that declares no capture source** has no recordings to list or to
review. *Recordings* and *Review* say so, and what would be needed: the
recordings `digline record` makes, and the file the suite names for the
cases it takes from them, declared as `Suite.capture` in a `suite.py` or a
`[capture]` table in a `suite.toml`, which `digline suggest` proposes.

Without `--allow-record` these pages read and write nothing, and a page that
would write says where the writes are.

## The review, one answer at a time

*Review* opens the first recorded answer nobody has reviewed yet; each answer
has a page of its own, in the order the recordings list them, by case:

- the question and its context, and the answer whole, never cut;
- an agent's steps, in order, each tool call with its arguments and its
  result;
- a document the answer cites, where the recording carries one.

Under [`--allow-record`](#-allow-record) come two buttons, `--good` and
`--bad`, neither chosen, and your name. **Each press writes one answer**, as
`digline record import` would, and under each button is that command:

```sh
digline record import --tenant acme --suite eval/suite.py --good cap-… --by 'Ada Lovelace'
```

The next page opens on the next answer waiting, with what the press wrote,
read back from the file: *Written: cap-…, --good, by Ada Lovelace.* *Next,
without writing* skips an answer and writes nothing. An answer already
reviewed is shown with its verdict.

- **Your name is typed once per session**, kept in the server's memory and in
  no file, cookie or address.
- **The page is blind**: it shows nothing of any run, no verdict, score or
  reason of the judge's, so your yes or no is your own.
- **The rule**: above the buttons, what a yes means for this suite, in its own
  words, from `review_rule` in the suite; a suite that declares none says *This
  suite does not say what a yes means*.
- **A no about the whole answer** offers a box per judged check, none ticked:
  the ones you tick are the checks the answer fails.
- **A second look**: an answer that already has a verdict can be revised after
  you read where the judge disagreed. The revision is written beside the first
  verdict, never in its place.

A press writes one case into the file the suite's capture declares, with
your yes or no and your name. It commits nothing, runs nothing and promotes
nothing: the diff is the review, and the commit is your signature.

## Promotion, and the flag that enables it

`digline view --allow-promote` is the server that promotes. `digline view` is
not, and that is the default.

```console
$ digline view --suite suite.py --allow-promote
digline view on http://127.0.0.1:7373/?launch=… — promotion enabled, for the first browser that opens this address — ctrl-c to stop
```

Open **that** address. The server trades the `launch` value for a cookie and
sends you to `/`, and from then on *Keep as reference* works in that browser
until the server stops. Anything else that asks, another browser, a script, a
`curl`, is refused.

- **The address works once.** Opening it spends it, so the same address
  opened again is refused: a browser's history cannot promote later.
- **Restarting the server gives a new address.** An open tab from the last
  start is refused, with a sentence saying why. `localhost` and `127.0.0.1`
  are different hosts to a browser, so stay on the one the line printed. A
  second browser needs a restart and the new address.
- **The flag is spelled in full**, as is every option of `view`: no `--a`
  for `--allow-promote`. The Claude Code plugin asks you before running any
  command that carries it.
- **The promotion is the command's**: the same refusals as `digline promote`,
  and if somebody promoted another run since the page was drawn, it is
  refused and names both, rather than replacing a reference you did not
  compare against.

## `--allow-record`

```console
$ digline view --suite eval/suite.py --allow-record
digline view on http://127.0.0.1:7373/?launch=… — the recorder's writes enabled, for the first browser that opens this address; --allow-promote to promote — ctrl-c to stop
```

The flag serves two writes, and nothing else:

- **the recorder switched on or off** for the tenant, on the Recorder page,
  as `digline record on` and `off` do;
- **recorded answers written as cases** with a person's yes or no, on
  Recordings and on the [review](#the-review-one-answer-at-a-time), one
  answer per press, as `digline record import` does. There is no *import all*.

**Under each button, the command that does the same thing**, with the values
in the form, for example `digline record on --tenant acme --sample 0.5`. It
follows the form as you edit it. A write answers with the page that reads
what it wrote, so a reload never writes again; a refusal is the command's
sentence, and nothing is written. Like promotion, it works only for the
browser that opened the printed address, and it is spelled in full.
`--allow-record` does not promote, and `--allow-promote` does not write the
recorder.

## `--allow-run`

```console
$ digline view --suite eval/suite.py --allow-run --max-cost 0.5
digline view on http://127.0.0.1:7373/?launch=… — partial measurements launched from the page under --allow-run, each stopped above 0.5 USD, for the first browser that opens this address; --allow-promote to promote — ctrl-c to stop
```

The flag serves two things: a [partial measurement](api.md#a-partial-measurement-run-case-and-samples)
launched from the page, a few cases at the samples you choose, the run
`digline run --case ID… --samples N` makes, and
[a proposal's numbers](#a-proposals-numbers-changed-and-measured). It needs
`--suite` and `--max-cost`.

- **Under the runs, a form**: the cases the suite declares, a field for the
  samples, and one for the floor, where those samples cannot reach the
  suite's own. A form with no case, or every case at the suite's samples, is
  refused: that is a run of the suite, which `digline run` makes.
- **The first press calls nothing.** It says what `digline run` says before
  its first call: the calls it plans, that this is a partial measurement,
  what it is likely to cost (*an estimate, not a ceiling*), and the server's
  ceiling. The run starts only when you type back its number of calls.
- **The ceiling is the server's.** Every run stops, between two cases, once
  what it spent is above `--max-cost`, and the page shows the command that
  finishes it, `digline run --suite … --resume KEY`, without running it.
- **One run at a time.** `/run` says its state. Once it has finished, it
  links the run, read alone, and a diff against the newest earlier partial
  measurement taken the same way, where there is one.
- **Under each button, the command that does the same**, with the server's
  ceiling in it: `digline run --suite eval/suite.py --max-cost 0.5 --case
  refund-pending --samples 10 --min-agreement 7/10`.
- **The suite's code runs inside the server.** What it prints goes to the
  terminal that started it, and a crash in it reaches the page as a
  sentence.

### A proposal's numbers, changed and measured

Under the same flag, the *Proposal* page lets you try the checks
[`digline suggest`](suggest.md) proposed before you adopt them.

- **Each check's numbers are fields**: its threshold, its tolerance, its
  limits, as the file gives them. *Write these numbers* changes those values in
  `suite.proposed.toml` and the `params_digest` line beside them, and no other
  byte. The comment beside a value stays, so a number you wrote can still sit
  beside *placeholder: yours to write*. It is refused where the file changed
  since the page read it, where the file is a link, where a line was rewritten
  by hand in a form the page does not recognise, and where the check would
  refuse the number or could not fail with it.
- **A check you rejected says so**, read from `suite.rejected.toml`, which the
  page never writes: as it stands, or with other parameters, in which case the
  rejection does not cover it any more.
- **Measuring** asks the checks you tick, and not the suite's, on the cases
  and samples you choose, with the suite's target. A judged check asks the
  suite's judge, and is refused where the suite has none, or more than one;
  so is one whose rubric `digline suggest` left to be written, and an
  aggregate. The plan, the count typed back and the ceiling are the ones
  above.
- **The run says whose checks they were**: a partial measurement whose
  `partial.proposal` holds the digest of the file and of each check, so
  `promote` and `compare` refuse it. Two measurements at different numbers are
  two configurations, so `diff` does not pair them: read each alone.
- **No command measures a proposal.** The line under the button is the suite's
  own partial measurement, and the page says that the proposal's numbers are
  not in it. One that stopped before its last case is finished with the
  `--resume` command the page shows, while the file is as it was.

It is the one flag of `view` that spends money. Like the other two, it works
only for the browser that opened the printed address, it is spelled in full,
and the Claude Code plugin asks before a command that carries it.

## What a browser may run

Every page carries one policy:

```text
Content-Security-Policy: default-src 'none'; style-src 'self'; script-src 'self'; form-action 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: same-origin
```

Styles and scripts come from the server's own files, and nothing on a page
runs inline. A link to another site sends no run key with it. A write from a
page opened from a file, or from another site, is refused.

**One stylesheet**, with a light and a dark theme that follow the system.
`digline report` writes it into the file; the server serves it at
`/static/digline.css`.

**Two scripts.** uPlot draws the chart on the Across setups page for one
case. digline's own script keeps the command under each button equal to the
form. Every other page carries no script, and without JavaScript every page
still reads and every form still writes.

| File | Bytes | Licence |
|---|---|---|
| `/static/uPlot.iife.min.js`, uPlot 1.6.31 | 50 312 | MIT, Copyright (c) 2022 Leon Sorokin, `uPlot.LICENSE` beside it in the package |
| `/static/chart.js`, digline's | 3 957 | digline's |

uPlot's own stylesheet, 1 857 bytes, is absorbed into the one sheet.

## For package authors: adding a view

A package adds a page by declaring an entry point in the group
`digline.views`:

```toml
[project.entry-points."digline.views"]
latency-drift = "acme_views:VIEW"
```

- **The name is the address and the label**: lowercase letters, digits and
  hyphens. The page is served at `/x/<name>/`, and the menu lists it with
  the package beside it. A bad name, or one two packages share, stops the
  server when it starts, naming each.
- **The value is loaded the first time its page is asked for.** It is an
  object with one method, `render(context) -> str`, returning the body of the
  page. `context` is a `digline.report.ViewContext`: the directory that holds
  `.digline/`, the locale and the parsed query. The body escapes what it
  carries, with `digline.report.escape`, and carries nothing inline.
- **Read only.** A POST to its address gets the `404` any unknown path gets.
- **A view that fails** gives a page naming it and its package, with a `500`;
  what it raised goes to the terminal, and every other page keeps answering.

The contract is `digline.report.View`, `ViewContext` and `MenuEntry`.

## Why it works this way

For whoever wants the reasons; nothing above depends on reading this.

- **Only on `127.0.0.1`**: under `--allow-record` the page writes the
  recorder's switch and a suite's cases, and a page that writes must not be
  one flag away from another network
  ([ADR 0061](adr/0061-a-local-page-whose-views-other-packages-may-extend.md) §4).
- **Read-only by default**: a reference is a person's approval, and the
  default falls on the cheap side: forgetting `--allow-promote` costs a
  restart, forgetting a hypothetical `--read-only` would cost an unreviewed
  reference ([ADR 0032](adr/0032-the-second-path-to-an-absent-tool.md)).
  Without the flag `/promote` is not a route at all, so a POST to it gets
  `404`, not `403`.
- **One browser, one use**: the flag decides whether the server may write,
  and cannot decide who is asking. The address works once because a browser
  writes the pages it opened into its history file, and in 0.21.0, a process
  that read that file could promote with it. The key is minted at start,
  held in memory, never written or configurable
  ([ADR 0033](adr/0033-the-server-that-promotes-for-one-browser.md)).
  A write also checks the `Origin` header: the origin check stops a page, the
  key stops a process.
- **Spelled in full**: on 0.20.0, `--a` started the promoting server and the
  plugin, which recognises the flag by name, asked nobody.
- **The comparison is the report**: with the bar, the register's block and
  the case links taken away, and the sheet put back inline, the page is byte
  for byte what `digline report` writes, and a test holds it. If they ever
  disagreed about a run, that would be a defect, not a difference of medium.
  The register's block shows the command and never writes, because a
  disposition is a person's, committed with a reason
  ([ADR 0082](adr/0082-the-register-from-the-page-the-command-not-the-write.md),
  [ADR 0021](adr/0021-the-register.md)).
- **A diff, not a verdict, between two runs nobody approved**
  ([ADR 0008](adr/0008-the-two-run-report.md)); a partial measurement read
  alone and refused by compare ([ADR 0076](adr/0076-a-partial-measurement.md)).
- **The state of the suite and the review**
  ([ADR 0066](adr/0066-the-state-of-a-suite-and-a-review-one-answer-at-a-time.md));
  the blind review, the rule and the second look
  ([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §1, §2, §4);
  a press and the import write the same thing ([ADR 0023](adr/0023-capture.md));
  the recorder's pages and views from other packages
  ([ADR 0061](adr/0061-a-local-page-whose-views-other-packages-may-extend.md)).
- **Launching from the page**
  ([ADR 0081](adr/0081-launch-and-a-proposals-numbers-changed-from-the-page.md)).
- **What one connection can cost** is bounded: a form is at most 4096 bytes,
  and every connection has 30 seconds to send its request and take its
  answer.

## See also

- [`api.md`](api.md) — the public API, `digline report` included
- [`diff.md`](diff.md) — two runs, neither a reference
- [`register.md`](register.md) — what a person decided about a comparison
- [`record.md`](record.md) — capturing what the application asks the model
