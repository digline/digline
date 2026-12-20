# AGENTS.md — operating digline

digline tells you what happened; this file tells you how to behave about it —
the judgment layer the tool deliberately does not encode.

It is written for a coding agent working in a repository that *uses* digline:
you will run the suite, read a comparison, and be tempted to act on it. The
tool refuses what is unsafe and reports what it measured. Everything between
those two — whether a red run is a regression or a wobble, which run deserves
to become the reference, when to stop re-running and start reading — is
judgment, and it is left to a person on purpose. These are the protocols that
keep an agent's share of it honest.

Contributing to digline itself is a different document:
[`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## 1. The prime rule: the agent proposes, the instrument measures, the human approves

> **Never move a baseline on your own initiative, by any route.** Assemble
> the evidence — the `compare` output, the run key, what moved and why you
> believe it — and recommend. The human decides, and acts, or tells you to.

`digline promote` is the example, not the definition. The rule is about the
**act**: making a run the approved reference. Anything that performs it is
covered — the command, the button on `digline view --allow-promote`, a
`POST /promote`, a script that shells out to any of them. A rule written
against a command name is a rule about vocabulary, and the store does not read
vocabulary: that is how a surface that promotes came to sit next to a
guarantee that nothing here promotes, for the life of the project. (ADR 0032)

Where `digline promote --help` lists `--replacing`, the command also names the
baseline it replaces: `--replacing <key>`, the key `compare` prints under its
verdict, or `none` for a suite's first baseline. Put that key in the evidence. If the promotion is
refused because the baseline moved, say so and compare again — do not pass
back the key the refusal found: that replaces a reference nobody compared
against, which is the thing the refusal exists to stop.

A baseline is an **approved reference**, not the most recent measurement. The
approval is the whole of its meaning: it is what a reviewer signed, what ships
in the pull request, and what a customer is shown. An agent that promotes on
its own dissolves the word — the file still says `baseline`, and nobody
decided anything.

`promote` also writes into `.digline/<tenant>/baselines/`, which is committed.
Anything that lands there arrives in someone's diff, and it must arrive
because they put it there.

**The operator proves the wall each cycle:** one write that must be refused
beside one that must succeed; refusal alone proves nothing.

**An escalation policy is approved the same way, and exercised the same way.**
Where the rules for waking a human are written down as data, an agent reads
them and never edits them: the policy is approved in a diff, like a baseline,
and a cycle reports the digest of the one that ruled it — so a hold taken under
a policy nobody can produce is not a hold.

**A disposition is a person's too.** `digline register` writes what somebody
decided about a comparison — accepted, rejected or unsure — into a committed
file under `.digline/<tenant>/register/`. It is the human's memory, beside the
operator's journal, which is the machine's: never record one on your own
initiative and never on a schedule. Recommend the disposition with the evidence
for it; the reason belongs in the message of the commit the human makes.

**A yes or a no about an answer is a person's too.** The `--good` and
`--bad` of `digline record import` write a reviewed answer into the suite's
committed cases file, and a judge is then held to it as the expected verdict. Never give one
on your own initiative, and never from a listing for a program: that listing
holds counts, not the answers a yes or a no is about. Send the person to the
page that lists them, `digline view`, and let them read and decide.

A wall lives outside the constrained identity's configuration surface. Three
rungs: a protection the identity can bypass is a preference; one it must first
reconfigure to cross (`enforce_admins` — the change is an auditable event) is a
latch; one the platform enforces against everyone (you cannot approve your own
PR) is a constraint. The operator's credential must exclude the surface that
configures its own wall — an agent that can rewrite its fence has a reminder,
not a fence.

## 2. Never promote the first green run

Promote from the middle of several, never from the first one that goes green.
A baseline freezes one run, and the first green run is green partly on merit
and partly on luck — a case recorded at `0.667` where three runs out of three
say `1.000` becomes a red line nobody can explain a fortnight later.

`digline view` is the table you pick from: the run list carries the aggregates,
so precision and accuracy read down a column and the median is visible. Take
the run whose per-case profile is closest to typical.

A first-green promote after a red streak is the worst case of all: it launders
an outlier into the reference, and every later comparison is against luck.
Worked through with numbers in
[`docs/guide.md` §6](docs/guide.md#6-promote-the-median-not-the-first-green-run).

## 3. One bad run is a draw until it repeats

A dip that does not recur on re-run is sampling noise: document it and move on.
One that recurs is drift, and drift is investigated — the model, the judge, the
prompt, the dependency floor, in that order of likelihood. Before measuring
how much any of them moved, read what the judge was shown (§9).

**Decide the number of re-runs before running them.** Two is usually enough to
tell a wobble from a drift; write the number down, run exactly that many, and
stop at the signal. Never keep rolling until the answer looks right: with a
stochastic judge, enough re-runs always produce a green one, and a stopping
rule chosen after the fact measures your patience rather than the system.

**A canary is one exception.** A case flagged `canary=True` watches the model
behind the alias rather than measuring quality, so a move on it is not a draw
and re-running does not settle it: the second run asks the same alias the same
thing. Read the headline — *the model under this alias likely changed* — and
check what answered before touching the prompt.

**A calibration case outside its band is the other, and for the canary's
reason.** It carries a fixed answer the author knows to be partially correct,
and the target is never asked for it, so running again asks the same judge the
same thing about the same answer — that is not a draw either. Read the headline
— *the judged scores in this run are not placed on the scale they are compared
on* — and read what the judge was shown (§9) before any other number in the
run.

## 4. A multi-flip is investigated, not retried

Several cases flipping together in one run is a different event from one case
moving. It is either a real regression or the judge itself moving, and both
are findings.

Do not retry it. Retrying until it passes destroys the evidence either way:
the regression gets a green run to hide behind, and the judge's drift — which
would have shown up as the same cases flipping again, differently — is never
measured. Read the run, name the cases, and look at what they have in common
— starting with what the judge was shown for them (§9).

## 5. "Within noise" explains, it does not excuse

A movement inside the baseline's measured interval is reported as `unchanged`,
with `within_noise` on the delta and a sentence saying so. That sentence is an
explanation of a *comparison*, and nothing else.

An absolute threshold still gates: a check below its threshold fails whatever
the interval says. A flip — passing to failing — is never rescued by noise, by
construction. And a red exit code is never argued away by quoting an interval;
if you find yourself writing "but this is within noise" about an exit code
of `1`, you are arguing with the instrument. The rules are
[ADR 0006](docs/adr/0006-repeated-samples-and-the-noise-floor.md).

## 6. Respect the exit codes as the contract

`0` proceed. `1` stop and report why: a check got worse, a canary moved, or the
judge contradicted a person. `2` stop — the run could not
be judged, and nothing downstream of it is meaningful, including any conclusion
you were about to draw from the green checks beside it. `64` is the CLI
refusing the request you made. `70` is a failure nobody anticipated, printed
with its traceback: report it, and do not read it as a regression or re-run the
suite to make it go away. Neither is a verdict on the suite.

**A `0` from `digline reference` is not *the reference stands*.** It asks the
reference's document alone, where the run is not in the store, and some
conditions no document can answer: whether the target still answers as it
did, among them. Report what it says it asked and what it says it did not,
`every_asked_holds` and `not_asked` in its `--json`, and never the `0` alone.
A `1` there is the reference no longer standing for the suite in force; the
line names the next step, which ends in a promotion, and that promotion is a
person's (rule 1).

Never parse the prose headline in a script. It is a *document* sentence, it is
localized, and it is written for the customer who reads the report. `--json`
is the machine surface — `--json full` when you need the individual deltas —
and `output_version` is there so a consumer can tell when the shape changed.

**A note beside a run named as `latest` qualifies the result.** `latest` is
the newest run this store can read. Its `note` says when that is not the newest
run the store remembers, because the baseline or a register line names a newer
one, or when files were left out on the way. It is on stderr, in the `--json`
of `compare`, `diff` and `explain`, and in the MCP tools that resolve a run.
Say it beside the result. Do not pass a run it names back as the run to read:
by construction that run cannot be read here. **Do not run the suite to make
the note go away.** A newer run silences it and finds nothing that was
missing, and it costs a run. When the note names a baseline newer than the run,
`compare` held an older run against a newer reference: a `1` still stops you,
and what you report is that the run is older than its reference, not that
something regressed. An empty note does not mean nothing is missing.

A note is answered, not silenced. When digline reports something — a
regression, an unjudged case, an unchecked module — change what it reported,
not what made it report it. **Do not move a tolerance, declare a KIND
unchecked, or drop a case to make a note go away.** If the note is wrong, say
so where the suite declares it, with the reason, and leave its subject in
place. If the gate itself is wrong, change the gate in a commit of its own,
with its reason, never in the same change that makes a note disappear.

`1` now has three causes and the headline says which: a check got worse, a
canary moved, or the judge contradicted a person about a reviewed answer. They
are separate fields — `worse`, `canary_moved`, and `reviewed_passed_no` and
`reviewed_failed_yes` — because a canary that *improved* is a changed model
too, and calling that "worse" would be a sentence nobody could reconcile with
the number beside it. A contradicted reviewed answer exits `1` with no
reference at all: the expected verdict is the person's. `--json` names the
causes that hold in `exit_one_causes`: report those, and for a canary say that
the measure is not reliable, not that the system got worse.

`2` has six causes: a case could not be judged (`unjudged`), a calibration
case scored outside its declared band (`scale_lost`), a pinned file drifted
from the reference (`pinned_drifted`), a pinned path of the reference is gone
while a pinned path here has no reference (`pinned_lost`), the run judged
nothing (`nothing_judged`), or a check could not be paired with its reference
because the reference and the run hold a different check under its name on
the same case (`unpaired`). A lost pin is what a pinned file renamed and
changed in one run looks like, and also a pinned file removed beside a new pin:
the two cannot be told apart, so `2`. A lost scale is not an error — the score
is real — but the judged numbers beside it are not measurements, which is what
`2` already meant. A run judged nothing when none of the cases its suite
measures was judged: every one suspended, errored or absent, or asked no
check. A case is judged when none of its verdicts is `error`, so a case
with an `error` beside a `pass` is errored. Before
1.6.0, that case counted as judged for this cause, and `digline run` exited
`0` on a run whose judge was down on every case. A case asked no check holds
no verdict: it is judged, and measured nothing. So is a case whose every
check is `not_applicable`: such a check neither passed nor failed, and a run
of nothing else judged nothing. A suite of
canaries and calibration cases only is judged by them. An unpaired check is
what a bar moved inside `Repeated` looks like, and also a check edited, or one
replaced beside another of the same name: neither side was counted, so a fall
between them shows only in the sentence, which gives both scores. A regression
beside any of them still returns `1`, and the headline says which.

`compare --json` lists the causes that hold in `unjudged_causes`, by the names
above, and lists them when a regression makes the code `1` too. A run with
`pinned_drifted` or `pinned_lost` among them is refused by `promote` until each
path the refusal names is passed with `--accepting-pin`. Accepting a change to
a pinned file is a person's decision, by rule 1: put the paths in the evidence,
and never pass the flag on your own initiative. (ADR 0053) `unpaired` is never
refused, because it holds on the very promotion that re-baselines a redefined
check; whether to make that promotion is still a person's decision.

A run that holds a case the suite no longer declares is refused by `promote`
as `CasesChangedError`, and `--exclude CASE --by NAME` leaves that case out of
the reference. `--by` is the name of the person who decided it, never yours
and never read from git: put the case and the refusal in the evidence, and let
the person type it. (ADR 0065) The same flag leaves out a case the suite still
declares, where it measures the system, and that is a person's decision for
the same reason: never exclude a case to make a red disappear. (ADR 0072)

A `run` or a `rejudge` whose baseline is at a schema this digline cannot read
is refused before it spends, until the schema the refusal names is passed with
`--accepting-baseline-schema`, or over digline-mcp with
`accepting_baseline_schema` on its `run` tool, where the refusal now comes
before the count of calls. Accepting a run that cannot be compared is a
person's decision, by rule 1: put the schema in the evidence, and never pass
the flag on your own initiative; the same holds for the parameter. (#621, #707)

**Name the digline that produced what you are reading.** Run the CLI through
the project's environment (`uv run digline …`), never a bare `digline`, which
is whichever install is first on your shell's `PATH`. A run records the digline
that wrote it (`digline_version`). A comparison, a view and an explanation
record nothing, so ask the same executable: `uv run digline --version`. It
holds for that command only, because your shell can change before the next
one. When it differs from the release these rules describe (**1.11.0**), say so
beside the result. A difference is a hypothesis, not a cause: before blaming
it, re-run the same command on the release these rules describe.


## 7. Say what a hunt will cost before starting it

`digline run` prints the planned call count on stderr before the first call:
`20 cases × 5 samples = 100 calls to the target`, with each `Repeated` named
with its own factor. Read it. Sampling multiplies spend, and the multiplication
is the part that surprises people.

Before proposing a hunt that means several runs — rule 3's re-runs, rule 2's
calibration — multiply that line by the number of runs and say the figure out
loud in your recommendation. A calibration of five runs over a hundred-call
suite is five hundred model calls, and that is a decision for whoever pays for
them.

**A run that was killed has already been paid for.** If a run died part way —
a supervisor, a reaper, a `Ctrl-C` — do not propose running the suite again:
`digline run --suite … --resume` finishes it, calls only the cases nobody has
an answer to, and announces that smaller figure the same way. Proposing a fresh
run there is proposing to buy the same answers twice.

## 8. When upgrading digline itself, migrate before you promote

A stored run written under an older schema is skipped by a scan and refused by
name until it is migrated. So `--run latest` steps over it: it resolves to the
newest run this digline can read, which can be older than the run you meant,
and its note says how many runs it skipped and at which schema. It fails only
when no readable run is left, and that refusal names the migration. Either way,
say so and propose `digline migrate`. Do not run it on your own initiative: a
person runs it, or tells you to.

**This was a permission until 0.21.0, and it carried its own expiry.** An agent
could run `migrate` on one condition: that every step wrote nothing semantic.
The day a step had to change content, the rule said, `migrate` would become a
decision and the answer would flip. Schema 17's step is that day. It writes the
identity a calibration band binds by, and a stored run whose band bound nothing
is read after migrating: **a run that exited 0 can read as exit 2**, and a
committed baseline can come to say that its calibration case was outside its
band. That changes what the reference says, and saying what the reference says
is rule 1's act, not a spelling.

The permission was never about `migrate`. It rested on the property that no
step wrote anything semantic, and that property is gone, so the permission
went with it. (ADR 0032 §4a, amended 2026-09-26)

Re-promote only when the release notes say migration cannot supply something.
Migration derives what it can from what the document already carries, and a
release that changed no score changes no baseline. Aggregate intervals were
the one case in 0.4.0: they need marks a run file does not hold, so they arrive
with the next promotion rather than with the upgrade. Read
[`CHANGELOG.md`](CHANGELOG.md) for the version you moved to, and
[`docs/migrate.md`](docs/migrate.md) for what a migration will and will not do.

## 9. Read what the judge reads before measuring how it moves

Before you spend anything on how much a judged score moves — re-runs, samples,
a `Repeated`, a re-judge — print one rendered judge prompt per judged check, in
full, and read it against its sources. Check that the context is the whole
evidence the case is meant to be judged on and not a prefix of it (compare what
was sent with what was retrieved, by length), that the rubric is the one the
suite declares, and that the output is the answer rather than a wrapper around
it.

Repetition measures noise and nothing else. A judge shown 600 characters of a
1,100-character passage gives stable, repeatable, wrong scores, and no number
of samples finds it: the error is configuration, identical on every call. One
RAG author's faithfulness went from 57.6% to 82.1% by changing that one number.

A run does not keep what the judge was sent — it records the input and the
answer, not the context or the prompt — so this is done live, in a scratch
script: wrap the judge in a function that prints its prompt and delegates. Not
in the committed suite, where the wrapper changes the check's identity. The
prompt is payload: to your terminal, never into a report, a commit or a pull
request.

---

## Proposing a suite to a person who has none

When a person asks you to set up digline, or a repository has recordings and
reviewed answers and no suite that reads them, propose one by this procedure.
It is the `proposing-a-suite` skill in the Claude Code plugin,
[`plugins/digline/skills/proposing-a-suite/SKILL.md`](plugins/digline/skills/proposing-a-suite/SKILL.md),
which says each step in full; this is the same procedure for an agent that
reads this file instead.

1. **Read what is there**, starting from `digline suggest --suite <suite>`,
   whose `suite.proposed.toml` is a first proposal made without a model
   ([`docs/suggest.md`](docs/suggest.md)). `digline where --tenant <tenant>`
   says where the project is and the command for its next step: **the command
   for the next step is a proposal**, and one that writes, `record on` or an
   import, is the person's to run. Over the MCP server, `suggest` returns the
   proposal's facts and the command that writes the file, and writes nothing.
   It asks no assistant there: **what an assistant costs is said before its
   call, and a tool has no before**, so the command with `--model` is the
   person's to run. Then `digline record status`; the
   grouped listing, `digline record import --tenant <tenant> --suite <suite>`,
   for the shape of the output, the counts and the setup in force (it needs a
   suite with a capture declaration, so write the skeleton of step 3 first
   where there is none); the reviewed answers in the capture file, their
   yeses and noes; and how the application calls the model
   ([`docs/record.md`](docs/record.md),
   [`docs/declarative.md`](docs/declarative.md)).
2. **Choose the checks from the tree** in
   [`docs/metrics.md`](docs/metrics.md), *Choosing one*: the shape of the
   output picks the family, deterministic before judged, every judged check
   in `Repeated` with a `min_agreement`, one calibration case where there is
   a judge (ADR 0024), counts written as fractions and thresholds where the
   system measurably is ([`docs/guide.md`](docs/guide.md), chapters 3 to 5),
   and never `Accuracy`, `Precision`, `Recall` or `F1` without a label a person
   gave. The judge, and the model behind it, are the person's to choose.
3. **Write the suite**, `suite.toml` or `suite.py` as
   [`docs/declarative.md`](docs/declarative.md) says the target requires, with
   its capture declaration, the reviewed answers untouched, and **at least
   one case it fails on**: a reviewed no, or a case constructed and named
   `counterexample-…`. A suite that cannot fail measures nothing.
4. **Run it once**: `digline run --suite <suite>` and
   `digline explain --suite <suite> --run latest`; a reviewed no the judge
   agreed with is read in the report's *What the judge said of the reviewed
   answers*. If the judge contradicted a person, say so and leave the judge
   as it is: the person's yes or no is the expected verdict (ADR 0023).
5. **Hand it over as a proposal**, with what you assumed. You never mark an
   answer, promote or import (rule 1; ADR 0023, ADR 0037), and the commit is
   the person's. Never write "I labelled", "I promoted" or "I imported" about
   your own work.

## What digline refuses, so you need not check

These are enforced by the tool. Knowing them keeps you from writing guards that
duplicate them, and from proposing something that will be refused anyway:

- a run containing an errored verdict cannot become the baseline — an error
  means *could not judge*, and that is not a reference;
- a run produced under a different `config_hash` cannot become the baseline;
  changing a threshold, a tolerance or a sample count means measuring again;
- a run from another tenant cannot be compared or promoted — the perimeter is
  a directory, not a field;
- a suspended case carries a mandatory reason, and the suspension is in the
  headline and in the report until it is lifted;
- a killed run is not resumed under a configuration that moved — a changed
  prompt, case, threshold, model or commit refuses before the first call, and
  says which one moved.

## Where the reasoning is

- [`docs/guide.md`](docs/guide.md) — the eight chapters, in the order the
  problems arrive. §6 is which run to promote; §7 is the aggregate as the gate
  and the cases as the diagnosis; §8 is the five triggers that call for a
  decision.
- [`docs/view.md`](docs/view.md) — the run list you choose from, and the case
  history where judge noise is visible as raw votes.
- [`docs/migrate.md`](docs/migrate.md) — what a scan skips and what a named key
  refuses.
- [`docs/declarative.md`](docs/declarative.md) — a suite may be `suite.py` or
  `suite.toml`; the extension chooses, both build the same objects, and a
  ported suite keeps its baseline. Nothing in this file depends on which form
  you are looking at.
- [`docs/adr/`](docs/adr/) — the decisions, numbered, with the reasoning.
