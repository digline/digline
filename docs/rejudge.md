# `digline rejudge` — judging stored answers again

Change the judge, or the rubric, or a threshold, and you want to know what the
*same answers* would have scored. Until 0.10.0 the only way to find out was to
pay the target for answers nobody doubted.

`rejudge` reads a stored run, replays the answers it recorded through the
**current** suite, and writes a run that says where the answers came from.

```console
$ digline rejudge --suite eval/suite.py --run latest
digline: 12 cases × 1 recorded answer = 12 answers replayed; no call to the target
2026-09-11T14-02-55-018244-00-00-6f2a1c4e5b7d9a01
```

*From 1.7.0*, `--run latest` is the newest run that measured the suite: a
re-judge and a partial measurement are stepped over, and the newest of each
is named on stderr, *"a newer re-judge exists: KEY"*. So a second `rejudge
--run latest` judges the run that measured again, not the first re-judge,
and `compare --run latest` after a re-judge compares the run that measured. A
re-judge is read by the key `rejudge` prints
([ADR 0076](adr/0076-a-partial-measurement.md) §3).

**`--root`** names the root, the directory that holds `.digline/`, where the
stored run is read and the new one written. Without it, the root is the
working directory, or, where a `digline.toml` at the repository's top declares
roots, the declared root the command was started in, or the only one the file
declares ([where digline lives in a
repository](repository.md)).

## First, the suite has to record

Nothing is recorded unless the suite asks, and a run already produced cannot
gain answers nobody kept:

```python
suite = Suite(
    tenant="acme-bank",
    environment="staging",
    name="qa",
    assertions=[...],
    cases=[...],
    record_responses=True,
)
```

One line in `[suite]` for a data suite. It does **not** change `config_hash`, so
turning it on costs no baseline and no re-promotion — recording changes no
score, pairs no verdict differently and moves no bar.

What lands in the run file, per case and per sample: the answer, the rendered
prompt that produced it, the steps it took where there are any, and what it
cost in money, in milliseconds and in tokens.

A replay's own bill says what the *replay* spent: its target line is a zero,
because it called no target, and its judge line is real, because the judging is
what a replay pays for. The recorded `cost_usd` it replays still feeds a
`CostBudget` — that is why it rides the record — and it never becomes this run's
total (ADR 0025 §3).
The prompt is recorded because most assertions that call a model read it — a
stored answer with no stored question cannot be judged again.

To tell whether a stored run recorded, look at its cases. There is no flag
restating what the data already shows: a case that recorded carries a
`responses` list, one entry per sample, each with its `output`, and a run that
recorded nothing has no `responses` key at all.

`output` is always a string, and `kind` beside it says which: `text` is the
answer as it was, while a `structured` answer or a `conversation` is stored as
**JSON text** inside that string, compact and with sorted keys, so the same
answer always gives the same bytes. A program reading the file decodes it once
more, with `json.loads`, as digline does when it replays the run; a string that
reads as `{"total":3}` is a structured answer only where `kind` says so. A redacted document of a run
that did record keeps one `{"withheld": true}` per sample, so the count
survives. `{"oversize": true}` is an answer the recorder refused over the
ceiling described below.

## Why not a cache

The field's usual answer to this is a response cache: a hidden directory, keyed
by something like the request, consulted before the provider is called. It is a
good engineering trade and a bad instrument. A cache returns an old answer *as
though it were a new one* — nothing in the resulting document says the model was
never asked, so a suite can go green against answers produced by a model that
has since been replaced.

A re-judged run says so, in the document, in the headline sentence, in
`compare --json`, and on the report a customer reads:

> The answers in this run were replayed from a stored run, not measured: the
> target was not asked anything.

## What it carries, and what is fresh

| | |
|---|---|
| the judge's configuration | **measured now** — the judge really ran, and it is what is under examination |
| the target's configuration, the artifacts | **carried from the source** — they describe the system and the prompt that produced these answers |
| `created_at`, `git_commit`, `digline_version` | fresh: this evaluation is happening now |
| `config_hash` | the current suite's — the rules moving is the point |
| `rejudged_from` | the key of the run the answers came from |
| `rejudged_from_suite` | the suite that run is of, where it is [another's](#another-suites-answers-from-suite); absent otherwise |

**A rejudge always judges the whole run, never some of its cases.** The judge's
configuration above is measured now and is one for the whole document, so a
verdict carried over from the source would sit under a judge that did not give
it (ADR 0015 §6).

**What is still owed: the document records where an answer came *from*, and not
whether anything real produced it.** `rejudged_from` separates *replayed* from
*measured now*, which is the distinction this page is about. It does not
separate *measured against a real provider* from *measured against a stand-in*:
a run driven by a fake client is measured now, so the field is absent for it
exactly as it is for a live run.

Nothing else answers it either. A target's `config` records **what it sends, and
only that** — which is correct, and is precisely why the document cannot say who
answered: an injected stand-in is invisible there, so a faked run writes the same
`target_config` as a live one, `resolved_model` included. `DIGLINE_LIVE` is an
example convention, read in a suite to choose a client, and it reaches no
document.

A record is owed for it, unnumbered here on purpose: it would add a field to the
run document, which is a published format under `SCHEMA_VERSION`, so it is an
ADR before it is code. `rejudged_from` is the shape to copy — a run that declares
where its answers came from, so that, in this page's own words, no reader and no
pipeline can mistake one thing for another. Until it exists, the one place that
needs the answer — `RELEASING.md` *After the tag*, step 5 — keeps a named
exception instead of a rule.

## What a check reads in a replay

The answer a check is handed in a replay is rebuilt from the run file, and
**`Response.metadata` is not in the run file**: what a target put there lives
in the process that ran it. So in a replay `metadata["response"]` holds only
the trajectory that was recorded, and nothing else:

| | in the live run | in a replay |
|---|---|---|
| `output`, `input`, `cost_usd`, `latency_ms` | the target's | as recorded |
| `metadata["response"]["tools"]`, `["tool_calls"]`, `["finish"]`, `["steps"]` | the target's | as recorded, and absent where nothing was recorded |
| any other key of `metadata["response"]`: the token counts and `model` that `ProviderTarget` copies there, `resolved_model`, a key of your own | the target's | **absent** |
| `unpriced` | the target's | `None` |
| `metadata["case"]`, `expected`, `context` | the case's | the case's, read from the suite as it is now |

**Decided and not built yet:** [ADR 0077](adr/0077-named-timings-inside-a-sample.md),
accepted on 2026-12-09, records `metadata["response"]["timings"]` and hands it
back in a replay as it was recorded, never measured again. Every other key of
your own stays absent, as the table says.

*Noted 2026-12-09, from 1.7.0, the paragraph above kept as written:* built.
In a replay `metadata["response"]["timings"]` is the mapping the answer
recorded, absent where it recorded none, and a re-judge's summary of the
declared names is computed from it: its report says the timings are the ones
the run it replayed recorded.

A target that reported no trajectory hands its checks an empty
`metadata["response"]` in a replay. A recorded call comes back with its
`arguments` as the JSON text the run file holds, and with `result` and
`status` beside them, so a check of your own that reads the calls reads them
as `ToolCalledWith` does, decoding the text.

**A check that reads a key of its own from `metadata["response"]` finds it
missing in every replay.** `rejudge` refuses a replay before a judge is paid
only for the checks digline ships that read a trajectory, by type; it cannot
know which key a check of yours reads. Write such a check to return an error
where the key is absent, never a pass: then a replay says it could not judge
the answer, rather than a green nobody measured.

## A round on the reviewed answers alone: `--reviewed`

A rubric corrected for one reviewed answer can
move the verdicts of others, and finding out used to cost a whole run.
`--reviewed` judges again the run's reviewed answers, and nothing else, under
the suite as it is declared now
([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §1 (d)):

```console
$ digline rejudge --suite suite.py --run latest --reviewed
digline: tenant 'acme' · 0 cases × 2 recorded answers = 0 answers replayed; no call to the target; 2 reviewed answers judged 4 times, with no call to the target
digline: judge: not recorded
digline: Read against 2026-11-22T09-51-38-661487-00-00-aafc62e73f5856a4, the run this was re-judged from, on 2 reviewed answers in both.
digline: llm_rubric changed since that run, its rubric or another of its settings; verdicts paired by name.
digline: no-bad · llm_rubric: passed → failed, toward the person.
2026-11-22T09-51-39-013412-00-00-db72ae11bf322317
```

The lines come from the suite of `tests/test_rejudge_reviewed.py`, whose judge
is a function, which is why the bill says the judge is not recorded, and whose
rubric was edited between the run and the round.

- **No target is called, and no recorded answer is needed.** A reviewed
  answer carries its answer in the declaration, so the suite does not need
  `record_responses` for this round. A reviewed answer the run holds and the
  suite no longer declares is refused by name; one the suite declares and the
  run does not hold is not the run's, is not judged, and is counted on
  stderr. A run with no reviewed answer is refused.
- **Still whole.** The round judges every reviewed answer the run holds, never
  some of them, so the line above holds for it too.
- **It is read with `digline explain`, and `compare` refuses it** with `64`.
  The round measures the judge against a person, and a reference measures the
  suite. `explain` reads it alone, whether or not the suite has a reference, and
  exits `1` where the judge contradicts a person, `2` where it could not judge
  an answer, `0` otherwise. A round written before 1.11 does not say it is one:
  `explain` exits `2` on it if the suite has other cases.
- **It writes a run that declares `rejudged_from`** and `rejudged_only:
  "reviewed"`, and like every replay it
  is not promotable ([ADR 0015](adr/0015-the-recorded-output-and-the-declared-re-judge.md)
  §7, below).
- **The two rubrics, compared.** At the end the round says what it changed
  against the run it was made from. A rubric's text is part of its check's
  identity, so a corrected rubric is a new check to `diff`; here verdicts are
  paired by **check name and case** instead. Each check the person said
  something about is said changed or unchanged; each held-in reviewed answer
  whose verdict changed is named, with its check and whether the change moved
  toward the person's verdict or away; a held-out one is counted and never
  named. A check whose **type** changed is not paired, and says so, and
  neither is one whose type the source run did not record: a run written
  before schema 25 records none, and the line says *the type of the run it was
  re-judged from is not recorded*. *Changed* means the check's identity moved:
  its rubric, or another of its settings, such as the judge it names.
- **Read again later.** `digline explain` of the round reads the run it was
  made from and prints the same lines, its `--json` carries them as the
  `rubrics` tally, and the report has a section of its own
  ([explain](explain.md#a-re-judge-against-the-run-it-was-made-from)).

## Another suite's answers: `--from-suite`

Two suites that measure two aspects of one output, whether a reply is correct
and whether it keeps to a policy, declare the same cases and the same target,
and each `digline run` pays the target for itself. `--from-suite` judges with
one suite the answers the other recorded:

```console
$ digline rejudge --suite eval/policy.py --from-suite correctness --run latest
digline: the answers are those of 2026-12-20T09-12-40-018244-00-00-6f2a1c4e5b7d9a01 of suite 'correctness', paired by case id. The target's configuration and files were checked against that run's.
```

No test replays the lines above: they show the form of the answer. The option
takes the **suite's name**, the one it declares, and not its file: what is read
is a stored run, so the other suite is never loaded. `--run` is a key or
`latest` **of that suite**, in the same tenant and under the same root
([ADR 0083](adr/0083-rejudging-another-suites-recorded-answers.md)).

**The two suites must ask one target, and digline checks what both recorded.**
- The configuration the target of `--suite` declares is compared with the one
  the run recorded, and the files `--suite` has under test with the files the
  run had. A value, a key or a file that differs is refused: the answers would
  be another system's.
- What one side did not record is not a difference. It is **your word**, and the
  run, `compare`, `explain` and the report say *declared, not verified*. A
  target that is a plain function declares no configuration, so its
  configuration is always your word, and so is that of a target which learns
  it from the answers.
- A `base_url` is never compared in clear, so a configuration that holds one is
  your word too. What the provider said answered is not read: the target of
  `--suite` has made no call.
- **That two cases of one id ask one question is your word always.** A run does
  not record a case's variables, so nothing can check it.

**What it writes** is a run of `--suite`, over the cases `--suite` declares. A
case the other suite alone asked is not read. Beside `rejudged_from` it holds
`rejudged_from_suite`: the other suite's name, and what was checked. Everything
else is as in the table above, and so is what every reading does with a
re-judge: it is not promotable, `latest` steps over it, no reading says that its
cases changed or names the ones it lacks, and deleting the run the answers came
from deletes it, in this suite's directory.

**The bill.** The target's line is zero calls and the judge's is what it spent.
A `CostBudget` or a `LatencyBudget` of `--suite` judges what the answers cost
and took when they were recorded, since they are the same answers.

**What makes no sense is refused with 64, before a judge is paid:**
- `--from-suite` naming the suite of `--suite`, which is `rejudge` without it;
- `--from-suite` beside `--reviewed`: a round on the reviewed answers compares a
  check with itself, corrected, and two suites' checks that share a name are
  two checks. No reading compares their rubrics;
- a suite with no run, a key that suite does not hold, or a name that is not one;
- another system's answers, as above;
- each of the six refusals below, a case `--suite` declares and that suite never
  asked among them.

The run is written under the environment `--suite` declares, and nothing
compares it with the environment the answers were recorded in.

## The six refusals

Each one arrives before the first judge is paid, and each names what is missing.
They are the refusals of a replay of recorded answers; `--reviewed` reads none,
and its own refusals are in the list above, beside the tenant's, which
every replay shares.

1. **The stored run recorded no answers.** Recording is opt-in, so this is the
   ordinary first encounter: set `record_responses=True` and run it again.
2. **A case has no recorded answer.** A case added since the run was produced
   cannot be re-judged from it, and judging the rest would be a narrower
   measurement carrying the declared suite's name. A
   [calibration case](api.md#casecalibration-watching-the-judges-scale) is
   the exception: it carries its own answer, never records one, and is re-judged
   from its declaration exactly as a live run judges it.
3. **An answer is withheld or over the size ceiling.** A partial replay is a
   weaker measurement claiming to be the declared one — the rule the driver
   already applies when one call of a sampled case fails. The ceiling is 65 536
   characters per field, and over it the run records neither the answer nor the
   prompt rather than half of either: a clipped answer re-judged produces a
   score that looks like every other score.
4. **The sample count does not match.** A replay at one count over a run taken
   at another is a different measurement wearing the suite's name.
5. **The suite judges a trajectory and the run recorded none.** `tools_called`,
   `tool_called_with`, `subsequence`, `before`, `never`, `max_steps` and
   `EachStep` read the steps taken on the way to the answer, and a run produced
   before trajectories were recorded — or by a target that
   reports none — carries nothing for them to read. This one is a refusal rather
   than an errored check on purpose: an errored check is a declared gate quietly
   becoming a row nobody gated on, which is the thing recording the trajectory
   was for. Produce a new run with a target that reports one.
6. **The stored run is a partial measurement.** A run of `run --case` or
   `run --samples` is not a run of the suite, and a re-judge of one is
   written as a run of the suite. Where the selection covered what the suite
   asks, every case it does not set aside or each case at the suite's count,
   the answers were all there, and in 1.7.0 and 1.7.1 the re-judge judged them,
   carried no mark, and `compare` accepted it where it refuses the run the
   answers came from. Re-judge a run of the suite, or read the partial
   measurement against another run with [`digline diff`](diff.md)
   ([ADR 0076](adr/0076-a-partial-measurement.md) §3).

## A replay is not promotable

```console
$ digline promote --suite eval/suite.py --run 2026-09-11T14-02-55-… --replacing …
digline: ReplayedRunError: run … was judged from the recorded answers of …,
not from the target.
```

A replay has **zero target variance** by construction: the answers are fixed, so
the interval it records is the judge's wobble alone. Promoted, it would become
the reference every future real run is measured against — and a movement is
judged against the *baseline's* interval, so every ordinary wobble of the target
would then read as a movement beyond the noise. A replay promoted as a reference
is a noise floor measured without the noise.

It is the fourth condition on promotion, beside the three that were already
there: the tenant must be the perimeter, the configuration must match, the run
must have judged every case — and the answers must have been measured.

## Measuring the judge: `--judge-samples`

A replay holds the answers still, so it is the one place the judge's own
variation can be measured without the target's mixed in:

```console
$ digline rejudge --suite eval/suite.py --run latest --judge-samples 5
digline: 12 cases × 1 recorded answer = 12 answers replayed; no call to the target; each recorded answer is judged 5 times by faithfulness
digline: the judge's own range on these answers is at most 0.100000 across 5 judgements (faithfulness, answer 1 of case refund-policy); the calibration case half-supported scored 0.500000, inside its declared band 0.300000–0.700000
2026-09-17T09-12-40-…
```

No suite on this page produces the lines above, and no test replays them. They
show the form of the answer: the judge behind `faithfulness`, and the model that
recorded the answers it judges again, are not named here.

Each judged check — `KIND = "judged"`, read through `Repeated` — asks the judge
M times per recorded answer, in call order. Checks nothing judges run once, as
always.

**What each verdict records does not change.** An answer contributes its first
judgement — the first, in call order, that returned a score — exactly as a plain
replay does, so a `--judge-samples` replay and a plain one of the same run carry
the same scores, and comparing the two isolates the flag. The rest is
measurement, in each judged verdict's metadata:

| key | |
|---|---|
| `judge_samples` | M |
| `judge_errored` | judgements, across the case's answers, that returned no score |
| `judge_min`, `judge_max` | the lowest and highest score of **the one answer** whose judgements spread widest |
| `judge_answer` | that answer's position, from 1; on a tie, the lowest |

Both bounds come from one answer on purpose: a minimum on one answer and a
maximum on another describe two different questions, not an unstable judge. A
judgement that errors is counted, not escalated — it is the instrument's fault,
not the case's, and its chance grows with M. An answer with no scored judgement
at all is unjudged, as it would be anyway.

**Never on the noise floor.** The floor `compare()` reads is computed from the
baseline's own samples — their standard deviation for a check that declares a
width, their range for an aggregate — and the judge's range never reaches it; a
`--judge-samples` replay is not promotable, like every replay.

**Never without the scale.** A judge that has gone binary is *more* repeatable:
every answer at 1.00, every time, is a range of zero. So the sentence always
carries the calibration result beside the range, and a suite with no
[calibration case](api.md#casecalibration-watching-the-judges-scale) is told
*this suite declares no calibration case, and a judge that has lost its scale
reads as perfectly repeatable*. The sentence is printed by `rejudge` on stderr,
and is `judge_reading` in `--json`; later reports of the run do not repeat it.

**And never the range without saying it is a floor.** A replay measures the
judge on *recorded* answers, and what a store holds is what was produced,
parsed and kept — not a sample of what a live run yields. So the sentence ends
*measured on recorded answers, which are not a sample of what a live run
produces, so this is a lower bound on the judge's range in production*. On one
real suite the gap was four to five times; the figure stays the right one to
print, and what the clause adds is what it does not cover
([ADR 0024](adr/0024-the-judge-as-an-instrument.md) §5.6). It is absent where
no range was measured: there is nothing to bound.
The run records the count as `judge_samples`. Reasoning in
[ADR 0024](adr/0024-the-judge-as-an-instrument.md) §5.

## Where the answers stay

In `.digline/<tenant>/runs/`, which is gitignored. They do not leave:

- `digline report --redacted` and every MCP response carry the verdicts and not
  the answers. No `Disclosure` releases them, and none can be added — a judge's
  `reason` is already withheld *because it quotes the output*.
- `digline promote` strips them. `baselines/` is committed, and a reference of
  verdicts has no business carrying the model's answers into a git history.

## See also

- [`api.md`](api.md) — `Suite.record_responses`, and what a re-judge needs
- [`adr/0015-the-recorded-output-and-the-declared-re-judge.md`](adr/0015-the-recorded-output-and-the-declared-re-judge.md) — the record
- [`adr/0002-three-worlds-and-where-the-data-lives.md`](adr/0002-three-worlds-and-where-the-data-lives.md) — the payload stays where it is born
