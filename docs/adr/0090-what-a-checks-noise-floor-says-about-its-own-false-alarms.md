# ADR 0090 — What a check's noise floor says about its own false alarms

- Status: accepted 2026-12-16, by Alessandro Prandini, with the decisions
  listed below (P-1928). Proposed the same day by the session that wrote it,
  at his request (P-1925), in digline#1229, and built in the same pull
  request, which the decisions ask for: *"si costruisce adesso, senza
  aspettare il treno di schema"*
- Shipped: unreleased
- Date: 2026-12-16
- Opens: keys added to `compare --json`, `explain --json` and the MCP
  responses built from them, under `OUTPUT_VERSION = 8` (§6). Nothing in the
  run document: `SCHEMA_VERSION` and `config_hash` do not move
- Amends: [ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md),
  by a dated note under its *Five things this carries* that points here. Its
  text, the correction of 2026-10-21 included, is kept as written
- Assumes: [ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md),
  decision 1 as amended and corrected on 2026-10-21 (the floor is
  `w · √2 · s / √K`, and the tail is a t with K−1 degrees of freedom), decision
  2 (a floor only where `floor_standard_errors` is declared), the third item (a
  binary check is the tolerance's business), the fourth (whatever prints the
  floor prints what it was computed from) and the fifth (a floor from replayed
  samples is a lower bound on live noise);
  [ADR 0006](0006-repeated-samples-and-the-noise-floor.md) §5 (the floor is
  the baseline's, never the run's);
  [ADR 0011](0011-the-mcp-server.md), an added key is not a bump of
  `OUTPUT_VERSION`
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. Decision 3 is about
  defaults that cannot fail; this record states how often a declared floor
  fails when nothing changed, and moves no default
- Number: 0090. Swept on 2026-12-16 across every ref of this repository
  (`git log --all` on `docs/adr/0090-*` and `docs/adr/0091-*`, empty; the
  positive control, `docs/adr/0089-*`, found `e3bf70b2`); the repository had
  no worktree but its own checkout. The highest number taken was 0089
- Owed: the three lines on digline.dev that every new record needs

**Ruled by Alessandro (P-1928), one line each:**

- a. The false-alarm rate is stated per check.
- b. Where a tolerance is wider than the floor, only the upper bound is stated, never the plug-in estimate.
- c. The smallest drop the check reports is stated, with, in the same sentence, that a real worsening of that size is reported about half the time.
- d. For the run, the expected count is stated, the sum of the rates per check: *"in a clean run expect about X of the N checks with a floor to be reported worse"*. Neither the probability that at least one fires nor the union bound is stated. The measurement over n clean runs is later work.
- e. It is built now, without waiting for the schema train. The keys are added, and `OUTPUT_VERSION` does not move, by the precedents.
- f. The alternative of an exact test with an error budget stays rejected, with the count that motivates it.

The draft asked six questions, and the six decisions answer them in order.
The draft's names for the keys were not ruled one by one; §6 names the keys
as built, and says where they differ from the draft.

**How to read the clauses.** *Measured* names the tree it was read on.
*Derived* follows from a record it names. *Ruled* is Alessandro's, above.
Every place cited was read on `main` at `799ad54c`.

## Context

*Measured.* digline measures a check's noise floor and does not tell anybody
how often that check raises a false alarm, or how far it has to worsen before
the gate reports it. A check that declares `floor_standard_errors` gets a floor
of `w · √2 · s / √K` either side of the reference's score
(`digline.core.compare`, `_floor`), and every surface that prints it prints `w`,
`s`, K and the samples beside it (ADR 0050, the fourth item;
`Noise.rendered`, `report/explain.py`'s `_interval`, `report/render.py`). None
of them says what those numbers imply about errors. A search of `docs/guide.md`,
`docs/api.md`, every page under `docs/` and `README.md` for *false alarm*,
*false positive*, *detectable* and *power* finds no rate for the gate: the hits
are about `Precision`, the judge's calibration matrix, and the procedure that
sizes a tolerance by hand (api.md, *The tolerance is measured, not chosen*).

**The one figure there is.** The only quantitative statement of how often an
unchanged check is reported worse sits in a correction inside ADR 0050,
decision 1, dated 2026-10-21, addressed to whoever reads records. It is
repeated here, with its conditions, so that it stands somewhere on its own:

> For a check whose samples are judged scores, with K = 5 judged samples in the
> reference and a declared width of 2 standard errors of the movement, the
> probability that a run of an unchanged system reports the check **worse** is
> about **5.8%**: one tail of a t with K−1 = 4 degrees of freedom, at 2. It is
> about 11.5% without the `√2` the amendment of the same day added. It holds for
> one check, not for a run; where the tolerance does not already absorb the
> movement; and under the assumptions of §1.2 below. It does not count a
> movement from pass to fail, which the floor never covers.

*Measured.* The figure was recomputed for this record with the closed form of
§5, at 0.0581 and 0.1151, and the same function reproduces sixteen tabulated
critical values of the t to within 0.00004 (§5). Since this record was
accepted, the figure and its conditions are also on the page users read,
`docs/guide.md`, *The second control*.

## The decision

### 1. The rate at which an unchanged check is reported worse

*Ruled (a).* For a check whose reference's verdict was sampled and which
declares a floor, `compare` and `explain` state

`false_worse = P(T(K−1) > w)`

where K is the number of the reference's samples that were judged (the
`count` the floor already prints, not the number asked for), and `w` is the
declared `floor_standard_errors`.

**1.1 Why that is the quantity.** *Derived from ADR 0050, decision 1.* A run is
reported worse past the floor when the movement `D` of the mean falls below
`−w · √2 · s / √K`. If nothing changed, `D` has mean 0 and standard deviation
`√2 · sigma / √K`, and `s` is estimated from the reference's K samples alone (ADR
0006 §5). So `D / (√2 · s / √K)` is a t with K−1 degrees of freedom, and the
rate is its upper tail at `w`. It does not depend on `sigma`, which nobody
knows, and that is why it can be stated at all.

**1.2 Its assumptions, written beside it.**
- The judged samples of a check are independent draws, roughly normal, from
  one distribution, in the reference and in the run alike.
- The run is as noisy as the reference. If the reference's samples came from a
  replay, ADR 0050's fifth item says its `s` is a lower bound on live noise: the
  floor is then too narrow, and the true rate is **higher** than the one stated.
  A reference whose `rejudged_from` is set is read as a replay, and the
  sentence says so.
- The rate is an average over the references one could have promoted from the
  same system. For the one reference actually promoted, whose `s` came out
  above or below `sigma`, the rate is different, and digline cannot say which
  way.

**1.3 Where the tolerance is wider than the floor.** *Ruled (b).*
`unchanged` is the tolerance **or** the floor, tried in that order (ADR 0050,
*A break*). A tolerance wider than the floor can only report fewer movements,
so the rate of §1 is then an **upper bound** for the check, and it is stated as
one. That holds only within the assumptions of 1.2: under a replay, the two
corrections go in opposite directions, and the number is neither bound. The
exact rate with the tolerance depends on `sigma`; an estimate of it with `s`
put in place of `sigma` is never stated.

**1.4 Where there is nothing to say, the reading says so.** No rate is stated,
and the sentence says which of these is why:
- the check declares no `floor_standard_errors`;
- the samples are binary, so the tolerance decides (ADR 0050, third item);
- fewer than two samples were judged;
- the samples are all equal.

These are the reasons `_floor` already gives for having no floor, and the two
read them from one function, `_floor_absence`, so they cannot give a check two
different reasons. A check whose reference's verdict was not sampled carries
no reading at all: there is no question to answer.

### 2. The smallest drop the check reports

*Ruled (c).* Beside the rate, the comparison states the smallest drop of the
score that this check reports:

`smallest_reported_drop = max(tolerance, w · √2 · s / √K)`

It is a fact about the rule, read from the reference, and it is exact: no
distribution enters it. It is **not** the smallest worsening the check
*detects*, and the same sentence says so: under §1.2's assumptions, a real
worsening of about that size is reported only about half the time. Saying how
often a given worsening is reported is power, which needs `sigma` and a
noncentral t (§7).

A drop that crosses the threshold is a flip, and a flip is reported whatever
its size. So where the reference passes and its score is closer to its
threshold than this value, the sentence says that a smaller drop is reported
too, because it flips.

*Changed from the draft at acceptance.* The draft said that where §1.4 applies
the floor term is absent, *"so a check with no floor reads its tolerance"*. As
built, a check where §1.4 applies states neither the rate nor the smallest
drop, and the sentence names the reason: for a binary check, which is one of
the four reasons, the drop that matters is a flip, and *"reported about half
the time"* beside its tolerance would be false. The prompt that accepted this
record asks the reading, where there is nothing to say, to say so.

### 3. What they do not say, written beside them

Each of these is in the same sentence as the rate or the one after it,
wherever the rate is printed. None is in a footnote:

- **For one check, not for the run.** *"That is a rough expectation for this
  check alone, not for the whole run."*
- **A flip is not covered.** *"A drop from pass to fail is reported whatever
  this number says."*
- **A floor from replayed samples is a lower bound on the true noise.**
  *"The reference's samples were judged again over stored answers, which vary
  less than a live run, so the real rate is higher than this."*
- **With no declared floor, nothing is stated**, and the sentence names the
  reason from §1.4 instead of falling silent.
- **The checks of a run are not independent.** This is why the run's figure
  is a count and not a probability (§4).

### 4. The rate for the whole run

*Ruled (d).* The run states the **expected count**: the sum of the stated
rates over the checks with a floor. A sum of expectations is the expectation
of the sum whether or not the checks are independent, so the count needs no
independence; it inherits §1.2's assumptions, and it leaves out flips and the
checks with no floor, and says so. Where some of the rates are upper bounds,
the sentence says that the count is one too; where some reference's samples
came from a replay, it says that the real count is higher.

The probability that at least one check fires, and the union bound
`min(1, sum of rates)` the draft offered beside the count, are **not** stated.
The measurement over n clean runs, the draft's §4 (c), is later work.

The count is taken over the rows `Comparison.counts` counts: a calibration
case and a reviewed answer measure the judge, and an incomparable row is no
movement, so neither is in it.

*Noted 2026-12-17 (P-1933).* Three changes to what is shown, none to what is
computed:

- **Nothing is stated on a row about the judge**, a reviewed answer's or a
  calibration case's. Being reported worse is a count of the system's checks,
  and those rows are not in it, so a rate there had no meaning. The reading is
  absent, never zero.
- **The run's spread is said beside the reference's**, as two numbers on each
  check. The rate assumes a run as noisy as the reference (§1.2). The floor
  stays the reference's (ADR 0006 §5). *The words that went with the numbers
  were replaced before any release by the amendment below.*

*Amended 2026-12-17 (P-1939), accepted by Alessandro with the prompt that asked
for it.* **Whether the run was noisier than its reference is said once, for the
run.** The note above first added a line per check, and a count of the checks
noisier than their reference. About half of the checks of a clean run are, by
chance, so neither said anything. Both were removed unreleased.

**The rule.**

- **One number per case:** the sum, over its checks, of `ln(s²_run / s²_ref)`,
  where `s²` is the variance of the judged samples on each side. Read from the
  two standard deviations as stored, at six decimals. The checks of a case read
  the same answer and move together, so they make one piece of evidence.
- **A signed-rank test on the cases,** one-sided, at 5%. If the two sides are
  equally noisy, swapping them changes nothing, so each number is as likely to
  be positive as negative, whatever the shape of the noise and however the
  checks of a case move together. The reference distribution is counted over
  every way of signing the sizes observed, so ties do not break it.
- **The normal approximation is used only past 100 cases.** At 100 the exact
  count takes about a hundredth of a second, and it grows with the cube of the
  cases. The approximation's level at 101 cases is 5.0%, with no ties or with
  sizes tied by twos or tens, and 5.5% if every size is the same.
- **A case whose number is exactly zero leaves the test.**
- **At least five cases.** Five numbers all positive happen by chance 1 time in
  32; four, 1 time in 16, so four cases can never reach 5%. Below five the
  sentence does not appear, and the report says there were not enough cases.
- **The same number of judged samples on both sides,** for every check read.
  With different numbers, swapping the two sides is no longer neutral. So a
  check judged a different number of times leaves, alone, whichever side has
  fewer, and the report says how many did. One unjudged sample is enough for
  that. If fewer than five cases are left, the sentence does not appear, as
  above. *Changed the same day, before any release (P-1942):* this first
  silenced the whole run, so one lost sample in one check did.

**Which checks are read:** those of the system that declare a floor and have at
least two judged samples on both sides. A check whose samples are all equal on
one side has no ratio and leaves its case's sum, and so does one whose samples
are all 0 or 1 on one side, because that variance only restates the mean. Each
reason is applied **to either side alike**: leaving a check out for what the
reference alone shows would make the run look noisier by construction. A case
with no check left is not read.

**The checks that were still on one side are counted, both ways:** how many
varied in this run and not in the reference, and how many the other way round.
A check left out for its number of samples is in neither count, because more
samples vary more often.
No probability is attached. On scores that move in steps, a clean run has some
of each by chance, and the report says so.

**What it assumes.** The cases are independent of each other. It assumes no
normal noise, and it reads only checks judged as many times on both sides.

**What its silence means:** nothing. It is not evidence that the noise is the
same.

**Measured.** Simulated runs, 8000 per setting, with no model called; 20 checks
in 20, 10 or 5 cases; scores rounded to steps of 0.05, 0.10, 0.25 or 0.50; a
judge with regular noise, and one that jumps five times as far on one sample in
ten; checks of a case independent, half correlated or moving as one.

| Judged samples | Says *noisier* when nothing changed, at most | Sees noise ×1.5 | Sees noise ×2 |
|---|---|---|---|
| 3 | 4.0% | 0–59% | 0–94% |
| 5 | 5.0% | 4–89% | 15–100% |
| 10 | 5.2% | 34–100% | 72–100% |

The simulation's own error near 5% is about 0.24 points, so 5.2% is compatible
with 5%. The two columns on the right are for steps of 0.05 and 0.10, over all
the runs, those with too few cases included. How much the rule sees depends on
the suite: more cases and more samples help, and coarse scores with few samples
leave it almost blind.

**With samples lost, measured the same way:** 3, 5 and 10 samples, the same
three shapes of suite, steps of 0.05, both judges. Samples were lost at random,
5% or 15% on both sides or 10% in the run alone, or three times as often where
the score was far from the middle, on both sides or in the run alone. When
nothing else changed, the rule said *noisier* in at most 4.6% of runs. What it
costs is reach. With 10 samples and 5% of them lost on both sides, more than
half of the checks leave.

**The rule tried first, and why it was dropped.** It summed `ln(s²_run /
s²_ref)` over the checks, took each term's variance as `2·trigamma((K−1)/2)`,
which is right for normal noise, counted the checks of a case as moving
together, and spoke above the 95th percentile of a normal. On runs where
nothing changed it spoke, at most:

| Judged samples | Regular noise | A judge that sometimes jumps |
|---|---|---|
| 3 | 0.7% | 2.2% |
| 5 | 4.2% | 10.0% |
| 10 | 6.2% | 18.2% |

A judge that sometimes jumps makes the variance of a few samples far less stable
than that formula says, and with one check per case nothing offsets it. It could
speak from a single case, where the rule kept needs five. That is what the
guarantee costs.

### 5. The t tail, in pure code

`digline.core` imports only the standard library, which in
`core/compare.py` is `math` and `statistics`. `statistics` has `NormalDist`
and no t. The tail is `digline.core.student.upper_tail`, in `math` alone.

K−1 is always a positive whole number, so the tail has a closed finite form
(Abramowitz and Stegun, 26.7.3 and 26.7.4). With `theta = atan(t / √df)`:

- **df odd:** `A = (2/pi)(theta + sin theta · (cos theta + (2/3)cos^3 theta + … + ((2·4…(df−3))/(1·3…(df−2)))·cos^(df−2) theta))`, and for df = 1 the sum is empty.
- **df even:** `A = sin theta · (1 + (1/2)cos²theta + … + ((1·3…(df−3))/(2·4…(df−2)))·cos^(df−2) theta)`.

Then `P(T > t) = (1 − A) / 2`.

**Precision.**
- There is no iteration and no series to truncate. The error is floating-point
  rounding over at most df/2 terms.
- `1 − A` loses relative precision deep in the tail. In absolute terms it stays
  near 1e-16, and the rate is printed to a few digits.

**How it is verified**, by `tests/test_false_worse.py`:
- against tabulated one-sided critical values at 5% and 2.5% for df = 1, 2, 3,
  4, 5, 9, 10 and 29. Tables round t to three decimals, so the tolerance is
  5e-4;
- against two exact values: at df = 1, `P(T > 1) = 1/4`; and at df = 2,
  `P(T > t) = (1 − t/√(t²+2))/2`;
- against ADR 0050's own figures, 0.0581 and 0.1151 at df = 4;
- with a mutation control, a swapped parity branch, which turns the table
  red.

### 6. The contract

*Ruled (e).*

**Keys,** added on a comparison's row (`delta`) and on `explain`'s check
(`fact.check`), beside `noise_width`, `noise_sd` and `noise_judged`, which
were added under `OUTPUT_VERSION = 2` for ADR 0050:

| Key | Type | Value |
|---|---|---|
| `noise_false_worse` | number or `null` | the rate of §1; `null` where §1.4 applies or the check was not sampled |
| `noise_degrees_of_freedom` | integer or `null` | K−1, so a reader can recompute the rate |
| `noise_false_worse_bound` | boolean | the rate is an upper bound (§1.3) |
| `noise_replayed` | boolean | the reference's samples came from a replay; the true rate is higher |
| `smallest_reported_drop` | number or `null` | the value of §2 |
| `smallest_reported_drop_from` | `"tolerance"`, `"floor"` or `null` | which term won |
| `smallest_reported_drop_flips_at` | number or `null` | the distance to the threshold, where nearer (§2) |
| `false_worse_reason` | `"undeclared"`, `"fewer_than_two"`, `"binary"`, `"tied"` or `null` | which reason of §1.4 applies |

*Added 2026-12-17 (P-1933):* `false_worse_reference_sd` and
`false_worse_run_sd`, a number or `null`, the standard deviation of the judged
samples on each side. On a row about the judge every key of the table is `null`, and the two booleans `false`.

And `expected_false_worse`, an object `{count, of, bounded, replayed}`, on
`compare --json` in every shape and on `explain --json`, `null` there where
the reading is not a comparison.

*Added 2026-12-17 (P-1939):* `run_noise`, on that object, is the reading of §4
as amended: `{state, reason, cases, varied_only_in_run,
varied_only_in_reference, unequal_samples}`. `state` is `"noisier"`,
`"not_detected"` or `"not_assessable"`; `reason` is `"too_few_cases"` where it
is `"not_assessable"`, and `null` elsewhere. `unequal_samples` is how many
checks were left out for their number of samples.

*Changed from the draft at acceptance.* The draft named five keys. Three were
added because a program reads what a person reads: `noise_false_worse_bound`
and `noise_replayed`, the two qualifiers of §1.3 and §1.2, and
`smallest_reported_drop_flips_at`, the threshold clause of §2. The run's object
was named in the draft's §4 and given a shape here.

**Versions.**
- **`OUTPUT_VERSION`:** stays 8. Each key has its entry in `_ADDED`. This is
  the precedent of ADR 0011, where an added key is within the version's stated
  rule, and of every key since.
- **Run document:** nothing is written into it. The values are derived when a
  comparison is read, from what the reference already holds. So
  `SCHEMA_VERSION`, `config_hash` and every stored document are untouched, and
  a reference written before this reads the same way.

**The report, explain and `digline view`.** The report gains a section, *How
often these checks raise a false alarm*, after the run's other readings: the
run's count first, then one line per sampled check. It is absent where no
check was sampled, so such a report is byte for byte what it was. `explain`
prints the same lines after its facts, from the same function,
`report.render.false_alarm_lines`. The comparison page `digline view` serves
is `report.pages.compare_page`, which calls `render_html` on `compare(run,
against)`: the same document, so the same section. The words, in English and
in Italian, are in `report/text.py` under `false_worse.*`; the English rate
reads:

> If nothing changed, a run would report this check worse about 6 times in
> 100. That is a rough expectation for this check alone, not for the whole run,
> and it assumes the check's samples vary in a run the way they varied in the
> reference. A drop from pass to fail is reported whatever this number says. The
> check is reported worse when its score falls more than 0.031623 below the
> reference's (its noise floor). A run's score is noisy too, so a real
> worsening of about that size is reported only about half the time.

*"About 6 times in 100"* instead of *"5.8%"* in prose, so that it is not read as
a measured property of this run. The figure to six decimals is in `--json`.

**Projection.** The values are numbers, which ADR 0034 §4 excludes from
classification, and the two strings are digline's own words, classified as
such in the names gate. They cross where `noise_width` and `noise_sd` already
cross, and nowhere wider.

### 7. Alternatives rejected

- **A normal reference.** ADR 0050's correction already rejected it: at K = 5 it
  understates the rate (one tail at 2 is 2.3% under a normal against 5.8%).
- **Power, or *the smallest worsening detected with probability p*.** This
  needs `sigma` and a noncentral t. With `s` put in place of `sigma` it
  becomes an estimate on top of an estimate at K = 5. Deferred: §2 says what
  can be read exactly, and says that it is not power.
- **A bootstrap of the reference's samples.** At K = 3 to 10 it reproduces the
  samples and not their distribution.
- **An exact test over the run with a declared error budget, abstaining below a
  minimum of evidence.** *Ruled (f): stays rejected.* This is the approach of a
  neighbouring project: per case a sign of win or loss, an exact binomial sign
  test across cases, the error budget divided across the candidates compared,
  and a third exit, *not enough evidence*. Here is what it would cost digline:
  - **Power.** On one check at K samples, a sign test's smallest one-sided
    p-value is `2^−K`: 1/32 at K = 5. With a budget of 0.05 split over 20
    checks, each check needs `2^−K ≤ 0.0025`, so K ≥ 9 samples all moving the
    same way. At the K suites use today, no check would ever be reported
    worse, and the gate would abstain on everything.
  - **Grain.** Collapsing scores to a sign throws away the size of the
    movement, which is what a tolerance and a floor read.
  - **A new verdict state and a new exit code.** That goes against ADR 0001 §1's
    three states and the exit codes AGENTS.md calls the contract. It is far
    more than a reading.
  - **What it gets right, and what this record takes from it.** It declares
    its error rate and its abstention. The rate of §1 is the part of that
    which digline can state without changing what it decides.

## What this record does not claim

- That a check with a low stated rate is a good check. A check can be quiet and blind.
- That the rate holds for the reference actually promoted. It is an average over references (§1.2).
- Anything about checks with no floor, about binary checks, or about flips, beyond saying that nothing is stated.
- That the run's expected count is a probability, or a bound on one. It is a count.

## Test plan

- The tail of §5 against the tables, the exact values, ADR 0050's two figures, and its mutation control.
- Per reason of §1.4, a comparison whose reading names the reason. Plus one control per reason: change it, and the reading names none.
- `smallest_reported_drop` equal to the tolerance where the tolerance is wider, and to the floor where it is narrower, and the flip clause where the threshold is nearer.
- The expected count equal to the sum of the rates each row states, on the core and on the wire.
- The sentences in both locales, with each qualifier present where it holds and absent where it does not, and no word of a promise.
- The keys in `_ADDED`.

All of it is in `tests/test_false_worse.py`, run on real runs through
`execute`, at a declared noise, with no model called.
