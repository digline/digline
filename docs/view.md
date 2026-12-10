# `digline view` — the local browser UI

```console
$ digline view --suite suite.py
digline view on http://127.0.0.1:7373/ — read-only; --allow-promote to promote — ctrl-c to stop
```

Screens over `.digline/`, stdlib only, no state of its own: no session, no
preference, no cache. Restarting it loses nothing, because there was nothing
to lose. `--port` is available; `--port 0` lets the operating system choose
and the printed line carries the bound port.

**It listens on 127.0.0.1 and nowhere else.** There is no `--host`: it was
removed, and a command that passes it is refused. Under `--allow-record` the
page writes the recorder's switch and a suite's cases, and a page that writes
must not be one flag away from another network.
([ADR 0061](adr/0061-a-local-page-whose-views-other-packages-may-extend.md) §4)

**It promotes nothing unless you say so.** Without `--allow-promote` there is
no button on any row and `POST /promote` is not a route — a POST to it gets the
404 any unknown path gets. With it, it promotes only for the first browser
that opens the address it prints, and that address works once. See [below](#promotion-and-the-flag-that-enables-it).

**It runs nothing unless you say so.** Without `--allow-run` no page calls a
target or a judge, and `/run` is not a route. With it, and a `--max-cost` it
cannot raise, the page launches a partial measurement of a few cases, after
you type back its count of calls. See [`--allow-run`](#-allow-run).

**`--root`** names the root, the directory that holds `.digline/`, where the
runs `view` serves and the state `digline where` reads are kept. Without it,
the root is the working directory, or, where a `digline.toml` at the
repository's top declares roots, the declared root the command was started in,
or the only one the file declares ([where digline
lives in a repository](repository.md)).

Started outside every root of a file that declares several, `digline where`
answers once per root instead of refusing, and in `--json` with one document,
`where_roots`, for all of them.

## The screens

**Run list** (`/`) — key, date, environment, commit **and the aggregates**. It
is the table you choose a run to promote from, reading precision and accuracy
down a column and taking the median. Without the aggregates the choice cannot be
made and the first green run gets frozen as the baseline.

Every action belongs to a row; there is nothing to select first.

| On the row | What it does |
|---|---|
| `Compare` | this run against the baseline — `GET /compare?run=KEY` |
| `Open` | before the first promotion, in place of `Compare`: the run on its own, at the same address |
| `Keep as reference` | promotes it — only under `--allow-promote` |

On a server started without the flag there is no `Keep as reference` anywhere, and
nothing stands in its place: that is a fact about the **server**, not about a
run, so it is said once in the header beside the suite name and never down a
column of rows. The markers below are the other kind — *this run* cannot be
promoted — and they stay either way, because they go on being true.

Where the flag is given, the button appears only where `promote_baseline` would
accept. Where it does not, a marker takes its place and its tooltip carries the
sentence:

| Marker | Why there is no button |
|---|---|
| `BASELINE` | it already is the baseline; promoting it to itself is not an action |
| `OLDER SUITE` | produced under an earlier version of the suite — the row stays, attenuated: comparable still, since those numbers were measured, only under other rules |
| `N NOT JUDGED` | `N` cases errored, and an error is not a reference |

The order is `promote_baseline`'s own — the suite before errors — so the
page can never announce a different reason from the one the call would give. The
store's refusal stays underneath as the second line of defence.

Below the table, two pickers compare **any two runs**. Comparing with the
baseline is not among them: that question is the button on the row.

**Comparison, or diff** (`/compare`) — one route, two questions, and the
reference is what tells them apart.

Against the **baseline** — which is what the row's button asks, and what an
omitted `against` means — this is a run held against an approved reference.
That is `compare()`'s question, so the page is the verdict document: it calls
`render_html`, the same function `digline report` writes to a file, and the
unified diff of any file under test appears here too, above the score deltas.
Beside the bar, outside the document, it shows the
[`digline register`](register.md#from-the-page) command for each disposition,
none chosen: the page writes no disposition and has no route for one, because
the line is the person's to commit, with the reason in the commit's message.
No other page shows it
([ADR 0082](adr/0082-the-register-from-the-page-the-command-not-the-write.md)).

With **no baseline yet** there is nothing to hold the run against, so the
page is the run on its own: `render_run_html`, which is what `digline report`
writes in the same state, with its cases and the sentence saying there is no
reference. It is what the first baseline is chosen from — the table above
carries aggregates only, and a first promotion made from a row of numbers is
made by somebody who has not seen one case.

Against **any other run** — the two pickers — neither side was approved by
anybody, so the page is the [diff report](diff.md) instead. Until ADR 0008 this
route rendered the verdict for every pair, which put two candidates under a
heading asking *"Did it get worse?"* beside a column called *"Reference"*: the
diff's need served with the verdict's semantics. A refusal from a diff — two
runs measured under different rules — arrives here as the **same sentence the
CLI prints**, because it is the same refusal and a refusal worded twice would be
two refusals.

**History of a case** (`/case/<id>`) — one row per run, one column per
assertion, and for sampled assertions the **raw votes** under the combined
score. That is where judge noise is visible, and it is the calibration table
that used to be built by hand with a script.

**Suspension** (`/suspend/<id>`) — produces the line to add to the suite and
writes nothing. A suspension lives in the code, so the reason travels with the
case in the same review as everything else.

## The suite

The first entry of the menu, `/suite/<tenant>/<suite>/`, says the state of
the suite whole, and the run list links to it under its heading. Each line
is what a command already says about the same store, read by the function
that command calls, so the page and the command cannot say two things:

| On the page | What says it on the command line |
|---|---|
| the cases the suite declares, each with the checks a run asks of it | no command prints it case by case: it is the dispatch `digline run` follows; the checks no case is asked are `digline where --json`'s `idle_checks` |
| the answers a person reviewed, good and bad | the counts `digline suggest --assist` sends |
| the newest run, its key and exit code | `digline where --json`, `run_key` and `run_exit_code` |
| the series the newest run names, its runs and what they spent | `digline where --json`'s `series` ([ADR 0073](adr/0073-the-cost-of-a-series-of-runs.md)) |
| the reference in force, when it was promoted, and the cases excluded at its promotion, each with who | the run list's sentence, and `digline compare` ([ADR 0065](adr/0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md)) |
| the contradictions accepted at its promotion, each with its check, the judgements against the person, and who | the run list's sentence, and `digline compare` ([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §6) |
| the recordings since the last import, and those under an earlier setup | `digline record status --suite` |
| the next step, its command shown and never run | `digline where` |

It reads and writes nothing, and takes no POST: a POST to it gets the `404`
any unknown path gets, with or without `--allow-record`. A server started
without `--suite` has no such page, because a suite's state needs the suite.
([ADR 0066](adr/0066-the-state-of-a-suite-and-a-review-one-answer-at-a-time.md) §1)

## Where you are

The second entry of the menu, `/where/<tenant>/<suite>/`, says where the
project is and what comes next, read from `.digline/`: one state, the first
of these that holds, with two sentences, the command for the next step, and
the page that says more. The runs stay at `/`.

**Without `--suite`** the server serves a tenant's pages, and *Where you are*
is its `/`:

```console
$ digline view --tenant acme
digline view on http://127.0.0.1:7373/ — tenant 'acme', no suite: where you are, and the recorder — ctrl-c to stop
```

The tenant is `--tenant`, or the one tenant `.digline/` holds; with two, or
none, the command says so and names them. The first four states below need no
suite, and the second holds only without one. Wherever the tenant's store
holds a suite, the page lists the suites, each with its recordings and runs,
and the command that serves one,
`digline view --suite` and its file: a store files a suite by its name, and the
file that declares it is yours. The recorder's page is served too, with its
switch under `--allow-record`, and the proposal of a suite that does not
exist yet, [below](#the-recorders-views). `--allow-promote` is refused, because a
promotion is a suite's run. Every other page is a suite's, and says so.

**A server with `--suite` reads the suite again when it changes.** A
`[capture]` written, or a case imported, while the server is up is on the next
page it serves, with no restart. It watches the files in the suite file's
directory, by name, size and modification time, and loads the suite again
when one of them changes, not at every request: loading a `suite.py` runs
your module, and a module with a side effect would run it on every page. A
file the suite imports from another directory is not watched. A suite that
no longer loads is said on the page, as the command would say it.

| State | When it holds | The next step |
|---|---|---|
| *Nothing recorded yet* | no recording, and the suite has never run; with no suite named, no recording and no run under any suite | one of two roads. The page shows the first: the three lines that start recording, for Python, Java, Node or any other language, quoted from [`record.md`](record.md), [digline for Java](record-java.md) and [digline for Node](record-node.md). The second needs no recording: cases written by hand in a suite, and `digline run`, as [Working with digline](guide.md) begins; a suite of them that has run is past this state |
| *Runs, and no recording* | no suite named, no recording, and some suite of the tenant has runs | each suite with runs, by name: how many, the newest one's exit code, and the newest run compared with the reference where one stands, read from the store without the suite's file; `digline where --suite` and its file, shown and never run |
| *Recording is off* | the switch says off, every recording has been imported, and the suite has never run | `digline record on`; a button only with `--allow-record` |
| *N calls named no suite* | every recording named no suite | the suite at the call site, or `--from _unassigned` |
| *N recordings in S, no suite yet* | the suite has recordings and no capture declaration | the recordings counted by the shape of their output, and [an agent's proposal](proposing-a-suite.md) or [the capture declaration](declarative.md#capture); where `digline suggest` wrote a proposal nobody adopted, its path and the Proposal view |
| *N since the last import* | recordings after the last import, or never imported | the Recordings view |
| *The suite has never run* | no run | `digline run`, shown and never run |
| *The newest run was made with other cases* | the newest run holds a case the suite no longer declares, or lacks one the suite added that no answer under a new setup accounts for | `digline run`, shown and never run; for a case the suite dropped, `digline promote --exclude` ([When a case leaves the suite after the run](guide.md#when-a-case-leaves-the-suite-after-the-run)). The cases are named, each with its direction: declared and not in the run, or in the run and no longer declared |
| *The judge disagrees with a person on N* | the newest run has a contradicted reviewed answer or a calibration case outside its band | [Calibrating a judge](calibration.md), `digline explain` |
| *Green without a red* | the newest run exits 0 and no run ever failed a check | a counterexample, as [an agent's proposal](proposing-a-suite.md) adds one |
| *N answers from a new setup* | the setup in force first answered after the newest run, on cases an earlier setup answered too | the Across setups view; a case the suite gained or dropped is named, as in the state above |
| *No reference yet* | the suite has runs, the newest exits 0, and no reference was promoted | read the runs, pick the one at the median ([Promote the median](guide.md#6-promote-the-median-not-the-first-green-run)), and promote it; `digline list`, shown and never run |
| *Worse than the reference* | the newest run exits 0, a reference stands, and the newest run compared with it exits 1 or 2 | `digline compare --run latest`, shown and never run, which names the checks that got worse. The newest run's own exit code stays beside the comparison's |
| *Nothing to do* | the newest run exits 0, a reference stands, and compared with it the newest run exits 0 | none: the counts, and the last import |
| *The newest run exits N* | the newest run exits 1 or 2 for a reason none of the above names | `digline explain` |

**Compared with the reference, not with now.** Where a reference stands,
`where` reads the exit code `digline compare` would return for the newest
run, by the same functions that command calls, and writes it nowhere
([ADR 0066](adr/0066-the-state-of-a-suite-and-a-review-one-answer-at-a-time.md)
§1, as noted 2026-12-01). It does not compare the target as it is now with
the one the newest run measured: a target changed since that run is not seen
here, and whether it should be is a question for a decision record of its
own. Run the suite again to measure it.

It is `digline.host.where`, which reads the store, writes nothing and renders
nothing: the page lays out what it returns, and a command can print the same
value. A command it names is shown, never run, and the page has no button that
starts a run or a gate. The switch is a button only where the recorder's are,
under [`--allow-record`](#-allow-record), with the command under it.

### On the command line: `digline where`

The same reading, printed: the state's sentence, the command for the next
step and the page that says more, in English or with `--locale it`.

```console
$ digline where --tenant acme
Nothing recorded yet
digline holds no recording of tenant acme. Record what the application asks the model, from its own language, and the calls become the material a suite is made of.
The command: digline record on --tenant acme
The page that says more: https://digline.dev/product/record/
```

The sentence names one road and there are two. Recording the application's
calls is the one it names, and its command switches the recorder on. The
other is to write the cases by hand in a suite and `digline run` it, as
[Working with digline](guide.md) begins: no recording is needed, and once
that suite has run, `digline where` no longer says *Nothing recorded yet*.
With `--suite` and its file it reads the suite's state. Without it, it says
*Runs, and no recording* and lists each suite with runs: how many, the
newest one's exit code, and, where a reference stands, the newest run
compared with it. Those are read from the store without the suite's file,
so with no declaration behind them, and `--suite` reads the rest.

`--tenant` is mandatory; with `--suite`, the states about its runs can hold
too, and the suite's tenant is checked against it. `--json` is the same
reading for a program: the state, its count, the shapes of `no_suite_yet`
and, in that state alone, `proposal`, the path of a proposal nobody adopted
relative to the root or `null`; in the two states about the cases,
`cases_added` and `cases_removed`, the cases by id; in *Worse than the
reference* and *Nothing to do*, `compared_exit_code`, the exit code of the
newest run compared with the reference; in *Runs, and no recording* alone,
`suites`, each with `name`, `runs`, `run_key`, `run_exit_code`, `reference`
and `compared_exit_code` (`null` where no reference stands);
the newest run's key and exit code where the state read one, the last import,
`idle_checks`, the suite's checks that no case is asked, by name, in every
state (a list, empty where every check has a case or no suite was given;
the text says them on a line of their own), `series`, the series the newest
run names with `name`, `runs`, `usd`, `every_cost_known` and
`unfinished_runs`, or `null` (the text says it on
a line of its own), the next step's command and the pages. The MCP server's `where` returns it,
equal field for field ([digline over MCP](mcp.md)). It exits 0 whenever it
could read the store: it is a reading, not a gate.

## The recorder's views

Four more views sit beside the screens, in the menu of every page, for the
suite the server was started with and its tenant. Each calls the function its
command calls and renders what it returns, so a page and a command cannot say
two different things about the same recordings.
([ADR 0061](adr/0061-a-local-page-whose-views-other-packages-may-extend.md) §1)

**Recordings** (`/recordings/<tenant>/<suite>/`) — what
[`digline record import`](record.md#from-recordings-to-cases-digline-record-import)
lists, from the same `import_listing`. The declaration that says where a case
would go is at the head, then each group with its count and the setup in
force for its form, in the sentences the command prints. Each answer is a row: its id, when
it was first recorded, the setups it was recorded under, the first 200
characters of the answer, and how many recordings gave the same answer. A
longer answer links to a page that shows it whole, with the input it was given
(`/recordings/<tenant>/<suite>/<id>`). Nothing is ranked, scored or chosen in
advance, and nothing acts on more than one answer.

**Across setups** (`/setups/<tenant>/<suite>/`) — what
[`digline record compare`](record.md#comparing-setups-digline-record-compare)
shows, from the same `record_compare`: per case, the answers under each setup
in the order they were recorded, each with its digest. `?case=ID` keeps one
case, and two `setup` values put those two setups side by side with the keys
they differ on, as `--setup A B --show-setup` does: each value by its first
line, up to 60 characters, never a prompt whole, and a list of messages by its
first message's text and how many there are, and an episode's
`child_setups` one per line with the model each names. Beside an episode's
setup come how many model calls its episodes made and the models it touched,
in a list that ranks nothing. For one case a chart draws
each answer's length over time, one colour per setup: the same answer recorded
again is a point at the same height. It shows, and judges nothing.

**Recorder** (`/recorder/<tenant>/`) — what
[`digline record status`](record.md#switching-it-on) says, from the same
`recorder_status`. Four figures open it: the size of the recordings as written,
the ceiling, the recordings held, and those still to import. The last is a
number only for the suite the server was started with, when it declares where
captured cases go, and otherwise says *not read*: the draft is the suite's
file, and only the suite says where it is. Then the switch, its values, each
marked declared or default, where the recorder writes, and the recordings by
suite. It is the server's own tenant's: another tenant's recorder is no page,
to read or to switch.

**Proposal** (`/proposal/<tenant>/<suite>/`) — the file
[`digline suggest`](suggest.md) wrote, `suite.proposed.toml`, read and never
loaded as a suite: what it declares, each check in the file's order with why
it is there, each value with its mark (*a placeholder: yours to write*, or
*from the assistant, not measured*), the counterexample and the calibration
skeleton. Under them, the command that writes one, without and with
`--model`, shown and never run, because what a model costs is said before
its call; a model `[suggest]` names in a `suite.toml` is asked only with
`--assist`; and, where the file is there, that `suggest` does not overwrite it.
It is looked for where `suggest` writes it: beside the suite's file, or, for
a suite that does not exist yet, in the store's root and the directory the
server runs in, never further. Where there is none, the page says where it
looked. It reads the file alone, no recording, and writes nothing: it takes
no POST. ([ADR 0063](adr/0063-suggest-a-first-suite-proposed-and-never-marked.md),
*Not decided here*, as ruled 2026-11-09)

A refusal reaches the page as the command prints it: another tenant's
recordings, a `setup` given once, a tenant name that is not a name. A suite
other than the server's is no page. **Without `--allow-record` the four views
read and write nothing**, and a page that would write says where the writes
are. With it, the recordings and the recorder carry the two writes
[below](#-allow-record).

## Promotion, and the flag that enables it

`digline view --allow-promote` is the server that promotes. `digline view` is
not, and that is the default.

**The flag is spelled in full, and so is every `view` option.** Other commands
accept a shortened option, `--loc` for `--locale`, but `view` does not. The
Claude Code plugin asks a person before any command carrying
`--allow-promote`, and it recognises the flag by its name. On 0.20.0, `--a`
started the same server and nobody was asked, so now the full word is
the only spelling `view` takes.

The reason is not that the two surfaces should match. It is the reason the MCP
server has no `promote` tool, applied to the same facts: a baseline is an
**approved reference**, the approval is a person's, and a rule about who
decides is not satisfied by a surface that lets a non-person decide, whatever
that surface is called. The default falls on the cheap side of an asymmetry —
forgetting `--allow-promote` costs a restart and the header tells you which
eight characters to add; forgetting a hypothetical `--read-only` costs an
unreviewed baseline, silently. ([ADR 0032](adr/0032-the-second-path-to-an-absent-tool.md))

Without the flag the refusal is an **absence**, in both places a caller looks:
no button on the page, and `/promote` is not a route on the wire. A POST to it
answers `404 no such action`, the same as any unknown path — not `403`, which
would say *you may not* and so imply a someone who may. Both come from one
value, so the page and the dispatcher cannot drift into offering a button the
route rejects.

The Claude Code plugin's hook stays silent on `digline view` and asks a person
about `digline view --allow-promote`. The flag is not a smaller thing than
`digline promote` but a larger one: the same decision, made ambient for every
run in the store for as long as the server is up.

### It promotes for the browser that opens the address it prints

```console
$ digline view --suite suite.py --allow-promote
digline view on http://127.0.0.1:7373/?launch=… — promotion enabled, for the first browser that opens this address — ctrl-c to stop
```

Open **that** address. The server trades the `launch` value for a cookie and
sends you to `/` without it, and from then on `Keep as reference` works
in that browser until the server stops. A POST without that cookie — a
`curl`, a script, an agent's shell, another browser — is refused with `403`.

**The address works once.** Opening it spends the key: the browser gets a
separate secret as its cookie, and the same address opened again is refused.
This matters because the address does not stay in your terminal. A browser
writes the pages it opened into its history file, and the key used to stay
valid there for as long as the server ran. In 0.21.0, a process that read that
file could promote with it. (ADR 0033 §11)

The flag decides whether this server may write. It cannot decide who is asking,
and before this, once a person had started the flagged server, any process of
that user could move the baseline with one POST, and the plugin's hook never
saw it. The key is what closes that. ([ADR 0033](adr/0033-the-server-that-promotes-for-one-browser.md))

- **There is nothing to configure.** The key is minted when the server starts
  and held in its memory — never written to disk, never read from a file or the
  environment, and no option sets or disables it. A key that could be supplied
  would live somewhere every process of the same user can read, and a key that
  could be switched off would become the control nobody reads.
- **It is never in a page.** Every screen answers anybody on the machine, so the
  key only ever appears on the startup line.
- **What changes for you:** restarting the server gives a new key, so an open
  tab or a bookmark from the last start is refused, with a sentence saying why.
  `localhost` and `127.0.0.1` are different hosts to a browser, so stay on the
  one the line printed. **A second browser, or the right one after opening the
  address in the wrong one, needs a restart and the new address**: the old
  address has been spent.
- **Why a `403` here and a `404` on the default server.** On the default server
  nobody may promote, so `/promote` does not exist. Here somebody may, so a
  caller without the key is refused rather than told there is nothing here.
  Same fact, two servers, two truthful answers.

With the flag, `POST /promote` goes through the same `promote_baseline` as `digline promote`,
with the same refusals, and it **checks the `Origin` header**. The form carries
the key of the baseline the page was drawn against, as `--replacing` does on the
command line: if somebody promoted in between — a second tab, a second person on
the same server — the promotion is refused and names both keys rather than
replacing a reference nobody on this page compared against. Binding to loopback is not a boundary: any page
open in the developer's browser can POST to `localhost`. A missing `Origin` is
allowed — that is `curl`, which the launch key refuses instead — and an
`Origin` that is not ours is refused with `403`. The origin check stops a page;
the key stops a process.

A path outside the routes is a `404` and never a file: the view serves pages it
renders and three files of its own, by name, never a path off the disk.

**What one connection can cost the server is bounded.** A promotion form is at
most 4096 bytes. A larger declared `Content-Length` is refused with `413`
before any of the body is read. A length that is not a count is refused with
`400`, and so is a body that ends before its declared length. Every connection
has 30 seconds to send its request and to take its answer. A body that stops
arriving is answered `408`, and headers that stop arriving are dropped.
Without these limits, one caller that declared a large body or went quiet held
a server thread for as long as it liked.

## What a browser may run

Every response carries one policy:

```text
Content-Security-Policy: default-src 'none'; style-src 'self'; script-src 'self'; form-action 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: same-origin
```

`same-origin` lets a form this server served say where it came from, so the
origin check lets it write, and sends no referrer to any other site: a run key
in an address does not leave with a link. A request whose `Origin` is `null`,
as a page opened from a file sends, is refused, and says so.

Styles and scripts come from the server's own files, and nothing is inline: no
`style` attribute, no `<style>`, no `<script>` with a body that runs. A data
block, `<script type="application/json">`, is the one `<script>` without a
`src` a page may carry: a browser does not run it. A test parses every page the
server sends and holds that. It parses rather than searches, because an answer a
model gave can hold the characters `style=`, and the page shows it as text.

**One stylesheet, the report's and the server's.** System fonts, tabular
figures, and a light and a dark theme that follow the system. `digline report`
writes it inline, because a report is opened from disk; the server serves it at
`/static/digline.css` and every page links to it.

**Two scripts are served.** uPlot runs on one page, the answers across setups
for one case, where it draws the chart. digline's own script runs there and on
every page with a form that writes, where it keeps the command line under each
button equal to the form. Every other page carries no script.

| File | Bytes | Licence |
|---|---|---|
| `/static/uPlot.iife.min.js`, uPlot 1.6.31 | 50 312 | MIT, Copyright (c) 2022 Leon Sorokin, `uPlot.LICENSE` beside it in the package |
| `/static/chart.js`, digline's | 3 957 | digline's |

uPlot's own stylesheet, 1 857 bytes, is absorbed into the one sheet. Without
JavaScript every page still reads and every form still writes; what is missing
is the chart, and a command line that follows the form as it is edited.

## The review, one answer at a time

`/review/<tenant>/<suite>/` is the first recorded answer not yet reviewed,
and `/review/<tenant>/<suite>/<id>` one answer, in the order the recordings
list them, by case. The state of the suite links to it with how many are
waiting, and so does the menu. Each answer has a page of its own:

- the question and its context, as the listing prints them, and the answer
  whole, never cut;
- an episode's steps, in order, each tool call with its arguments and its
  result, or a line where the recording holds no result;
- a document the answer cites, where the recording carries one: in the
  question, or as a tool's result in a step. There is no field of its own.

Under [`--allow-record`](#-allow-record) come two buttons, `--good` and
`--bad`, neither chosen, and the name, `--by`. **Each press writes one
answer**, through `import_listing` and `import_elect`, the path
`digline record import` takes, and under each button is the command it runs:

```sh
digline record import --tenant acme --suite eval/suite.py --good cap-… --by 'Ada Lovelace'
```

The press is answered with a `303` to the next answer not yet reviewed, and
that page opens with what the press wrote, **read back from the file**:
*Written: cap-…, --good, by Ada Lovelace.* After the last one it is the
review's first page, which says that none is waiting. *Next, without
writing* goes to the next answer not yet reviewed and writes nothing. An
answer already reviewed is shown as such, *already in the file, --good, by
NAME*, with no button; one that cannot be named says why, in the import's
words. Nothing is ranked or chosen in advance, nothing writes more than the
answer the address names, and the order is the listing's.

**The name is typed once per session.** The first press carries it in the
form; the server keeps it in memory, beside the session the address was
traded for, and every answer after shows it, filled and editable, with
*Reviewing as NAME*. It is in no file, no cookie and no address: started
again, the server asks for it again. It is never read from git or the
environment.

Without `--allow-record` the pages read, show no button and say where the
writes are, and a POST to them gets the `404` any unknown path gets. With
it, a press needs the cookie of the browser that opened the printed
address, from that origin, as every write of the page does.

**What a press writes, and what it does not.** It writes what `digline
record import` writes for one answer: one case in the `cases_file` the
suite's capture declares, a
[reviewed answer](api.md#casereviewed_answer-a-persons-yes-or-no-about-an-answer)
for the source's check with the recorded answer, its input and the yes or
no, and the name as `metadata.reviewed_by`; where the suite declares
`deterministic_output = true`, a `--good` also writes the ordinary case the
command writes. It commits nothing, runs nothing and promotes nothing: the
diff is the review, and the commit the signature. There is no button that
writes every answer waiting, no answer and no button served chosen, and no
ranking. The review is not on the MCP server either: `record_listing`
counts the answers and carries none of them, and no tool writes one
([ADR 0023](adr/0023-capture.md) §4, §9).
([ADR 0066](adr/0066-the-state-of-a-suite-and-a-review-one-answer-at-a-time.md) §2, §3)

**Blind, with the rule, and a second press.**
([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §1 (b), §2, §4)

- **The page is blind.** It reads the recordings and the cases file, and
  nothing of any run: no verdict, score or reason of the judge's, and no count
  one could be read from. An answer chosen with `record import --choose` and
  awaiting a verdict is offered as any other, and a press fills its verdict
  in place, with the command under the button,
  `digline record import --good|--bad ID --by NAME`.
- **The rule.** Above the buttons, the suite's `review_rule`, what a yes
  means in its words; a suite that declares none loads, and the page says
  *This suite does not say what a yes means*. Set it in `[suite]`
  (`review_rule = "…"`) or as `Suite(review_rule=...)`. It is outside
  `config_hash`, and an edit to it after verdicts were given is not detected:
  the text each verdict was given under is the suite's history in git.
- **A no about the whole answer.** On an answer written with `--whole`, a
  box per judged check of the suite, none ticked, sits above the buttons:
  the ones ticked are the `--failing` the `--bad` carries, and its command
  line says them.
- **The second press.** An answer that already has a verdict is shown with
  it, and, under `--allow-record`, offered a revision after you read the
  disagreements: `digline record revise --case ID --good|--bad --by NAME`.
  About one check only the other verdict is offered, since a revision that
  says the same is refused, and once revised there is nothing left to
  offer; about the whole answer, both. The revision is written beside the
  blind verdict, never in its place, and the page reads it back, *Revised to
  --bad: the gate holds this one.*

## `--allow-record`

```console
$ digline view --suite eval/suite.py --allow-record
digline view on http://127.0.0.1:7373/?launch=… — the recorder's writes enabled, for the first browser that opens this address; --allow-promote to promote — ctrl-c to stop
```

The flag serves the page's two writes, and nothing else:

- **The recorder switched on or off** for the tenant, on its page, through
  `switch_on` and `switch_off`, the functions `digline record on` and `off`
  call. The form is served with the values the switch file declares; a field
  left empty keeps what the file has, as a flag not given does.
- **Recorded answers written as cases** with a person's yes or no, on the
  recordings, through `import_listing` and `import_elect`, the functions
  `digline record import` calls. Each answer that can be named has `--good`
  and `--bad` beside it, neither chosen; the person types their own name in
  the form, the `--by` the cases carry, and the page reads it from nowhere
  else. There is no *import all*, nothing is chosen in advance, and nothing is
  ranked. The same write, one answer per press, is the
  [review](#the-review-one-answer-at-a-time)'s, where the name is typed once
  per session.

**Under each button, the command that does the same thing**, with the values
in the form: `digline record on --tenant acme --sample 0.5`,
`digline record import --tenant acme --suite eval/suite.py --good ID --by
'Ada Lovelace'`. The server writes it for the form as served; digline's script
keeps it equal to the fields as they are edited, and without the script it
stays as served. A test parses every line the page serves with digline's own
parser, and runs the form and the command on two copies of one store and
finds them identical.

**A write is a POST, answered with a `303`** to the page that reads what it
wrote, so a reload reads and never writes again. A refusal is the command's
sentence, with a `400`, and nothing written. Like promotion, every write needs
the cookie of the browser that opened the address the server printed, the key
is spent on that first opening, and a request from another origin is refused.
Without the flag there is no form and no route: a POST gets the `404` any
unknown path gets. `--allow-record` does not promote, and `--allow-promote`
does not write the recorder; the two together share one key.

Like `--allow-promote`, it is spelled in full, and the Claude Code plugin asks
a person before a command that carries it.
([ADR 0061](adr/0061-a-local-page-whose-views-other-packages-may-extend.md) §2, §4)

## `--allow-run`

```console
$ digline view --suite eval/suite.py --allow-run --max-cost 0.5
digline view on http://127.0.0.1:7373/?launch=… — partial measurements launched from the page under --allow-run, each stopped above 0.5 USD, for the first browser that opens this address; --allow-promote to promote — ctrl-c to stop
```

The flag serves one thing: a [partial measurement](api.md#a-partial-measurement-run-case-and-samples)
of the suite in force, launched from the page. That is a few cases at the
samples you choose, the run `digline run --case ID… --samples N` makes. It is
refused without `--suite`, because a tenant's pages and a proposal have no
suite to measure, and refused without `--max-cost`. `--max-cost` is refused
without it.

**Under the runs, a form.** It lists the cases the suite declares and does
not hold suspended, a field for the samples, and one for the floor of
agreement, for where those samples cannot reach the suite's own and
`--min-agreement` would be needed. The page never runs the suite. A form
with no case, or with every case at the suite's samples, is refused: that is
a run of the suite, which `digline run` makes and `promote` reads.

**The first press plans and calls nothing.** The page it answers says what
`digline run` says before its first call:

- the calls it plans;
- that this is a partial measurement, and of how many cases;
- what it is likely to cost, *an estimate, not a ceiling*;
- the server's ceiling.

Below them is a field for the count of calls to the target, served empty.
The run starts only when the count typed there is the plan's. The check is
the one the MCP server asks of `acknowledge_calls`, the same function and not
a copy, and a count that does not match is refused in its sentence, with
nothing run.

**The ceiling is the server's.** Every run the page launches stops, between
two cases, once what it has measured it spent is above `--max-cost`. A form
that names a ceiling is refused. Where the ceiling stops a run, the page says
so in `digline run`'s sentence and shows the command that finishes it,
`digline run --suite … --resume KEY`. The page does not run that command
itself, because a resume spends money too.

**One run at a time.** The run goes on in a thread of the server's, and
`/run` says its state. While it runs, a second launch is refused with a
`409`. Once it has finished, `/run` links the run, read alone as `report`
reads a partial measurement. Where there is an earlier partial measurement
at the same samples and configuration, it also links a [diff](diff.md)
against the newest one. It gives no verdict and no exit code, because a
partial measurement decides nothing.

**Under each button, the command that does the same**, with the server's
ceiling in it, for example `digline run --suite eval/suite.py --max-cost 0.5
--case refund-pending --samples 10 --min-agreement 7/10`. `digline run`
and the page plan and make the run through one function.

**The suite's code runs inside `view`'s process.** What it prints reaches
standard error, as it does under `digline run`, and standard output stays
digline's. A refusal, or a crash in the suite's code, reaches the page as a
sentence, never as a connection closed with no answer.

In the list of runs and on a case's page, a partial measurement carries `%`,
the mark `digline list` gives it, and no difference from the baseline. A case
it did not choose reads *not chosen*, never *absent*. `promote` and `compare`
refuse it wherever it came from, the page included.

Like the other two flags, it needs the cookie of the browser that opened the
address the server printed, a request from another origin is refused, and
without the flag a POST to `/run` gets the `404` any unknown path gets. It is
spelled in full, and the Claude Code plugin asks a person before a command
that carries it. It is the first flag of `view` that spends money.
([ADR 0081](adr/0081-launch-and-a-proposals-numbers-changed-from-the-page.md)
§1-§7)

## Views from other packages

A package adds a page by declaring an entry point in the group `digline.views`:

```toml
[project.entry-points."digline.views"]
latency-drift = "acme_views:VIEW"
```

- **The name is the address and the label.** Lowercase letters, digits and
  hyphens. The view is served at `/x/<name>/`, and the menu of every screen
  lists it with the package that declared it beside it. A name that is not one
  of those, or a name two entry points share, stops the server when it starts,
  every offender named.
- **The value is loaded the first time its address is asked for**, never to
  draw the menu. It is an object with one method, `render(context) -> str`,
  that returns the body of the page. `context` is a
  `digline.report.ViewContext`: the directory that holds `.digline/`, the
  locale and the parsed query. The body escapes what it carries, with
  `digline.report.escape`, and carries nothing inline.
- **Read only.** A view answers GET. A POST to its address gets the `404`
  any unknown path gets, and nothing in its context can write.
- **A view that fails** gives a page that names it and its package, with a
  `500`. What it raised goes to the standard error of the terminal that
  started the server, and every other page keeps answering.

The contract is `digline.report.View`, `ViewContext` and `MenuEntry`, and
the group name is `digline.report.views.GROUP`.
([ADR 0061](adr/0061-a-local-page-whose-views-other-packages-may-extend.md) §5)

## What keeps it honest

Every screen is a pure function in `digline.report.pages`, so the tests are
about the page and not about a socket. The recorder's views are pure functions
too, in `digline.cli.recorder_pages`, because the import's structure lives in
`digline.host`, which the report may not import. Two of the tests are
structural rather than cosmetic:

- the comparison page, with the navigation bar stripped out and the sheet put
  back inline where the page links to it, must equal what `render_html`
  produces **byte for byte**. If the page and the exported document ever
  disagreed about a run, that would be a defect and not a difference of medium.
- the server is exercised end to end in a subprocess, for the things only a
  real server can show: that the routes are wired, that a POST from another
  origin is refused, that the default server answers `POST /promote` with a
  404 **and leaves the baseline where it was** — a refusal that only returned
  the right status would prove nothing about the store — and that the flagged
  server answers a POST without its key with a 403, the store read on both
  sides again.

## See also

- [`api.md`](api.md) — the public API
- [`adr/0002-three-worlds-and-where-the-data-lives.md`](adr/0002-three-worlds-and-where-the-data-lives.md) — why the baseline is a reviewed artifact and what may cross a perimeter
