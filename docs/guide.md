# Working with digline

Eight chapters in the order the problems actually arrive. Every file on this
page is a file you can run, every result in a terminal block came out of running
them unless the text beside it says otherwise, and a test replays the whole
sequence top to bottom on every build — so if the page and the tool ever
disagree, the build is what breaks.

1. [A baseline is a photograph](#1-a-baseline-is-a-photograph)
2. [The judge's noise: one run, two runs](#2-the-judges-noise-one-run-two-runs)
3. [Sampling, and fractions](#3-sampling-and-fractions)
4. [Measuring the tolerance, and when a check is not a gate](#4-measuring-the-tolerance-and-when-a-check-is-not-a-gate)
5. [The threshold goes where the system is](#5-the-threshold-goes-where-the-system-is)
6. [Promote the median, not the first green run](#6-promote-the-median-not-the-first-green-run)
7. [The aggregate gates, the cases diagnose](#7-the-aggregate-gates-the-cases-diagnose)
8. [Keeping it alive: five triggers](#8-keeping-it-alive-five-triggers)

Three files to start. They live in one directory and nothing else is needed.

```python
# app.py
"""The system under test, and the judge. Both would be yours."""

ANSWERS = {
    "where-is-my-order": "Order 4821 ships Thursday. — Northwind Support",
    "how-do-i-return": "Any item, within 30 days, unused. — Northwind Support",
    "is-it-waterproof": "Rated IPX4: splashes yes, swimming no. — Northwind Support",
}


def reply(question_id: str) -> tuple[str, float]:
    """Your model call. Canned, so this page needs no key."""
    text = ANSWERS[question_id]
    return text, 0.004 + 0.001 * len(text) / 100


def judge(prompt: str) -> float:
    """Your judge model. Steady, for now."""
    return 1.0 if "Northwind Support" in prompt else 0.4
```

```python
# rules.py
"""The calibrated numbers, in one place so a change is one line in a diff."""

THRESHOLD = 0.7
TOLERANCE = 0.05
```

```python
# support.py
"""The suite: who, where, what is checked, on what."""

import app
import rules
from digline.core import Contains, CostBudget, JudgeReply, LlmRubric
from digline.run import Case, Response, Suite


def judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=app.judge(prompt), reason="judged")


def target(case: Case) -> Response:
    text, cost = app.reply(case.id)
    return Response(output=text, cost_usd=cost)


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="support",
    assertions=[
        Contains(needle="Northwind Support"),
        LlmRubric(
            rubric="Does the reply answer the question?",
            judge=judge,
            threshold=rules.THRESHOLD,
            tolerance=rules.TOLERANCE,
        ),
        CostBudget(max_usd=0.02, tolerance=0.05),
    ],
    cases=[
        Case(id="where-is-my-order"),
        Case(id="how-do-i-return"),
        Case(id="is-it-waterproof"),
    ],
)
```

`support.py` calls `app` only inside the target: nothing expensive happens
when the module is read. That matters because every
command that reads a suite imports it, `list` and `compare` included, so
whatever a suite builds at its top level, a model, an index, a client, every
command builds. Build it at the target's first call instead
([`suite.py` runs whenever a command reads the suite](api.md#suitepy-runs-whenever-a-command-reads-the-suite)).
A command that does not call the target says so
on standard error when the import took more than five seconds.

## 1. A baseline is a photograph

Run the suite, then declare that this is what "working" looks like.

```console
$ digline run --suite support.py
2026-08-26T16-06-38-334462-00-00-282b0c02d6511fb4

$ digline promote --suite support.py --run latest --replacing none
tenant 'northwind' · support baseline set to 2026-08-26T16-06-38-334462-00-00-282b0c02d6511fb4

$ digline compare --suite support.py --run latest
Nothing got worse compared with the reference. Every case could be judged. No case is suspended. The suite's checks are unchanged from the reference.
```

`promote` wrote `.digline/northwind/baselines/support.json`. Commit it. From now
on every comparison is against that file, it is reviewed like any other change,
and `git revert` puts the old reference back.

`--replacing` names the reference this promotion replaces, and `none` says there
is none yet. It is mandatory, and it is a check, not a bypass: `promote` refuses
if the baseline present is not the one you named.

A photograph, not a target: it records where the system **was**, measured, not
where you would like it to be. Everything below is about taking the photograph
at a moment worth keeping.

Which raises the obvious question about the sequence above: `promote` is a
decision, so what do you look at before taking it? `digline report` on a run
with no baseline renders that run on its own — every case and what it scored,
the aggregates, the files under test, what answered and what judged. Where the
verdict would be it says **no reference to compare against**, because there is
none, and it exits 0 rather than pretending to gate anything.

```console
$ digline run --suite support.py

$ digline report --suite support.py --run latest --locale en --out first-run.html
```

`digline compare` still refuses without a baseline, and should: a comparison
needs a reference. A document does not.

The same reading in a browser, for every run at once:

```bash
digline view --suite support.py
```

It lists the runs, opens each one alone or held against the reference, and
links every case to its history across runs. It only reads unless you start
it with a flag that says otherwise ([`digline view`](view.md)).

## 2. The judge's noise: one run, two runs

Nothing about the system has changed. Only the judge is now the one you actually
have — a model that does not vote the same way twice.

```python
# app.py
"""The system under test, and the judge. Both would be yours."""

import random
from pathlib import Path

ANSWERS = {
    "where-is-my-order": "Order 4821 ships Thursday. — Northwind Support",
    "how-do-i-return": "Any item, within 30 days, unused. — Northwind Support",
    "is-it-waterproof": "Rated IPX4: splashes yes, swimming no. — Northwind Support",
}


def reply(question_id: str) -> tuple[str, float]:
    """Your model call. Canned, so this page needs no key."""
    text = ANSWERS[question_id]
    return text, 0.004 + 0.001 * len(text) / 100


def judge(prompt: str) -> float:
    """Your judge model — now with the mind it actually has.

    Reproducible on purpose: the vote depends on how many judgements have been
    asked for, never on the clock, so the numbers on this page are the numbers
    you will get. A real judge needs no such help to disagree with itself.
    """
    counter = Path("votes.txt")
    asked = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(asked + 1))
    if "Northwind Support" not in prompt:
        return 0.4
    return 0.6 if random.Random(asked).random() < 0.25 else 1.0
```

Run it twice. Same code, same cases, same baseline.

```console
$ digline run --suite support.py
2026-08-26T16-06-38-571702-00-00-282b0c02d6511fb4

$ digline compare --suite support.py --run latest
1 check got worse compared with the reference. Every case could be judged. No case is suspended. The suite's checks are unchanged from the reference.

how-do-i-return · llm_rubric · Went from passing to failing (1.000000 → 0.600000).

$ digline run --suite support.py
2026-08-26T16-06-38-761306-00-00-282b0c02d6511fb4

$ digline compare --suite support.py --run latest
2 checks got worse compared with the reference. Every case could be judged. No case is suspended. The suite's checks are unchanged from the reference.

how-do-i-return · llm_rubric · Went from passing to failing (1.000000 → 0.600000).
where-is-my-order · llm_rubric · Went from passing to failing (1.000000 → 0.600000).
```

Two red builds, on different cases, from a system nobody touched. A pipeline
wired to this exits `1` at random, and a pipeline that is red at random is a
pipeline everyone learns to ignore — which is worse than not having one, because
the day it is right nobody looks.

Everything in the next three chapters exists to turn that into a number.

### A word about the judge on this page

The judge above is a fake, and every fake carries the same trap: **one written
by reading the code confirms the code.** It returns what the code expects
because that is where it came from, so the tests it satisfies are a mirror, and
a field the code never reads is a field the fake never has.

That is not a hypothetical. digline's own Anthropic target was tested against a
fake whose `usage` carried `input_tokens`, `output_tokens` and
`cache_read_input_tokens` — the three the code read. The real API also returns
`cache_creation_input_tokens`, and the tokens written into a cache are **not**
part of `input_tokens`: a call that cached a 9202-token prompt reports
`input_tokens=10`. The target priced that call at `$0.00003` instead of
`$0.011532`, a factor of **384**, in the direction of "it costs almost nothing".
Every test was green, because the fake had exactly the same hole.

So a fake is built **from a real response, once per SDK**, not from the code it
will be used to test. Print the whole object — every field, including the ones
you have no use for — and shape the fake from that. What you do not print is
what the fake will not have, and therefore what your tests will never see.

`DIGLINE_LIVE=1` is how you go and look:

```text
# The default run never reaches a provider. Both gates, deliberately:
#   ANTHROPIC_API_KEY  — you have one
#   DIGLINE_LIVE=1     — you meant it today
$ DIGLINE_LIVE=1 pytest -m live
```

Do it when you adopt an SDK, and again when the provider ships a version. One
call, once, is cheaper than a cost report that has been wrong since March.

## 3. Sampling, and fractions

One judgement is a sample of size one. Ask three times and keep what the
majority says.

Agreement is a **count**, `k` out of `n`, and writing it as a decimal is how you
get the opposite of what you meant:

```python
# unreachable.py
"""An agreement written as a decimal, and what digline says about it."""

from digline.core import JudgeReply, LlmRubric, Repeated

rubric = LlmRubric(
    rubric="Does the reply answer the question?",
    judge=lambda prompt: JudgeReply(score=1.0, reason="stub"),
    threshold=0.7,
    tolerance=0.05,
)

try:
    Repeated(inner=rubric, samples=3, min_agreement=0.67)
except ValueError as exc:
    print(exc)
```

```console
$ python unreachable.py
Repeated.min_agreement is 0.670000, which 3 samples cannot produce: agreement is a count of samples, so it is one of 1/3 = 0.333333, 2/3 = 0.666667, 3/3 = 1.000000. Write the fraction if that is what you mean, e.g. "2/3".
```

`2/3` is `0.666…`, so `0.67` is *above* it: every case with two votes out of
three would have errored, silently, for the opposite of the intended reason.
digline refuses the value at construction rather than letting it run.

So write the fraction.

```python
# rules.py
"""The calibrated numbers, in one place so a change is one line in a diff."""

THRESHOLD = 0.7
TOLERANCE = 0.05
SAMPLES = 3
AGREEMENT = "2/3"
```

```python
# support.py
"""The suite: who, where, what is checked, on what."""

import app
import rules
from digline.core import Contains, CostBudget, JudgeReply, LlmRubric, Repeated
from digline.run import Case, Response, Suite


def judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=app.judge(prompt), reason="judged")


def target(case: Case) -> Response:
    text, cost = app.reply(case.id)
    return Response(output=text, cost_usd=cost)


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="support",
    assertions=[
        Contains(needle="Northwind Support"),
        Repeated(
            inner=LlmRubric(
                rubric="Does the reply answer the question?",
                judge=judge,
                threshold=rules.THRESHOLD,
                tolerance=rules.TOLERANCE,
            ),
            samples=rules.SAMPLES,
            min_agreement=rules.AGREEMENT,
        ),
        CostBudget(max_usd=0.02, tolerance=0.05),
    ],
    cases=[
        Case(id="where-is-my-order"),
        Case(id="how-do-i-return"),
        Case(id="is-it-waterproof"),
    ],
)
```

`Repeated` grades the **same output** several times: that is judge noise.
`Suite(samples=…)` asks the **target** several times: that is system noise. Two
different questions, and mixing them up measures neither.

The two multiply. `Suite(samples=2)` around a `Repeated` of 3 is two answers a
case, each judged three times: **6 judgements a case**, and the line `run`
prints before the first call says so (*each answer is judged 3 times by
llm_rubric, 6 judgements a case*). The score a case records is the mean of the
two answers' means, so the run report prints beside it the single judgements
it rests on and how many passed (*6 judgements, 4 in favour*), which the mean
alone does not say.

**What it will cost, and a ceiling on what it does.** Beside that line, `run`
says what the run is likely to cost, read from the suite's newest stored run:
*estimated from run `<key>`: 0.2400 USD, its 0.2400 USD over 3 cases × 2
samples scaled to 3 × 2; an estimate, not a ceiling*.
Where the run names a series (`--series`), the run read is the newest of
that series if the suite has one; a replay, which calls no target, is never
read; and the line names the series and the configuration of the run it read,
*estimated from run `<key>`, of series nightly, configuration `<hash>`: …*. The figure is scaled on
cases times samples, so a run that asks for more samples than the stored one
is estimated higher. It is an estimate and says so: before the first
call nothing can say what a run will cost at most, because the judge reads an
answer that does not exist yet. With no stored run there is no figure, and the
line says that instead. To stop a run that costs more than you meant to spend,
pass `--max-cost`:

```sh
digline run --suite support.py --max-cost 0.10
```

After each case the run adds up what it has measured, the target's calls and
the judges', and above 0.10 USD it stops before the next case, exits 2, says
where it was (*stopped by the cost ceiling of 0.1000 USD after 2 of 3 cases*)
and prints the `--resume` command that finishes it: the cases already paid for
are kept. A call whose cost is not known adds nothing, so the ceiling reads at
least what was spent, and the run can go one case past it.
([ADR 0064](adr/0064-a-runs-cost-estimated-before-and-capped-during.md))

To read the plan and the estimate without starting the run, add `--check`:
`digline run --suite support.py --check --max-cost 0.10` prints the same
lines and stops before the first call. It calls no target, judge or provider
and writes nothing, and it takes `--case`, `--samples`, `--min-agreement`,
`--series` and the ceilings, so what it prints is the run those would make.
It exits 0 where the run would start, a missing estimate included, and where
the run would be refused before its first call, a ceiling it cannot stay under
or a floor `--samples` cannot reach, it is refused the same way, exit 64. The
target's own `preflight` and each judge's are not asked, so a model with no
price is refused by `run` and not by `--check`.

**A ceiling on a series of runs.** Reaching one
comparison where nothing got worse can take several runs, each under its own
`--max-cost`, and nothing above adds them up. Name the runs that belong
together, and give the series a ceiling:

```sh
digline run --suite support.py --series prompt-v3 --max-cost-series 6
```

`--series NAME` writes the name in the run's metadata, as
`--meta series=NAME` does; a run given neither is in no series. Before the
first call, `--max-cost-series` adds up what the series' runs spent,
the target's calls and the judges', a run that did not finish among them. At or above the ceiling the run is
refused, exit 64, and nothing is called: *series prompt-v3 has spent 6.1200
USD over 3 runs, at or above its ceiling of 6.0000 USD, which leaves 0.0000
USD: nothing was called*. Otherwise what is left becomes this run's
`--max-cost`, or the `--max-cost` you gave where that is lower, and the line
before the first call says which holds. The run then stops as above, exit 2,
with a line naming the series and what it had left. `digline where`,
`digline explain` and the suite's page in `digline view` say what the series
of the run they read has spent, and over how many runs.

**A run that did not finish is in the sum**, stopped by a ceiling or crashed,
on the cases it had finished, and the line says how many such runs it counts.
Finish it with `--resume` and it stays in its series, counted once.

**What the sum cannot see.** A case that was interrupted half way is on no
record. A run interrupted under 1.10 or before left a journal that names no
series: it is in no sum, and the line says how many there are. A call whose
cost was not known adds nothing, as above, and the line says *at least*. And
a run deleted with `digline delete` takes its spend out of the sum: the
ceiling is your own budget, not a control over anybody else.
([ADR 0073](adr/0073-the-cost-of-a-series-of-runs.md))

```console
$ digline run --suite support.py
2026-08-26T16-06-48-447223-00-00-ec1ed2cb8ce70c26

$ digline compare --suite support.py --run latest
Nothing got worse compared with the reference. 3 checks were not compared, because the reference and this run hold a different check under each name:
- how-do-i-return · llm_rubric, passing at 1.000000 in the reference and passing at 1.000000 here
- is-it-waterproof · llm_rubric, passing at 1.000000 in the reference and passing at 0.866667 here
- where-is-my-order · llm_rubric, passing at 1.000000 in the reference and passing at 0.866667 here
Whether each was changed or replaced, the two documents cannot say. If the change was meant, make this run the reference to compare them again: digline promote --suite <suite> --run 2026-08-26T16-06-48-447223-00-00-ec1ed2cb8ce70c26 --replacing 2026-08-26T16-06-38-334462-00-00-282b0c02d6511fb4. 2 checks are on the line: the bands they measured cover their thresholds. Every case could be judged. No case is suspended. The suite changed since the reference, so these numbers compare different rules.
tenant 'northwind', against baseline 2026-08-26T16-06-38-334462-00-00-282b0c02d6511fb4

$ digline promote --suite support.py --run latest --replacing 2026-08-26T16-06-38-334462-00-00-282b0c02d6511fb4
tenant 'northwind' · support baseline set to 2026-08-26T16-06-48-447223-00-00-ec1ed2cb8ce70c26
```

Note the clause after the first sentence, and that `compare` exits `2` here.
Wrapping a check in `Repeated` changes its identity, so none of the three
verdicts pairs with the reference's: neither side was compared, and *Nothing
got worse* is not about them. The clause names each one with both scores, and
two of them fell, from 1.000000 to 0.866667. Nothing else on the page shows
that. Read it before you promote: the promotion is what makes the wrapped check
comparable again, and it is not refused.

Note the last sentence of the headline. Sampling is part of the configuration,
so the old baseline no longer describes the rules in force and has to be
re-taken. That is trigger one of chapter 8, arriving early.

The line under it is the key of the reference the comparison was made against,
and it is what `--replacing` names. If somebody else promoted in between — a
colleague, a second terminal — the baseline is no longer that one, and
`promote` refuses and names both keys rather than replacing a reference you
never compared against. Compare again and use the key it prints. The refusal
also names the key it found, and passing that back without comparing would go
through: the check makes replacing a moved reference loud, not impossible.

**Choose the floor knowing what it can catch.** Only a judged verdict counts
toward agreement. A sample that could not judge counts against it, never for
it. So at five samples:

| `min_agreement` | what it asks | where it binds |
| --- | --- | --- |
| `3/5` | three of the five you asked for agree | only when samples that could not judge leave fewer than three agreeing — the floor that protects the mean from resting on too few judged samples |
| `4/5` | four of the five you asked for agree | on a genuine 3–2 split, and wherever samples that could not judge leave fewer than four agreeing |
| `5/5` | unanimity | on any split, and on any errored sample |

A vote of five always has a side of at least three, so `3/5` never refuses a
fully judged vote. That is its reach, not a defect. The same holds for `2/3`
at three samples, the value above: it is met by every vote in which all three
samples were judged. If what you want to catch is a judge that splits 3–2, the
floor that catches it is `4/5`. The reasoning is
[ADR 0006 §12–13](adr/0006-repeated-samples-and-the-noise-floor.md).

## 4. Measuring the tolerance, and when a check is not a gate

The tolerance is the difference small enough to be noise. It is **measured**,
never chosen, and measuring it means running the untouched system many times.

```python
# calibrate.py
"""Run the suite N times and keep every run: the measurement, not the gate.

Two things worth copying. `execute` is handed `created_at` rather than reading
the clock — the engine is pure, and the clock belongs to the caller. And the
suite is loaded the way `digline` loads it, never with a plain `import`: a
same-size edit inside the same second is exactly what a stale `.pyc` hides, and
what it would hide here is the change you are trying to measure.
"""

import sys
from datetime import UTC, datetime

from digline.host import load_suite, load_target
from digline.run import execute
from digline.store import FileResultStore

suite, module = load_suite("support.py")
target = load_target(None, module, "support.py")

times = int(sys.argv[1]) if len(sys.argv) > 1 else 8
store = FileResultStore(".")
for _ in range(times):
    store.write_run(execute(suite, target, created_at=datetime.now(UTC).isoformat()))
print(f"{times} runs recorded")
```

```python
# spread.py
"""How much each check moves when nothing changes.

Reads the stored runs through the store the CLI uses: digline is a library
before it is a command, and the run files are yours.

Only runs produced under the configuration in force are counted. Mixing in runs
judged by other rules would measure the rules, not the system.
"""

import statistics

from digline.host import load_suite
from digline.store import FileResultStore

suite, _module = load_suite("support.py")
store = FileResultStore(".")
runs = [
    run
    for ref in store.scan_runs(suite.tenant, suite.name).runs
    if (run := store.read_run(ref)).config_hash == suite.config_hash()
]

seen: dict[tuple[str, str], list[float]] = {}
for run in runs:
    for case in run.results:
        for verdict in case.verdicts:
            if verdict.score.score is not None:
                seen.setdefault((case.case_id, verdict.score.name), []).append(
                    verdict.score.score
                )

print(f"{len(runs)} runs under the configuration in force\n")
print(f"{'case':<18} {'check':<12} {'low':>6} {'median':>7} {'high':>6} {'spread':>7}")
for (case_id, check), v in sorted(seen.items()):
    print(
        f"{case_id:<18} {check:<12} {min(v):6.3f} {statistics.median(v):7.3f} "
        f"{max(v):6.3f} {max(v) - min(v):7.3f}"
    )
```

```console
$ python calibrate.py 8
8 runs recorded

$ python spread.py
9 runs under the configuration in force

case               check           low  median   high  spread
how-do-i-return    contains      1.000   1.000  1.000   0.000
how-do-i-return    cost_budget   0.815   0.815  0.815   0.000
how-do-i-return    llm_rubric    0.867   0.867  1.000   0.133
is-it-waterproof   contains      1.000   1.000  1.000   0.000
is-it-waterproof   cost_budget   0.814   0.814  0.814   0.000
is-it-waterproof   llm_rubric    0.733   0.867  1.000   0.267
where-is-my-order  contains      1.000   1.000  1.000   0.000
where-is-my-order  cost_budget   0.818   0.818  0.818   0.000
where-is-my-order  llm_rubric    0.867   1.000  1.000   0.133
```

Read it a column at a time. `contains` and `cost_budget` do not move at all: a
tolerance of zero is right for them, and any change they report is a real one.
`llm_rubric` moves by up to `0.267` on a system nobody touched.

The reflex is to widen the tolerance until the noise fits inside it. Try the
other lever first — more votes:

```python
# rules.py
"""The calibrated numbers, in one place so a change is one line in a diff."""

THRESHOLD = 0.7
TOLERANCE = 0.05
SAMPLES = 5
AGREEMENT = "3/5"
```

```console
$ python calibrate.py 8
8 runs recorded

$ python spread.py
8 runs under the configuration in force

case               check           low  median   high  spread
how-do-i-return    contains      1.000   1.000  1.000   0.000
how-do-i-return    cost_budget   0.815   0.815  0.815   0.000
how-do-i-return    llm_rubric    0.760   0.920  1.000   0.240
is-it-waterproof   contains      1.000   1.000  1.000   0.000
is-it-waterproof   cost_budget   0.814   0.814  0.814   0.000
is-it-waterproof   llm_rubric    0.840   0.920  0.920   0.080
where-is-my-order  contains      1.000   1.000  1.000   0.000
where-is-my-order  cost_budget   0.818   0.818  0.818   0.000
where-is-my-order  llm_rubric    0.680   0.920  1.000   0.320
```

Five votes did not fix it. One case tightened to `0.080`; another got worse, and
the widest spread is now `0.320` — on a score that only ever lives between `0.6`
and `1.0`.

That is the answer, and it is not a tolerance. **A tolerance wide enough to
absorb `0.320` would absorb every regression worth catching**, which is a gate
that is green by construction — fixed decision 3 says a check that cannot fail
is a bug, and one whose tolerance swallows everything is exactly that.

So the rule, in order:

1. measure the spread over enough runs that the widest one has shown up;
2. if the spread is small, set the tolerance just above it and you have a gate;
3. if it is not, **stop trying to make it one.** Stabilise the check — more
   votes, a tighter rubric, a stronger judge — and measure again. If it still
   will not sit still, keep it as a diagnosis and gate on something steadier.

Chapter 7 is what "something steadier" turns out to be.

### The second control: what the check measured about itself

`spread.py` above is you, measuring by hand, across eight runs. A sampled check
measures the same thing about itself in one run — five votes, and the interval
they spanned — and since ADR 0006 the baseline records it and `compare` reads
it.

So there are now two controls, and they are not the same kind of statement:

- **`tolerance` is declared.** A reviewer decided this much movement is
  acceptable. It is a judgement, it is in the suite, and it goes through a code
  review.
- **The noise floor is measured, and how much of it to forgive is declared.** A
  check that declares `floor_standard_errors` gets a floor of that many standard
  errors of the movement, either side of the baseline's score: the dispersion is
  measured from the baseline's samples, the multiplier is a reviewer's
  judgement. A check that declares none is decided by its tolerance alone. And
  the floor is computed from the samples, which for a binary check are 0 or 1,
  so a binary check is served by its declared tolerance.

They are checked in that order, both produce `unchanged`, and the reason says
which one spoke — so you are never left guessing whether a check was quiet
because someone allowed it or because it never moved.

Three things the floor deliberately does **not** do, and each is a decision
rather than an omission:

- **It never rescues a flip.** Passing to failing is a regression whatever the
  samples did. A drop through the threshold *is* a flip, so the floor cannot
  wave a failure through.
- **It reads the baseline's interval, never this run's.** The baseline is the
  promoted, reviewed measurement. A run that got noisier is not allowed to widen
  its own excuse.
- **Samples that agree give no floor:** five votes out of five leave a standard
  deviation of zero, and no multiple of zero is an interval. A binary check gets
  none either, for a different reason — its samples are 0 or 1, and that is the
  tolerance's business by rule, not because their dispersion vanishes. There the
  tolerance alone decides, and every later change of mind is still reported.

#### How often a floor raises a false alarm

A floor is a width, and a width can be crossed by noise alone. So a check with a
floor will, now and then, be reported worse when nothing changed. How often is
a number digline can state, because it depends only on how many samples the
baseline judged and on the width you declared — not on how noisy the check is,
which nobody knows.

The figure to keep in mind: with **5 judged samples in the baseline and a width
of 2** (`floor_standard_errors=2`), a run of an unchanged system reports that
check worse **about 5.8% of the time** — roughly 6 runs in 100. That holds
under four conditions, and each one matters:

- **For one check, not for the run.** A suite with twenty such checks expects
  about one of them to read worse in a run where nothing changed.
- **The samples vary in the run the way they varied in the baseline**, are
  independent of each other, and are roughly normal. A judge that answers on a
  scale of three values is not normal, and the rate moves.
- **The tolerance does not already absorb the movement.** Where the tolerance is
  wider than the floor, the check reports less often, and 5.8% is only an upper
  limit.
- **It does not count a drop from pass to fail**, which is reported whatever
  its size.

And one condition that pushes the other way: if the baseline was judged again
over stored answers (a run whose `rejudged_from` is set), its samples vary less
than a live run does, the floor is too narrow, and the real rate is **higher**.

More samples or a wider width bring it down: 3 samples at a width of 2 give
about 9 in 100; 10 samples at a width of 3 give fewer than 1 in 100. The price
is the drop the check can see. A wider floor reports only larger drops.

You do not have to work this out. Since ADR 0090, `compare`, `explain`, the
report and `digline view` state it beside every sampled check, in two
sentences:

- **The rate,** with its conditions written beside it: *"If nothing changed, a
  run would report this check worse about 6 times in 100…"*. Where the
  tolerance is wider than the floor it says *at most*, and where the baseline
  was replayed it says the real rate is higher.
- **The smallest drop the check reports,** and in the same sentence that a real
  worsening of about that size is reported only about half the time. It is the
  edge of what the rule reports, not a size the check reliably catches. Where
  the threshold is nearer than that, the sentence says a smaller drop is
  reported too, because it crosses the threshold.

For the run as a whole, they state a count, not a probability: *"In a run where
nothing changed, expect about 1.2 of the 20 checks with a noise floor to be
reported worse."* It is the sum of the rates above, so a run that shows one or
two such reds has done what was expected of it. Where a check has nothing to say
— no floor declared, fewer than two samples judged, a binary check, samples all
equal — the reading says which, and states no rate.

In `--json` the same facts are the keys `noise_false_worse`,
`noise_degrees_of_freedom`, `smallest_reported_drop` and their companions, on
each row, and `expected_false_worse` for the run.

**The rate assumes a run as noisy as its baseline.** Each check shows the spread
of its samples on both sides, as two numbers. Do not compare them check by
check: in a clean run about half of the checks are the noisier ones, by chance.
digline compares them over the whole run, and where the run was noisier it says
so once, and that the rates and the count understate. Where nothing changed,
that sentence appears in at most about 5 runs in 100, if your cases are
independent of each other.

**If the sentence is not there, that does not prove the noise is the same.** How
often it sees more noise depends on your suite. In simulated suites of 20
checks, noise twice as large was seen from almost never to 94% of the time with
3 samples, from 15% to nearly always with 5, and from 72% up with 10. More
cases, more samples and finer scores help. It needs at least five cases it can
read, and the report says so where there are fewer. A check that was not judged
the same number of times in the run and in the baseline is left out, and the
report says how many were.

**Two counts come beside it:** the checks whose samples varied in this run and
were all equal in the baseline, and the other way round. When scores move in
steps, a few of each happen by chance. Look at a large difference between the
two, not at either number alone.

**The checks of one case are not independent.** They read the same answer, so
one unusual answer can move several of them together. The expected count stays
right on average, and the reds come in clusters: more runs with none, and more
runs with several at once, on one case. Several reds on one case are nearer to
one piece of evidence than to several.

## 5. The threshold goes where the system is

The tolerance is about movement. The threshold is about level, and it is decided
the same way: by looking.

```python
# rules.py
"""The calibrated numbers, in one place so a change is one line in a diff."""

THRESHOLD = 0.9
TOLERANCE = 0.10
SAMPLES = 5
AGREEMENT = "3/5"
```

```python
# standing.py
"""Where the system stands against the bar, in the latest run.

The score is a fact about the system; the threshold is a decision about it.
Printing them side by side is the only honest way to choose the second.
"""

from digline.host import load_suite
from digline.store import FileResultStore

suite, _module = load_suite("support.py")
store = FileResultStore(".")
latest = store.read_run(store.scan_runs(suite.tenant, suite.name).runs[-1])

for case in latest.results:
    for verdict in case.verdicts:
        if verdict.score.name == "llm_rubric" and verdict.score.score is not None:
            print(
                f"{case.case_id:<18} {verdict.score.score:.3f}  "
                f"{verdict.status:<4}  bar {verdict.threshold:.3f}"
            )
```

```console
$ digline run --suite support.py
2026-08-26T16-08-15-827300-00-00-5713087464da4dee

$ python standing.py
where-is-my-order  1.000  pass  bar 0.900
how-do-i-return    0.840  fail  bar 0.900
is-it-waterproof   0.920  pass  bar 0.900
```

`0.9` was a wish. Nothing is broken, and a third of the suite is red — and it
will be a *different* third tomorrow, which is chapter 2 all over again.

The measurement from chapter 4 says where this system actually lives: across the
eight runs at five votes the lowest score seen was `0.680`. So the bar goes
below it.

```python
# rules.py
"""The calibrated numbers, in one place so a change is one line in a diff."""

THRESHOLD = 0.65
TOLERANCE = 0.10
SAMPLES = 5
AGREEMENT = "3/5"
```

```console
$ digline run --suite support.py
2026-08-26T16-08-15-998299-00-00-2ba590fc617bbd5a

$ python standing.py
where-is-my-order  0.920  pass  bar 0.650
how-do-i-return    1.000  pass  bar 0.650
is-it-waterproof   1.000  pass  bar 0.650

$ digline promote --suite support.py --run latest --replacing 2026-08-26T16-06-48-447223-00-00-ec1ed2cb8ce70c26
tenant 'northwind' · support baseline set to 2026-08-26T16-08-15-998299-00-00-2ba590fc617bbd5a
```

A threshold set where you wish you were makes the gate red by construction, so
it gets ignored, so it protects nothing. The threshold says "not below here";
the baseline says "not worse than this". You get better by improving the system
and *then* raising the bar — which is a change to the configuration, visible in
`config_hash` and in a pull request.

### Look at the whole suite, not the top of the file

A judged run costs money, so the temptation is to price the level from a handful
of cases first and set the bar from that. Do it on a handful drawn *at random*.

The failure has a name and it is cheap to hit. On a real suite the first six
cases were taken off the top of the cases file to size a `Faithfulness`
threshold: they measured a mean of **0.47**. The full 21 measured **0.725**. The
cases file was sorted by date, the six oldest were the worst, and a bar set from
that probe would have sat so far under the suite that nothing could ever have
tripped it.

**A probe drawn from the head of a file is not a sample.** Case files are built
in some order — by date, by import, by the query that generated them — and that
order is almost never independent of the thing being measured. If you are going
to look at a subset, shuffle it; if you cannot afford to, say out loud that the
number is a floor on your uncertainty rather than an estimate of the level, and
set the bar after the first full run rather than before it.

## 6. Promote the median, not the first green run

A baseline freezes one run. Freeze the wrong one and you freeze its luck with
its merit: a case recorded at `0.667` where three runs out of three say `1.000`
becomes a red line nobody can explain a fortnight later.

```console
$ python calibrate.py 5
5 runs recorded
```

`digline list` shows them, newest first, above the run chapter 5 promoted —
marked `*` as the current baseline — and every earlier run below it.

```console
$ digline list --suite support.py
tenant 'northwind' · support
  KEY                                                CREATED                            ENV           COMMIT          CASES
  2026-08-26T16-08-16-221095-00-00-2ba590fc617bbd5a  2026-08-26T16:08:16.221095+00:00   staging       no commit       3
  2026-08-26T16-08-16-219738-00-00-2ba590fc617bbd5a  2026-08-26T16:08:16.219738+00:00   staging       no commit       3
  2026-08-26T16-08-16-218356-00-00-2ba590fc617bbd5a  2026-08-26T16:08:16.218356+00:00   staging       no commit       3
  2026-08-26T16-08-16-216801-00-00-2ba590fc617bbd5a  2026-08-26T16:08:16.216801+00:00   staging       no commit       3
  2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a  2026-08-26T16:08:16.214505+00:00   staging       no commit       3
* 2026-08-26T16-08-15-998299-00-00-2ba590fc617bbd5a  2026-08-26T16:08:15.998299+00:00   staging       no commit       3

* = current baseline
```

```python
# median.py
"""The most typical run, which is the one to promote.

The first green run is the wrong one. It is green partly on merit and partly on
luck, and a baseline freezes the luck along with the merit: one unlucky case
recorded at 0.667 where three runs out of three say 1.000 becomes a red line
nobody can explain a fortnight later.

So: take the median score *per case*, then keep the run closest to that profile.
Only runs of one commit are compared, and a re-judged run is not a run of its
own. With `--key` it prints the key and nothing else, so a shell can hand it
straight to `digline promote`; what it skips goes to standard error.
"""

import statistics
import sys

from digline.host import load_suite
from digline.store import FileResultStore

suite, _module = load_suite("support.py")
store = FileResultStore(".")
runs = {}
for ref in store.scan_runs(suite.tenant, suite.name).runs:
    run = store.read_run(ref)
    if run.config_hash != suite.config_hash():
        continue
    # A re-judged run asked the target nothing: its answers are another run's,
    # read again. Counting it counts those answers twice, and `digline promote`
    # refuses it anyway.
    if run.rejudged_from is not None:
        print(
            f"skipping {ref.key}: re-judged from {run.rejudged_from}", file=sys.stderr
        )
        continue
    runs[ref.key] = run
if not runs:
    sys.exit("no measured run under the current rules: there is no median to take")

# A median across two versions of the code is a median of two systems. The
# runs are listed oldest first, so the last one is the newest, and its commit
# is the code this median is about.
commit = list(runs.values())[-1].git_commit
for key, run in runs.items():
    if run.git_commit != commit:
        print(f"skipping {key}: commit {run.git_commit}, not {commit}", file=sys.stderr)
profiles = {
    key: {
        case.case_id: verdict.score.score
        for case in run.results
        for verdict in case.verdicts
        if verdict.score.name == "llm_rubric" and verdict.score.score is not None
    }
    for key, run in runs.items()
    if run.git_commit == commit
}

# A run where one case could not be judged has one fewer case in its profile,
# and a median taken across profiles of different sizes is a median of
# different things. `compare` refuses that comparison by name; a script like
# this one has to refuse it too, or it silently answers a question nobody asked.
widest = max(profiles.values(), key=len)
partial = {
    key: sorted(set(widest) - set(scores))
    for key, scores in profiles.items()
    if len(scores) < len(widest)
}
for key, missing in partial.items():
    print(
        f"skipping {key}: {len(missing)} case(s) not judged ({missing[0]}, ...)",
        file=sys.stderr,
    )
profiles = {k: v for k, v in profiles.items() if k not in partial}
if not profiles:
    sys.exit("no run judged every case: there is no median to take")

typical = {
    case_id: statistics.median(p[case_id] for p in profiles.values())
    for case_id in next(iter(profiles.values()))
}
ranked = sorted(
    (sum(abs(scores[c] - typical[c]) for c in typical), key)
    for key, scores in profiles.items()
)

if "--key" in sys.argv:
    print(ranked[0][1])
else:
    print(
        "typical run: " + "  ".join(f"{c} {v:.3f}" for c, v in sorted(typical.items()))
    )
    print()
    for distance, key in ranked[:5]:
        mark = "  <- promote this one" if key == ranked[0][1] else ""
        print(f"off by {distance:.3f}  {key}{mark}")
```

```console
$ python median.py
typical run: how-do-i-return 0.880  is-it-waterproof 0.960  where-is-my-order 0.920

off by 0.080  2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a  <- promote this one
off by 0.080  2026-08-26T16-08-16-216801-00-00-2ba590fc617bbd5a
off by 0.160  2026-08-26T16-08-15-998299-00-00-2ba590fc617bbd5a
off by 0.160  2026-08-26T16-08-16-218356-00-00-2ba590fc617bbd5a
off by 0.240  2026-08-26T16-08-16-219738-00-00-2ba590fc617bbd5a

$ digline promote --suite support.py --run $(python median.py --key) --replacing 2026-08-26T16-08-15-998299-00-00-2ba590fc617bbd5a
tenant 'northwind' · support baseline set to 2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a
```

The bottom run is `0.240` away from typical. It was as green as the others and
it is the one you must not keep. Note also the third line: the run promoted in
chapter 5 — perfectly good, chosen because it happened to be there — is `0.160`
off. Choosing the median cost one command.

To ask before you sign, add `--check` to the same command. It says what
`promote` would write — the run, the reference it replaces, how many cases
and checks, and the configuration hash in force beside the run's — or the
refusal it would give, by the refusal's name, and it writes nothing: exit 0
where it would write, 1 where it would refuse. It asks every condition
`promote` asks, against the reference present now, so a `--replacing` that is
no longer the reference is refused there too. It loads the suite and its
target as `promote` does, because the configuration hash in force is computed
over the target's declared price. `--json` prints the same for a program.

The script reads only the runs it may compare. A run measured under other rules
has another `config_hash`, and `digline promote` refuses it. A re-judged run,
one that declares `rejudged_from`, asked the target nothing: its answers are
another run's, so counting it counts them twice, and `digline promote` refuses
it too. And every run kept is of one commit, the newest run's `git_commit`,
because a median across two versions of the code is a median of two systems.
In the listing above no run records a commit, the `-` in the `COMMIT` column,
because these runs were made outside a git repository; they share that, and all
five stay in.

### Where a median across runs misleads

**A run that could not judge every case is not in the comparison, and the
arithmetic will not tell you.** A case that errors leaves the confusion matrix,
so `accuracy 16/20` and `accuracy 16/21` are different questions wearing the
same units. digline refuses that comparison in as many words, in a report this
page describes rather than runs —

```text
2 run-level checks were measured over a different number of cases than the
reference, so they are not comparisons.
whole run · precision · Measured over 20 cases here and 21 in the reference,
so 0.666667 and 0.727273 are not a movement of one another.
```

— and has since `0.15.3` closed [GHSA-8c38-f965-cgww][adv], the advisory about
exactly this. *Since 1.7.0* it goes one step further where both runs were
written by 1.7.0 or later: it compares the figure on the cases both runs
judged, prints it beside the two whole-run figures, and says how many cases
were added, removed and not judged on each side. Against a reference written
before 1.7.0 it reads as above, and says that the reference records no labels
([ADR 0078](adr/0078-the-aggregate-over-the-cases-both-runs-judged.md)).

**The refusal protects the reading digline produces. It cannot protect one you
compute yourself**, and this chapter is the one that tells you to compute a
median. The runs below tested a change to the judge's own prompt — the
instrument, not the system it measures — and that matters further down. Read
off four of them by hand, the median said accuracy `+0.019` and precision
`+0.061` — a clear improvement. Two of the four runs had a case that could not
be judged, so their denominator was 20 against 21, and on the numerator, which is the part that compares, the four runs read **15, 16, 16,
16 against a baseline of 16**. Nothing had improved. The script above now names
and skips those runs; it used to raise `KeyError` on the first one, which at
least fails loudly, but says nothing about why.

So: take the median over runs that judged the same cases, or read `compare` for
each one and believe it over your own arithmetic.

[adv]: https://github.com/digline/digline/security/advisories/GHSA-8c38-f965-cgww

**And one run cannot tell a regression from a coin.** In the same experiment
four cases moved down against the baseline. After one run, two of them had
crossed the threshold and looked like regressions to be explained. After four
runs: one was below the line in 4 of 4 and survived the noise, one was below in
1 of 4 and was noise, and the two that had not crossed at all were noise too. An
upward flip repeated in 4 of 4 and survived the noise as well.

Three of the four downward movers sat one or two votes from the line, which is
where five-sample noise lives. Nothing about the first run said which of them
was which, and the honest reading after one run is *not yet known*.

Surviving the noise is all that repetition establishes. It separates a movement
from a coin; it does **not** separate a movement in the cases from an artefact
of the instrument you changed, and the two look identical on the page. The case
that stayed below the line in 4 of 4 kept repeating: 7 of 8, across two
variants of the same prompt change. It read as settled. When the change was
removed altogether it came back at `1.00, 1.00, 1.00, 1.00` — it had never been a
disagreement about that case at all. An improvement that had repeated 8 of 8
vanished the same way.

Every one of those eight runs shared the thing under test, so every repetition
was drawn from inside it. The question is not how many times a finding repeated
but **what every repetition had in common**. Here it was the judge's prompt, so
the count said nothing about the cases, and the only run that could speak was
the one with the change taken out — worth running precisely because you do not
expect it to disagree. If what you changed is your own system, the same control
reads the other way: a regression that disappears when the change is removed is
the change's own regression, which is the one you were looking for.

So take the median before promoting, because it is worth the runs it costs for
what they can tell apart, a movement from a coin. What moved the needle, the
system or the instrument, is a question no number of runs that share the change
can answer. Only the control does.

## 7. The aggregate gates, the cases diagnose

Chapter 4 ended with a check too noisy to gate on. This is the answer: when you
have ground truth, ask the question about the **run** instead of about the case.

```python
# triage.py
"""A second suite, with ground truth: is a ticket one to escalate?

Every case carries the human `label`. The per-case check asks whether the
system agreed with it; the aggregate turns those agreements into the one number
a release is decided on.
"""

from pathlib import Path

from digline.core import Contains, Precision
from digline.run import Case, Response, Suite

POSITIVE = ["refund-dispute", "service-outage", "suspected-fraud", "legal-threat"]
NEGATIVE = ["thanks-only", "duplicate-ticket"]

#: How many runs are already stored. Read, never written: importing a suite
#: must not change what the next run does.
RUN = len(list(Path(".digline/northwind/runs/triage").glob("*.json")))

#: One positive and one negative are misjudged every run — always the same
#: count, never the same pair. That is what judge wobble looks like from above.
WRONG = {POSITIVE[RUN % len(POSITIVE)], NEGATIVE[RUN % len(NEGATIVE)]}


def target(case: Case) -> Response:
    return Response(output="MISS" if case.id in WRONG else "MATCH", cost_usd=0.001)


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="triage",
    assertions=[Contains(needle="MATCH", name="agrees_with_mark")],
    run_assertions=[
        Precision(over="agrees_with_mark", threshold="1/2", tolerance="1/6")
    ],
    cases=[
        *(Case(id=case_id, label="positive") for case_id in POSITIVE),
        *(Case(id=case_id, label="negative") for case_id in NEGATIVE),
    ],
)
```

`over` names the per-case check whose verdicts get counted, and from there the
matrix: positive + pass is a true positive, negative + fail is a false positive,
and `Precision` is `TP / (TP + FP)`. Every case needs a `label` the moment an
aggregate counts one, and `Suite` refuses to load without them.

```console
$ digline run --suite triage.py
2026-08-26T16-09-07-912456-00-00-9e780e13e9fa4f58

$ digline promote --suite triage.py --run latest --replacing none
tenant 'northwind' · triage baseline set to 2026-08-26T16-09-07-912456-00-00-9e780e13e9fa4f58
the reference does not pass 2 cases and 0 run-level checks: refund-dispute (agrees_with_mark); thanks-only (agrees_with_mark). From its promotion on, compare reads these failures as the norm: a failure that stays a failure is not a movement

$ digline run --suite triage.py
2026-08-26T16-09-08-076855-00-00-9e780e13e9fa4f58

$ digline compare --suite triage.py --run latest
The reference itself does not pass 2 cases and 0 run-level checks: refund-dispute (agrees_with_mark); thanks-only (agrees_with_mark). 2 checks got worse compared with the reference. 2 checks improved. Every case could be judged. No case is suspended. The suite's checks are unchanged from the reference.

duplicate-ticket · agrees_with_mark · Went from passing to failing (1.000000 → 0.000000).
service-outage · agrees_with_mark · Went from passing to failing (1.000000 → 0.000000).
refund-dispute · agrees_with_mark · Went from failing to passing (0.000000 → 1.000000).
thanks-only · agrees_with_mark · Went from failing to passing (0.000000 → 1.000000).
```

The last two lines, the checks that improved.
Before 1.6.0, `compare` counted them in its first sentence and named only the two
that got worse. Two regressions, and the system is exactly as good as it was:
the same number of tickets is misjudged, a different two of them. Ask the narrower question and the
answer is different.

```python
# gate.py
"""Red only when a verdict about the *run* got worse.

`compare` is a pure function in the core, so a pipeline can ask it the narrower
question directly: per-case verdicts move with judge noise, the aggregate does
not. The cases are for the person who then goes looking.
"""

import sys

from digline.host import load_suite
from digline.core import Verdict, compare
from digline.store import FileResultStore

suite, _module = load_suite("triage.py")
store = FileResultStore(".")
latest = store.read_run(store.scan_runs(suite.tenant, suite.name).runs[-1])
baseline = store.read_baseline(suite.tenant, suite.name)
assert baseline is not None, "promote a run first"

result = compare(latest, baseline)
regressed = [delta for delta in result.deltas if delta.outcome == "regressed"]
gate = [delta for delta in regressed if delta.scope == "run"]


def score(verdict: Verdict | None) -> str:
    """A side of the comparison: absent, or present with no score, is `-`."""
    if verdict is None or verdict.score.score is None:
        return "-"
    return f"{verdict.score.score:.3f}"


# One line for every regression, whichever its scope, so the line a run-level
# one prints is the line the case-level ones print below. A verdict about the
# run belongs to no case, and its `case_id` is empty.
for delta in regressed:
    where = delta.case_id or "whole run"
    print(
        f"{delta.scope:<4}  {where} · {delta.assertion} · "
        f"{score(delta.baseline)} -> {score(delta.current)}"
    )
print(f"{len(gate)} run-level regressions, {len(regressed) - len(gate)} case-level")
sys.exit(1 if gate else 0)
```

```console
$ python gate.py
case  duplicate-ticket · agrees_with_mark · 1.000 -> 0.000
case  service-outage · agrees_with_mark · 1.000 -> 0.000
0 run-level regressions, 2 case-level
```

This is not a trick of the toy. It was measured: four runs of one unchanged
prompt agreed with the human mark on **14, 14, 15, 15 cases out of 21**, and
never the same fourteen. Per case that is a stream of regressions every week.
On the aggregate, `14/21` to `15/21` is `0.0476` — one case out of twenty-one,
inside a tolerance of `1/21` — so the gate never turned red on noise, and a
real drop of four cases still moved it well past the tolerance.

Hence the division of labour: **the aggregate is the gate, the per-case verdicts
are the diagnosis.** The first goes in the pipeline and, when you sell this, in
the contract. The second is what you read once the first goes red.

## 8. Keeping it alive: five triggers

A baseline is not maintenance-free, and it is not maintenance-heavy either.
Five moments call for a decision, and they divide in a way worth noticing.

The first three come from **inside**: you changed something, and digline says so
the next time you run it. Nothing is required of you but to answer.

The last two come from **outside**, and nothing announces them. The model moves
under you; a customer finds something you never thought to test. These are what
"maintenance" means to the person doing it, and each needs a *habit* rather than
a message — a schedule for one, a reflex for the other.

### Trigger one — the rules moved

Any change to a threshold, a tolerance, a sample count or an assertion changes
`config_hash`, and a run measured under the old rules cannot become the
reference for the new ones.

```python
# rules.py
"""The calibrated numbers, in one place so a change is one line in a diff."""

THRESHOLD = 0.70
TOLERANCE = 0.10
SAMPLES = 5
AGREEMENT = "3/5"
```

```console
$ digline promote --suite support.py --run latest --replacing 2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a
digline: ConfigMismatchError: run 2026-08-26T16-08-16-221095-00-00-2ba590fc617bbd5a was produced with config_hash 2ba590fc617bbd5a, the current configuration is ec1c0061f461d5e3: promoting it would record scores obtained under a configuration other than the one in force
```

The old runs stay readable and stay comparable — `digline view` lists them
attenuated, marked `OLDER SUITE` — they simply cannot be frozen as the
reference. The response is chapter 4 and chapter 6 again: measure under the new
rules, promote the median. It costs one calibration and it is the only thing
that keeps the reference meaning what it says.

The same refusal can be had before anybody tries: `digline promote --check`
with the same arguments exits 1 and names `ConfigMismatchError`, with the
configuration in force and the run's beside it, and writes nothing. In a
script that decides which run to promote, that is the question to ask of each
candidate, and it is the same question `promote` will ask.

`promote --check` asks it of a run, and in a fresh clone, or on a CI runner,
the run is not there: `runs/` is ignored by git, and only the reference is
committed. The question there is another one, whether the reference still
stands for the suite in force, and `digline reference` asks it of the
reference's document alone. It holds the configuration hash, the cases and the
pinned files against the suite as it is now, asks the conditions a promotion
asks of a document, and exits 1 where one does not hold, with the next step:
measure again and promote. It reads no run and calls no target, so it cannot
say whether the target still answers as it did, and every reading says so on
a line of its own. Its 0 is that every condition it could ask held, never that
the reference stands whole.

### Trigger two — the system got better, on purpose

An improvement you decided to keep has to be recorded, or every later comparison
is against a system you no longer ship, and the margin you worked for silently
becomes the new noise floor. `compare` tells you when this has happened: the
improvements are listed in the report exactly like the regressions.

Promote, commit, and say in the message what got better. The baseline diff in
that pull request is the whole argument.

### Trigger three — a case stopped being judged

A case that errors, or one you set aside, is coverage that shrank. It never
shows up as a failure, which is why it needs its own trigger.

The width is declared here because a floor exists only where a check asks for
one, the way *The second control* set out.

```python
# support.py
"""The suite: who, where, what is checked, on what."""

import app
import rules
from digline.core import Contains, CostBudget, JudgeReply, LlmRubric, Repeated
from digline.run import Case, Response, Suite


def judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=app.judge(prompt), reason="judged")


def target(case: Case) -> Response:
    text, cost = app.reply(case.id)
    return Response(output=text, cost_usd=cost)


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="support",
    assertions=[
        Contains(needle="Northwind Support"),
        Repeated(
            inner=LlmRubric(
                rubric="Does the reply answer the question?",
                judge=judge,
                threshold=rules.THRESHOLD,
                tolerance=rules.TOLERANCE,
                floor_standard_errors=2,
            ),
            samples=rules.SAMPLES,
            min_agreement=rules.AGREEMENT,
        ),
        CostBudget(max_usd=0.02, tolerance=0.05),
    ],
    cases=[
        Case(id="where-is-my-order"),
        Case(id="how-do-i-return"),
        Case(
            id="is-it-waterproof",
            suspended="the IPX rating is under review, ticket 412",
        ),
    ],
)
```

```console
$ digline run --suite support.py
2026-08-26T16-09-22-257722-00-00-ec1c0061f461d5e3

$ digline compare --suite support.py --run latest
Nothing got worse compared with the reference. 2 checks were not compared, because the reference and this run hold a different check under each name:
- how-do-i-return · llm_rubric, passing at 0.920000 in the reference and passing at 0.920000 here, threshold 0.650000 → 0.700000
- where-is-my-order · llm_rubric, passing at 0.920000 in the reference and passing at 0.840000 here, threshold 0.650000 → 0.700000
Whether each was changed or replaced, the two documents cannot say. If the change was meant, make this run the reference to compare them again: digline promote --suite <suite> --run 2026-08-26T16-09-22-257722-00-00-ec1c0061f461d5e3 --replacing 2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a. 2 checks are on the line: the bands they measured cover their thresholds. Every case could be judged. 1 case is suspended. The suite changed since the reference, so these numbers compare different rules.
tenant 'northwind', against baseline 2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a
```

Trigger one is still in this comparison, and the clause after the first
sentence is where it shows. The threshold moved from 0.65 to 0.70 inside
`Repeated`, and a `Repeated` check's identity holds its inner bar, so the
rubric did not pair with the reference: neither side was counted, and `compare`
exits `2` rather than `0`. The clause gives both scores, and
`where-is-my-order` fell from 0.92 to 0.84. Under *Nothing got worse* alone,
that fall would have been invisible.

The suspension is in the headline, with its reason, and it travels into the
report the customer reads. A suspension is mandatory-reason by construction: a
case that disappears quietly is the one failure mode a green suite cannot
survive. Set aside, fix, and put it back — the trigger is the sentence, and the
sentence does not go away on its own.

### When a case leaves the suite after the run

Sometimes the case is what was wrong. You read a run, decide that one of its
cases asked the wrong question, and remove it from the suite. The run you want
to promote still holds that case, and whatever happened to it there.

`promote` reads the run against the suite as it is now, beside
`config_hash`: `config_hash` covers the checks and never the cases, so the
cases are read on their own. A run that holds a case the suite no longer
declares, or lacks a case the suite has added, is refused as
`CasesChangedError`, and the refusal names each case. A case the suite added
needs a new run. A case the suite dropped can be left out of the reference by
name:

```text
digline promote --suite support.py --run latest --replacing <the baseline compare printed> --exclude stale-case --by "Ada Rossi"
```

- `--exclude CASE` may be repeated, once per case, and `--by NAME` is
  mandatory beside it: your own name, never read from git or the environment.
- The reference is written without the case and records it, with your name and
  the time of the promotion. The run file is not touched: the run still holds
  everything it measured.
- Every `compare` against that reference says so, as *"1 case was excluded at
  promotion from the reference: stale-case, by Ada Rossi."*, and `digline view`
  says it under the list of runs. It is a fact about the reference, and it
  moves no exit code.

Three things are refused, each by name, so an exclusion cannot become a way to
make a red disappear:

- a case the run does not carry, as a typo would be;
- **a reviewed answer, a canary or a calibration case the suite still
  declares.** These watch the judge and the model, not the system. A reviewed
  answer's contradiction is accepted, where the judge could not hold its
  verdict, with `--accept-contradiction`; the other two stop counting when they
  are removed from the suite, where the change is reviewed;
- any case of a run with run-level checks. An aggregate was computed over every
  case the run carries, the excluded one among them, and a reference must not
  hold a figure its own cases did not produce. Run the suite again. So the
  exclusion does not reach a suite with run-level checks, whatever the case.

**A case the suite still declares can be left out
too**, where it is one of
the cases that measure the system: one you disagree with the judge about, say,
and want measured but kept out of the reference. It stays in the suite, is run
and measured every time, and leaves this reference only. Every `compare`
against the reference names it, as *"…: disputed-case, by Ada Rossi, measured
in this run and not in the reference."*, and never counts it among the cases
added. The exclusion holds for this promotion alone: the next one takes the
case in unless you exclude it again.
([ADR 0072](adr/0072-promoting-a-case-that-does-not-pass.md) §3)

`compare` says the other half too. Where the run and the reference hold
different cases, the headline ends with *"The cases changed since the
reference: 1 added (…); 1 removed (…)."*, and the cases both hold are compared
as before. And `digline where` stops at *The newest run was made with other
cases* when the newest run holds a case the suite dropped, before it reads what
the judge said about that case.
([ADR 0065](adr/0065-a-case-excluded-at-promotion-and-the-cases-a-run-was-made-with.md))

### When the reference does not pass its own checks

`compare` reads movement. A case that failed in the
reference and fails again has not moved, so *Nothing got worse.* is true of it,
and the exit is 0. That is the right answer to the question `compare` asks, and
it is why a reference promoted from a run with failures in it makes those
failures the norm.

So digline says them, at the two moments they matter, and refuses nothing:

- **When you promote.** `promote` names, on standard error, each case the
  reference does not pass with its checks, and each run-level check:
  *"the reference does not pass 1 case and 1 run-level check: bad (agrees);
  run-level: accuracy. From its promotion on, compare reads these failures as
  the norm…"*. `promote --check` says it before anything is written, and
  `digline view` beside its promote button. It is a warning and not a refusal:
  a judged suite below its bar on its first day is an honest reference.
- **Every time you compare.** The headline says *"The reference itself does
  not pass 1 case and 1 run-level check: bad (agrees)."*. The run-level checks
  are counted there and named in the report's table of run-level checks, which
  says beneath it why a measure below its bar in both is not a regression.
- **When a case arrives failing.** A case added since the reference has no
  verdict there to move from, so `compare` names the ones this run fails:
  *"1 of the cases added since the reference fails in this run: bad."*.

None of these changes an exit code. A case you disagree with the judge about
can be left out of the reference by name instead, as the section above says;
a case you want held to *pass* is a gate you add in your pipeline, on
`reference_failing_cases` in `compare --json`.
([ADR 0072](adr/0072-promoting-a-case-that-does-not-pass.md))

### Trigger four — the model changed under you

You changed nothing. The provider shipped a new version of the model, or
deprecated the one you were pinned to, or quietly adjusted a default. This is
the one trigger that arrives with no message at all, because from digline's side
nothing happened: same suite, same configuration, same cases.

So it has to be **asked** on a schedule. A weekly cron entry or a nightly CI job,
running the suite against the committed baseline and doing nothing else:

```text
# Monday 03:00, against the baseline in the repository.
0 3 * * 1  cd /srv/northwind && digline run --suite support.py \
           && digline compare --suite support.py --run latest
```

Take a fresh reference first, so what follows has nothing else in it:

```console
$ digline promote --suite support.py --run latest --replacing 2026-08-26T16-08-16-214505-00-00-2ba590fc617bbd5a
tenant 'northwind' · support baseline set to 2026-08-26T16-09-22-257722-00-00-ec1c0061f461d5e3
```

Now the provider ships. Only `app.py` changes, and not by your hand —
`support.py` is not shown again below because it does not change, which is the
whole point of this trigger:

```python
# app.py
"""The system under test, and the judge.

Nothing here was edited by you. This is what the provider returns now.
"""

import random
from pathlib import Path

ANSWERS = {
    "where-is-my-order": "Order 4821 ships Thursday.",
    "how-do-i-return": "Any item, within 30 days, unused.",
    "is-it-waterproof": "Rated IPX4: splashes yes, swimming no.",
}


def reply(question_id: str) -> tuple[str, float]:
    """Your model call. Canned, so this page needs no key."""
    text = ANSWERS[question_id]
    return text, 0.004 + 0.001 * len(text) / 100


def judge(prompt: str) -> float:
    """Your judge model — reproducible on purpose, see chapter 2."""
    counter = Path("votes.txt")
    asked = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(asked + 1))
    if "Northwind Support" not in prompt:
        return 0.4
    return 0.6 if random.Random(asked).random() < 0.25 else 1.0
```

```console
$ digline run --suite support.py
2026-08-26T16-24-18-887777-00-00-ec1c0061f461d5e3

$ digline compare --suite support.py --run latest
4 checks got worse compared with the reference. Every case could be judged. 1 case is suspended. The suite's checks are unchanged from the reference.

how-do-i-return · llm_rubric · Went from passing to failing (0.920000 → 0.400000).
how-do-i-return · contains · Went from passing to failing (1.000000 → 0.000000).
where-is-my-order · llm_rubric · Went from passing to failing (0.840000 → 0.400000).
where-is-my-order · contains · Went from passing to failing (1.000000 → 0.000000).
```

Read the last sentence of the headline: **the suite is unchanged from the
reference.** Nothing in the repository moved, and four checks are red. That
sentence, on a run nobody launched by hand, is the provider's signature — and it
is the only way you find out on the Monday rather than from a customer on the
Thursday.

The response is not to re-promote. It is to decide: pin the old version if you
still can, or accept the new behaviour and take a new baseline under it — with
the diff of that baseline in the pull request, which is the record of what
changed and when.

### Trigger five — a real case went wrong in production

A customer asks something you never thought to test, gets a bad answer, and
tells you. The fix is ordinary work. What is not ordinary, and what this trigger
is about, is that **the case joins the suite and stays there for good.**

Today the gesture is by hand, and it is small. The reported question becomes a
`Case`, and the answer they should have had becomes its `expected`:

```python
# app.py
"""The system under test, and the judge.

The model is pinned again. The reported answer is still the wrong one.
"""

import random
from pathlib import Path

ANSWERS = {
    "where-is-my-order": "Order 4821 ships Thursday. — Northwind Support",
    "how-do-i-return": "Any item, within 30 days, unused. — Northwind Support",
    "is-it-waterproof": "Rated IPX4: splashes yes, swimming no. — Northwind Support",
    "return-a-gift": "Any item, within 30 days of purchase. — Northwind Support",
}


def reply(question_id: str) -> tuple[str, float]:
    """Your model call. Canned, so this page needs no key."""
    text = ANSWERS[question_id]
    return text, 0.004 + 0.001 * len(text) / 100


def judge(prompt: str) -> float:
    """Your judge model — reproducible on purpose, see chapter 2."""
    counter = Path("votes.txt")
    asked = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(asked + 1))
    if "Northwind Support" not in prompt:
        return 0.4
    return 0.6 if random.Random(asked).random() < 0.25 else 1.0
```

```python
# support.py
"""The suite: who, where, what is checked, on what."""

import app
import rules
from digline.core import (
    Contains,
    CostBudget,
    JudgeReply,
    Levenshtein,
    LlmRubric,
    Repeated,
)
from digline.run import Case, Response, Suite


def judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=app.judge(prompt), reason="judged")


def target(case: Case) -> Response:
    text, cost = app.reply(case.id)
    return Response(output=text, cost_usd=cost)


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="support",
    assertions=[
        Contains(needle="Northwind Support"),
        Repeated(
            inner=LlmRubric(
                rubric="Does the reply answer the question?",
                judge=judge,
                threshold=rules.THRESHOLD,
                tolerance=rules.TOLERANCE,
                floor_standard_errors=2,
            ),
            samples=rules.SAMPLES,
            min_agreement=rules.AGREEMENT,
        ),
        CostBudget(max_usd=0.02, tolerance=0.05),
        Levenshtein(threshold=0.85, tolerance=0.05),
    ],
    cases=[
        Case(id="where-is-my-order", expected=app.ANSWERS["where-is-my-order"]),
        Case(id="how-do-i-return", expected=app.ANSWERS["how-do-i-return"]),
        Case(
            id="is-it-waterproof",
            expected=app.ANSWERS["is-it-waterproof"],
            suspended="the IPX rating is under review, ticket 412",
        ),
        # Reported by a customer on 26 August: they asked about returning a
        # gift and were told the purchase-date policy. This is the answer they
        # should have had, and it stays here now.
        Case(
            id="return-a-gift",
            expected="Gifts can be returned within 30 days of delivery. — Northwind Support",
        ),
    ],
)
```

Two things came with the new case. `Levenshtein` joined the assertions, because
an `expected` nothing reads is a comment — and since every assertion applies to
every case, the other three cases need an `expected` too. That is the shape of
the suite talking: a check that compares against an expected value is a decision
about the whole suite, not about one case.

```console
$ digline run --suite support.py
2026-08-26T16-24-36-803385-00-00-e5881dce5cab0761

$ digline compare --suite support.py --run latest
Nothing got worse compared with the reference. 1 check moved within noise. 3 checks are on the line: the bands they measured cover their thresholds. Every case could be judged. 1 case is suspended. The suite changed since the reference, so these numbers compare different rules. The cases changed since the reference: 1 added (return-a-gift). The cases both hold are compared as before. 1 of the cases added since the reference fails in this run: return-a-gift.
```

Two things are not said on that page, and only one of them is left unsaid on
purpose.

The second sentence is the one that moved. The rubric on `how-do-i-return`
did drop — `0.920000` to `0.760000`,
[chapter 2 all over again](#2-the-judges-noise-one-run-two-runs) — and it is
not in the list of regressions, because the check declared a width and `0.76`
falls inside the floor that width buys: the baseline's five votes have a
standard deviation of `0.178885`, so one mean's standard error is `0.080000`
and the movement's is `√2` times that, `0.113137`. Two of those either side
of `0.920000` reach down to `0.693726`, and the drop is `1.414` of them. The
headline says so out loud rather than staying quiet: a run that is clean
because nothing moved and a run that is clean because what moved was noise
are two different states of the world, and a reader is owed both.
`digline report` carries the line itself, with the floor and what it was
computed from.

And there is the trap, in the other silence. The case you just added, the one
that reproduces the customer's complaint, is named in the last two sentences:
that it arrived, and that this run fails it. Before
1.5.0, how it went was not said at all. **That is all `compare` says of it.** It
is `new`, not `regressed`: there is nothing in the baseline to compare it with,
so its failure moves no exit code, and which check failed, and by how much, is
not in the headline. On the day a case is added, the run is what you read. An aggregate the suite declares, an accuracy or a precision,
says the same from the other side: it counted one case more than the
reference did, and `compare` sets the two figures side by side as *not a
movement of one another* rather than as a rise or a fall, until a reference
that holds the case is promoted.

```python
# failing.py
"""Every check the latest run did not pass.

The day a case is added there is nothing in the baseline to compare it with, so
`compare` calls it `new` rather than `regressed`, and names it if it failed
without saying which check or by how much. The run itself says.
"""

from digline.host import load_suite
from digline.store import FileResultStore

suite, _module = load_suite("support.py")
store = FileResultStore(".")
latest = store.read_run(store.scan_runs(suite.tenant, suite.name).runs[-1])

short = 0
for case in latest.results:
    for verdict in case.verdicts:
        if verdict.status != "pass":
            short += 1
            score = "—" if verdict.score.score is None else f"{verdict.score.score:.3f}"
            print(
                f"{case.case_id:<18} {verdict.score.name:<12} {verdict.status:<5} {score}"
            )
print(
    f"{short} check{'' if short == 1 else 's'} not passing, over {len(latest.results)} cases"
)
```

```console
$ python failing.py
return-a-gift      levenshtein  fail  0.623
1 check not passing, over 4 cases
```

`0.623` is the customer's complaint, reproduced, in the repository, on demand.
Now fix the system — one string in `app.py`:

```python
# app.py
"""The system under test, and the judge.

The reported answer is fixed. The case that caught it stays in the suite.
"""

import random
from pathlib import Path

ANSWERS = {
    "where-is-my-order": "Order 4821 ships Thursday. — Northwind Support",
    "how-do-i-return": "Any item, within 30 days, unused. — Northwind Support",
    "is-it-waterproof": "Rated IPX4: splashes yes, swimming no. — Northwind Support",
    "return-a-gift": "Gifts can be returned within 30 days of delivery. — Northwind Support",
}


def reply(question_id: str) -> tuple[str, float]:
    """Your model call. Canned, so this page needs no key."""
    text = ANSWERS[question_id]
    return text, 0.004 + 0.001 * len(text) / 100


def judge(prompt: str) -> float:
    """Your judge model — reproducible on purpose, see chapter 2."""
    counter = Path("votes.txt")
    asked = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(asked + 1))
    if "Northwind Support" not in prompt:
        return 0.4
    return 0.6 if random.Random(asked).random() < 0.25 else 1.0
```

```console
$ digline run --suite support.py
2026-08-26T16-24-37-046803-00-00-e5881dce5cab0761

$ python failing.py
0 checks not passing, over 4 cases

$ digline promote --suite support.py --run latest --replacing 2026-08-26T16-09-22-257722-00-00-ec1c0061f461d5e3
tenant 'northwind' · support baseline set to 2026-08-26T16-24-37-046803-00-00-e5881dce5cab0761
```

The bug is fixed and, more to the point, it is now *guarded*: `return-a-gift` is
in the baseline, and the day some future prompt change breaks it again the
comparison will say so by name. A suite grows this way — one customer at a time
— and that growth is the part of it worth the most.

Doing it by hand is the part that will not last. A production failure carries
the customer's own text, which is exactly what must not be pasted into a
repository, and choosing an `id` by hand is how two cases end up sharing one.
Both are the job of the production-to-repository bridge — anonymisation
mandatory, `case_id` generated by digline and by nobody else — designed in
[ADR 0002](adr/0002-three-worlds-and-where-the-data-lives.md) and not yet built.
Until it is, the gesture above is the whole of it, and it is worth the minute it
takes.

> **Corrected 2026-09-27.** The paragraph above says the bridge makes
> anonymisation mandatory. It cannot. The input is what a judge judges, so
> removing the customer's text removes the case.
>
> The bridge's regime is **pseudonymisation**:
> - what it writes into your repository carries identifiers and no text;
> - the mapping from an identifier back to its case stays with the customer,
>   inside their perimeter.
>
> **That is still personal data**, and it does not take data-protection law
> off. What it buys is that your repository alone identifies nobody. ADR 0002's
> *Consequences* has the reasons.

### When the new case expects something of its own

`Levenshtein` above asked every case for an
`expected`, because a check holds for every case it is asked. Often what the
reported case needs is narrower: its answer must say *30 days of delivery*,
and no other case's has to. Ask that of this case alone by giving it an
expectation, `Case(id="return-a-gift", expect={"must": "30 days of
delivery"})`, and giving the suite one check that reads it by name,
`Contains(needle_from="must")`. Nothing else changes in `support.py`, and this
chapter's files stay as they are: the API reference has
[the whole of it](api.md#an-expectation-per-case-needle_from-affix_from-rubric_from).

`return-a-gift` is held to its own needle. `where-is-my-order` declares no
`must`, so it is not asked the check, and the line before the run says so:
*contains is not asked of 1 case, which declares no expect.must*. When a
second report brings a second phrase, that case gets its own `must`, and the
suite gains no check. If a needle is rewritten later, `digline compare` pairs
the two runs as the same check, because the check reads the key and not the
text, and it says *the case's expectation changed* beside the row.
([API reference](api.md#an-expectation-per-case-needle_from-affix_from-rubric_from))

### What the run remembers

Triggers four and five both end in the same question — *what was it, exactly,
that changed?* — and until now this guide could not answer it. The commit says
`-dirty`. The configuration says it did not move. Neither says which prompt, or
for an agent which instructions and tool definitions, produced these verdicts,
and by the time anyone asks, the working tree has moved on.

So a suite can declare the files that **are** the thing under test, and every
run records their content and their digest:

```python
# support.py
"""The suite: who, where, what is checked, on what."""

from pathlib import Path

import app
import rules
from digline.core import (
    Contains,
    CostBudget,
    JudgeReply,
    Levenshtein,
    LlmRubric,
    Repeated,
)
from digline.run import Case, Response, Suite


def judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=app.judge(prompt), reason="judged")


def target(case: Case) -> Response:
    text, cost = app.reply(case.id)
    return Response(output=text, cost_usd=cost)


suite = Suite(
    tenant="northwind",
    environment="staging",
    name="support",
    assertions=[
        Contains(needle="Northwind Support"),
        Repeated(
            inner=LlmRubric(
                rubric="Does the reply answer the question?",
                judge=judge,
                threshold=rules.THRESHOLD,
                tolerance=rules.TOLERANCE,
                floor_standard_errors=2,
            ),
            samples=rules.SAMPLES,
            min_agreement=rules.AGREEMENT,
        ),
        CostBudget(max_usd=0.02, tolerance=0.05),
        Levenshtein(threshold=0.85, tolerance=0.05),
    ],
    # The file that *is* the thing under test. Its content and its digest go
    # into every run, so the baseline carries the system that produced it.
    artifacts=[Path("app.py")],
    cases=[
        Case(id="where-is-my-order", expected=app.ANSWERS["where-is-my-order"]),
        Case(id="how-do-i-return", expected=app.ANSWERS["how-do-i-return"]),
        Case(
            id="is-it-waterproof",
            expected=app.ANSWERS["is-it-waterproof"],
            suspended="the IPX rating is under review, ticket 412",
        ),
        # Reported by a customer on 26 August: they asked about returning a
        # gift and were told the purchase-date policy. This is the answer they
        # should have had, and it stays here now.
        Case(
            id="return-a-gift",
            expected="Gifts can be returned within 30 days of delivery. — Northwind Support",
        ),
    ],
)
```

```console
$ digline run --suite support.py
2026-08-26T16-41-23-002407-00-00-e5881dce5cab0761

$ digline promote --suite support.py --run latest --replacing 2026-08-26T16-24-37-046803-00-00-e5881dce5cab0761
tenant 'northwind' · support baseline set to 2026-08-26T16-41-23-002407-00-00-e5881dce5cab0761
```

Now change one word of the answer — the provider shipping again, trigger four:

```python
# app.py
"""The system under test, and the judge.

Thursday became Friday. One word, nobody's edit, and the suite untouched.
"""

import random
from pathlib import Path

ANSWERS = {
    "where-is-my-order": "Order 4821 ships Friday. — Northwind Support",
    "how-do-i-return": "Any item, within 30 days, unused. — Northwind Support",
    "is-it-waterproof": "Rated IPX4: splashes yes, swimming no. — Northwind Support",
    "return-a-gift": "Gifts can be returned within 30 days of delivery. — Northwind Support",
}


def reply(question_id: str) -> tuple[str, float]:
    """Your model call. Canned, so this page needs no key."""
    text = ANSWERS[question_id]
    return text, 0.004 + 0.001 * len(text) / 100


def judge(prompt: str) -> float:
    """Your judge model — reproducible on purpose, see chapter 2."""
    counter = Path("votes.txt")
    asked = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(asked + 1))
    if "Northwind Support" not in prompt:
        return 0.4
    return 0.6 if random.Random(asked).random() < 0.25 else 1.0
```

```console
$ digline run --suite support.py
2026-08-26T16-41-23-184744-00-00-e5881dce5cab0761

$ digline compare --suite support.py --run latest
Nothing got worse compared with the reference. 2 checks moved within noise. 2 checks are on the line: the bands they measured cover their thresholds. Every case could be judged. 1 case is suspended. The suite's checks are unchanged from the reference. 1 file under test changed since the reference.

  app.py · +2 −2 lines
```

The headline now carries the sentence that was missing from trigger four:
**the suite is unchanged, and one file under test changed.** Same rules,
different system. That is a different fact from either half alone, and it is the
one that tells you where to look — and the line under it says where.

Nothing got worse, and that is the finding rather than a shrug. Two checks
wobbled, inside the floor their baselines measured, and the headline says as
much — so the one unexplained thing on the page is the file that actually moved.

The terminal stops at the tally. `digline report` carries the diff itself, line
by line with context, and so does the comparison screen in `digline view`: a
prompt unrolled in a terminal would bury the regressions it is there to explain,
and both are one command away.

And it is not only a digest. The text is in the baseline, so what the reference
was actually running is recoverable long after the working tree has moved on:

```python
# recover.py
"""The system that produced the baseline, read back out of the baseline.

Not the digest — the text. A digest says two runs differ; the reader three weeks
later needs to know *what* the difference was, and by then the working tree has
moved on.
"""

from digline.host import load_suite
from digline.store import FileResultStore

suite, _module = load_suite("support.py")
baseline = FileResultStore(".").read_baseline(suite.tenant, suite.name)
assert baseline is not None

for path, artifact in sorted(baseline.artifacts.items()):
    text = artifact.text or ""
    print(f"{path}  {artifact.sha[:12]}  {len(text.splitlines())} lines")
    for line in text.splitlines():
        if "ships" in line:
            print(f"    baseline says: {line.strip()}")

for line in open("app.py", encoding="utf-8"):
    if "ships" in line:
        print(f"    the tree says: {line.strip()}")
```

```console
$ python recover.py
app.py  5f759f1c822b  31 lines
    baseline says: "where-is-my-order": "Order 4821 ships Thursday. — Northwind Support",
    the tree says: "where-is-my-order": "Order 4821 ships Friday. — Northwind Support",
```

A committed baseline is now the whole story: the verdicts, the configuration
that judged them, and the system that produced them.

One thing it is **not**, by default: something that leaves. A prompt is your
file, and it is also where an end company's rules end up — eligibility
conditions, thresholds, the phrasing legal insisted on. So a redacted run keeps
the path and drops both the text and the digest, and a suite that wants
otherwise says `Disclosure(artifact_body=True)` in one line that goes through a
review, like every other widening of a perimeter.
A declared file outside the perimeter is refused when the run is made; one under
`.digline` or `.git` is refused by the command that would let it cross. Neither is
dropped in silence.

The digest goes because a digest is a *verifier*. A prompt is not drawn from a
large space — you wrote the template, the customer tuned the numbers in it — so
a few thousand candidates hashed against a leaked digest give the text back, and
with it the rules. The cost of dropping it is real and stated: a comparison of a
redacted run says `unknown` about its artifacts rather than `same`, because it
genuinely cannot tell. The reasoning is
[ADR 0003](adr/0003-artifacts-travel-only-when-the-suite-says-so.md).

## The other question: should I switch?

Eight chapters of holding a line, and then one morning you want to *move* it.
A different prompt. Another model. Temperature 0.3 rather than 0.7. You run
both, and `compare` is the wrong tool for what you are now asking: it holds a
run against the **approved** reference, and the whole point is that you have
approved neither of these.

`digline diff` takes two runs and judges neither. Two keys, in either order —
`latest` resolves on both, as everywhere else:

The keys in the next block stand in for two of your own, and the numbers
beside them are an example of the shape, not a measurement: running the files
did not produce it.

```text
$ digline diff --suite support.py <key of run A> latest
2026-09-04 13:55  <key of run A>  staging
2026-09-04 13:56  <key of run B>  staging

  The systems differ: temperature 0.3 vs 0.7.

2 of 2 checks differ: 2 favour 2026-09-04 13:55. 2 of 2026-09-04 13:55's advantages exceed both runs' observed intervals.
```

It **always exits 0**. That is not an oversight and not a missing `--strict`:
an exit code is a verdict, a verdict needs an approved reference, and calling
one of two candidates the reference is the decision you opened the terminal to
make. Nothing here gates a pipeline, and `--json` carries no `worse` field.

Everything chapter 3 bought you is still working. Where both runs were sampled,
the report says whether an advantage clears the intervals both of them observed
— which is the difference between *"B is better"* and *"B was luckier this
afternoon"*. Where the intervals overlap it says the two are not distinguishable
by that check, as evidence beside the count and never as an excuse: neither run
has the standing to overrule the other.

Swap the arguments and you get the same report with the columns exchanged. No
"before", no "after", no "regressed" — none of those words is true of two runs
neither of which was approved. What a diff refuses, and why the target is
deliberately free where the rules and the judge are not, is in
[`diff.md`](diff.md).

## Where to go next

- [`metrics.md`](metrics.md) — a card per assertion and aggregate: when to reach
  for it, what it produces, what to watch out for
- [`api.md`](api.md) — the reference: what is imported from where, every
  parameter, custom assertions
- [`view.md`](view.md) — the browser UI, which is where chapters 4 and 6 are a
  table instead of a script
- [`diff.md`](diff.md) — two runs, neither of them a baseline: the section above
  in full
- [`retrieval-gate.md`](retrieval-gate.md) — a gate on a retriever's section
  ids, with exact checks and no model called
- [`agents.md`](agents.md) — an agent held on its steps and its email: which
  checks hold whatever path it takes, and how much a judged score moves on its
  own
- [`adr/`](adr/) — why the fixed decisions are fixed
