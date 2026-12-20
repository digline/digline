# `digline diff` — two runs, neither of them a baseline

`digline diff` answers **should I switch?** Prompt A or prompt B.
`claude-haiku-4-5` or `gpt-5-mini`. Temperature 0.3 or 0.7. Two candidates,
both measured, and **neither approved by anybody** — which is what separates it
from `digline compare`, where one side is the approved reference and the exit
code gates your pipeline on the answer.

Neither side being approved is not an accident of how you ran it: approving one
of them is the decision you are trying to make.

It is a **report, never a verdict.** It always exits 0 on a completed report,
whatever the report says. Nothing about it gates anything, and that is not a
missing feature: a verdict exists only against an approved reference, and a tool
that exited 1 because run B scored lower than run A would be asserting that A
was the standard — which is exactly the thing nobody decided. The reasoning is
in [ADR 0008](adr/0008-the-two-run-report.md).

**`--root`** names the root, the directory that holds `.digline/`, where the
two runs are read from. Without it, the root is the working directory, or,
where a `digline.toml` at the repository's top declares roots, the declared
root the command was started in, or the only one the file declares ([where digline lives in a repository](repository.md)).

## Using it

Two run keys, in either order:

```console
$ digline diff --suite suite.py 2026-09-04T13-55-47-725244-00-00-331b1cfd9709f0cd latest
2026-09-04 13:55  2026-09-04T13-55-47-725244-00-00-331b1cfd9709f0cd  staging
2026-09-04 13:56  2026-09-04T13-56-48-910510-00-00-331b1cfd9709f0cd  staging

  The systems differ: temperature 0.3 vs 0.7.

2 of 2 checks differ: 2 favour 2026-09-04 13:55. 2 of 2026-09-04 13:55's advantages exceed both runs' observed intervals.

how-do-i-return · llm_rubric · 2026-09-04 13:55 0.950000, 2026-09-04 13:56 0.800000. Observed intervals 0.900000–1.000000 across 3 samples and 0.750000–0.850000 across 3 samples do not overlap.
where-is-my-order · llm_rubric · 2026-09-04 13:55 0.950000, 2026-09-04 13:56 0.800000. Observed intervals 0.900000–1.000000 across 3 samples and 0.750000–0.850000 across 3 samples do not overlap.
```

No suite on this page produces the block above, and no test replays it. It
shows the form of the answer: the model and the judge behind its scores are not
named here.

`latest` resolves on either argument, the same as everywhere else.

The two runs are bound to their labels on the first two lines, and everything
below names them by label. **Swapping the arguments swaps the columns and
nothing else** — the same checks, the same counts with the two "favour" figures
exchanged, the same intervals, the same refusal or lack of one. There is no
"reference", no "before" and "after", no "regressed" and "improved", because
none of those words is true of two runs neither of which was approved.

The report **opens by naming what differs about the systems**, before it says
what that did to the scores. That is why you opened it.

**It closes with what a sample cost and took.**
For each run: the mean and median of its recorded answers' cost and time, or,
for a run that recorded none, the mean cost from its bill and nothing else.
Then what moved, as the second run's figure minus the first's, in argument
order, so swapping the arguments flips the sign and nothing else. Terminal
text only: `--json` carries none of it.

## The strongest sentence it will say

> 2 of 2026-09-04 13:55's advantages exceed both runs' observed intervals.

Read it carefully, because it is deliberately weaker than it could be. It does
**not** say the 13:55 run is better. It says that on two checks that run scored
higher, *and* the two runs' measured min–max intervals do not overlap — so the
difference is larger than the wobble either run showed on its own.

It appears only where both sides were sampled, since an interval needs
[repeated samples](adr/0006-repeated-samples-and-the-noise-floor.md) to exist.
A check sampled on one side and not the other is still counted as differing, and
is left out of this figure: there is no second interval for the first to be
disjoint from. When no pair was measured on both sides — a suite at `samples=1`,
which is most suites — the sentence is **not printed at all**, rather than
printed as "0 of …", which would report an absent measurement as a null result.

Where two intervals **do** overlap, the row says so:

> Observed intervals 0.700000–0.990000 across 5 samples and 0.600000–0.950000
> across 5 samples overlap, so these two are not distinguishable by this check.

That note is evidence beside the count, **not an excuse**. The difference is
still counted. This is the one place `diff` parts company with `compare`: there,
a movement inside the baseline's interval is reported as unchanged, because the
baseline is the promoted, reviewed measurement and has the standing to say what
its own noise is. Here neither run has that standing, so no interval is allowed
to overrule a difference — it is reported beside it and you weigh it.

A check one run passes and the other fails is counted as a difference, and
**no interval is compared with it**, for the reason
[ADR 0006 §6](adr/0006-repeated-samples-and-the-noise-floor.md) gives: the
intervals did not decide the change of outcome, so they are not printed beside
it. The row says so in place of an interval:

> 2026-09-04 11:40 passes this check and 2026-09-04 09:12 does not. No interval
> was measured for it on both sides, and digline has no floor for a change of
> outcome: this says the two differ, not whether the change goes beyond what
> either run does on its own.

Where both sides were sampled the second sentence names the intervals instead,
and it is the same absence. **There is no floor for a change of outcome**: no
figure in `diff` says how many repeats of each run it would take before a pass
against a fail stops being something either run might do on its own. Where the
head speaks of intervals, it counts these apart, so that the "favours" figure
it opened with adds up:

> 3 of 3 checks differ: 3 favour 2026-09-04 11:40. 1 difference sits inside both
> runs' observed intervals, so no claim can be made about it. 1 difference is a
> pass against a fail, which no interval was compared with. 1 of 2026-09-04
> 11:40's advantages exceeds both runs' observed intervals.

## What it refuses

Two runs are only worth diffing if they were measured the same way. Two
refusals, both exiting `64` like any other usage error:

**Different rules.** The two runs must share a `config_hash` — the same
assertions, the same thresholds, the same tolerances, the same `samples`.

```console
$ digline diff --suite suite.py <run-a> <run-b>
digline: DifferentSuitesError: the two runs were produced under different suites (config_hash 331b1cfd9709f0cd against 8c1d0a44be71f209): a diff between them would compare the rulers, not the systems — re-run one side under the other's suite. What differs: contains threshold 0.6 -> 0.5 (loosened). To diff them, run the suite again under the rules of the run you keep: digline run --suite SUITE, with SUITE the suite's file.
```

You will meet this one. Tuning a threshold between two candidate runs moves the
hash, and the two runs then measure against different bars.

**A partial measurement is read beside one taken the same way.** Its
`config_hash` is its own wherever its samples are not the suite's, so a run of
the suite and a partial measurement at another count are refused here, and the
refusal gives the command that makes the partial's pair:
`digline run --suite SUITE --case <the same cases> --samples <the same count>`,
with the `--min-agreement` it was launched with, if any, since the floor is not
recorded in the run. A partial measurement taken at the suite's own samples
and floor keeps the suite's hash, and is read beside a run of the suite too.

**Identical is not within tolerance.** The headline counts a check whose two
scores are equal as *unchanged*, and one whose scores moved by less than its
tolerance as *within tolerance*. `diff --json` keeps both in
`within_tolerance`, as it always did.

**It names them.** The refusal stands — a difference measured across two sets of
rules compares the rulers and not the systems — but it says *which* rule moved
and which way, rather than leaving you to find it. Five at most, then a count of
the rest. The one it cannot name is the agreement floor: `min_agreement` is not
recorded in a run, so two suites can differ in it and the refusal will say
nothing about it (ADR 0028 §5).

**Different judges.** The set of `provider/model` identities that graded must
match. A judge that moved is a *scale* that moved, and a difference measured on
two scales is not a difference.

```console
$ digline diff --suite suite.py <run-a> <run-b>
digline: DifferentJudgesError: the two runs were graded by different judges (anthropic/claude-haiku-4-5 against openai/gpt-5-mini): the instruments differ, so a difference between these scores is not a difference in the systems — re-run one side under the other's judge
```

A suite that declares no judge at all — `Contains`, `Regex`, `JsonSchema`, or a
plain function — records no identity on either side, and diffs fine. But a run
that recorded a judge against one that recorded none is **also** refused: it
cannot be established that the two were graded by the same instrument, and
"cannot be established" is not the same as "they match".

**The target is free**, and that freedom is the whole feature. Two models, two
temperatures, two prompts, two endpoints — that is the question `diff` exists to
answer, so it is never a refusal.

**A partial measurement is read, from 1.7.0.** `digline run --case ID
--samples N` writes one ([the API page](api.md#a-partial-measurement-run-case-and-samples)),
and `compare` refuses it; `diff` reads it on either side. Two partial
measurements are paired at one sample count, the rule above: at two counts
the `config_hash` differs, and the pair is refused. A partial measurement
taken at the suite's count, `--case` alone, pairs with a run of the suite:
the cases both runs hold are paired and the rest are listed on one side,
and an aggregate is read on the cases both runs judged, by `compare`'s rule
([ADR 0078](adr/0078-the-aggregate-over-the-cases-both-runs-judged.md) §6).
The header names the side that is partial first: *"right is a partial
measurement: 1 case × 3 samples, where the suite asks 3. An aggregate is read
on the cases both runs judged"*
([ADR 0076](adr/0076-a-partial-measurement.md) §3).

## `--json`

```console
$ digline diff --suite suite.py --json counts <run-a> <run-b>
```

`--json counts` gives the figures; `--json full` adds every check and the
configuration deltas. The value is **mandatory**, unlike `compare --json`: this
command takes two positional run keys, and an optional-valued flag in front of
them makes the argument parser swallow the first key.

The structure is symmetric — `sides.left` and `sides.right`, `favours_left` and
`favours_right`, `left_exceeds` and `right_exceeds` — and **there is no `worse`
field**. Its absence is the point, not an omission: there is nothing here for a
pipeline to gate on, which is why `diff` is a separate command rather than a
flag on `compare`. If you want a gate, use `compare`; that is what a gate is
for.

Each of `sides.left` and `sides.right` carries `note` beside its `key`: what
resolving that argument stepped over, the line printed on stderr, and empty for
a key typed by hand. Two arguments, so there can be two notes.

```json
{
  "counts": {
    "differing": 2, "favours_left": 2, "favours_right": 0,
    "within_tolerance": 0, "only_left": 0, "only_right": 0, "errored": 0,
    "not_applicable": 0,
    "interval_pairs": 2, "left_exceeds": 2, "right_exceeds": 0, "total": 2
  },
  "judges": [],
  "output_version": 9,
  "systems_differ": true,
  "suite": "support",
  "tenant": "northwind"
}
```

## In the view

`digline view` chooses on the same rule. Comparing a run **against the
baseline** — including the default, where you pick no second run — still gives
you the verdict document: that is a run held against an approved reference, and
"did it get worse?" is the right question to ask of it.

Comparing it against **any other stored run** gives you this report instead.

Before ADR 0008 that screen rendered the verdict for every pair, so two
candidates arrived under a heading asking *"Did it get worse?"* beside a column
called *Reference*. It was the diff's need served with the verdict's semantics,
and it shipped a release before the command that answers it properly.

## Which command do I want?

| | `compare` | `diff` |
|---|---|---|
| Question | did it get worse? | should I switch? |
| Against | the approved baseline | another run |
| Exit code | 0 / 1 / 2 — **it gates** | always 0 — it reports |
| Refuses | nothing (it reports and never fails) | different rules, different judges |
| An interval can | call a movement unchanged | note that two runs are not distinguishable |
| `--locale` | defaults to `en` | defaults to `en` |

If you find yourself promoting a candidate, comparing, and promoting back —
stop. That writes into `.digline/<tenant>/baselines/`, which is committed, and
it puts a decision nobody made into somebody's pull request. That workaround is
what this command replaces.
