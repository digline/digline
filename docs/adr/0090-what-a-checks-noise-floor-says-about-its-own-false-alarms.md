# ADR 0090 — What a check's noise floor says about its own false alarms

- Status: proposed 2026-12-16, by the session that wrote it, at Alessandro
  Prandini's request (P-1925). **Not accepted**: nothing here is ruled, and no
  code follows it until he accepts it
- Shipped: unreleased
- Date: 2026-12-16
- Opens, if accepted: keys added to `compare --json`, `explain --json` and the
  MCP responses built from them, under `OUTPUT_VERSION = 8` (§6). Nothing in
  the run document: `SCHEMA_VERSION` and `config_hash` do not move
- Amends, if accepted: [ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md),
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

**Asked of Alessandro, one line each:**

1. Whether `compare` and `explain` state, per check with a declared floor, the rate at which that check is reported worse when nothing changed (§1).
2. Whether, where a tolerance is wider than the floor, that rate is stated as the bound of §1 alone, or with the plug-in estimate of §1.3 beside it.
3. Whether they state the smallest drop each check reports (§2).
4. What is said about the whole run: nothing, the declared upper bound of §4 (a), or a measurement over clean runs, §4 (c). Not chosen here.
5. The names of the keys of §6, and whether they ride the next release or wait for a train.
6. Whether §7's rejected alternative stays rejected: an exact test with an error budget over the run.

**How to read the clauses.** *Measured* names the tree it was read on.
*Derived* follows from a record it names. *Proposed* is this record's, and
nothing proposed is ruled. Every place cited was read on `main` at `799ad54c`.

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
critical values of the t to within 0.00004 (§5).

## The decision proposed

### 1. The rate at which an unchanged check is reported worse

*Proposed.* For a check whose comparison used a floor from the mean, `compare`
and `explain` state

`false_worse = P(T_{K−1} > w)`

where K is the number of the reference's samples that were judged (the
`count` the floor already prints, not the number asked for), and `w` is the
declared `floor_standard_errors`.

**1.1 Why that is the quantity.** *Derived from ADR 0050, decision 1.* A run is
reported worse past the floor when the movement `D` of the mean falls below
`−w · √2 · s / √K`. If nothing changed, `D` has mean 0 and standard deviation
`√2 · σ / √K`, and `s` is estimated from the reference's K samples alone (ADR
0006 §5). So `D / (√2 · s / √K)` is a t with K−1 degrees of freedom, and the
rate is its upper tail at `w`. It does not depend on `σ`, which nobody knows,
and that is why it can be stated at all.

**1.2 Its assumptions, written beside it.**
- The judged samples of a check are independent draws, roughly normal, from
  one distribution, in the reference and in the run alike.
- The run is as noisy as the reference. If the reference's samples came from a
  replay, ADR 0050's fifth item says its `s` is a lower bound on live noise: the
  floor is then too narrow, and the true rate is **higher** than the one stated.
- The rate is an average over the references one could have promoted from the
  same system. For the one reference actually promoted, whose `s` came out
  above or below `σ`, the rate is different, and digline cannot say which way.

**1.3 Where the tolerance is wider than the floor.** `unchanged` is the
tolerance **or** the floor, tried in that order (ADR 0050, *A break*). A
tolerance wider than the floor can only report fewer movements, so the rate of
§1 is then an **upper bound** for the check. That holds only within the
assumptions of 1.2: under a replay, the two corrections go in opposite
directions, and the number is neither bound. The exact rate with the tolerance,
`P(D < −max(tolerance, w · √2 · s / √K))`, depends on `σ`. It can be estimated
by putting `s` in place of `σ`. That is a plug-in estimate and not a bound. Whether to print it as well is decision 2.

**1.4 Where there is nothing to say, the reading says so.** No rate is stated,
and the sentence says which of these is why:
- the check declares no `floor_standard_errors`;
- the samples are binary, so the tolerance decides (ADR 0050, third item);
- fewer than two samples were judged;
- the samples are all equal.

These are the reasons `_floor` already gives for having no floor. The rate adds
none of its own.

### 2. The smallest drop the check reports

*Proposed.* Beside the rate, the comparison states the smallest drop of the
score that this check reports:

`smallest_reported_drop = max(tolerance, w · √2 · s / √K)`

with the floor term absent where §1.4 applies, so a check with no floor reads
its tolerance. It is a fact about the rule, read from the reference, and it is
exact: no distribution enters it.

It is **not** the smallest worsening the check *detects*. Under §1.2's
assumptions, a real worsening of about that size is reported only about half
the time. Saying how often a given worsening
is reported is power, which needs `σ` and a noncentral t (§7).

A drop that crosses the threshold is a flip, and a flip is reported whatever
its size. So where the reference's score is closer to its threshold than this
value, the sentence says that a smaller drop is reported too, because it flips.

### 3. What they do not say, written beside them

*Proposed.* Each of these goes in the same sentence or the one after it,
wherever the rate is printed. None goes in a footnote:

- **For one check, not for the run.** A run of N such checks raises more false
  alarms than any one of them.
- **The checks of a run are not independent.** They share cases, a judge and
  samples, so the rates do not multiply. §4 says what can be said about the run.
- **A flip is not covered.** Pass to fail is a regression whatever the samples
  did, and the rate counts none of them. For a case whose score sits near its
  threshold, flips can be the larger share of false alarms.
- **A floor from replayed samples is a lower bound on the true noise**
  (ADR 0050, the fifth item), so the stated rate is too low.
- **With no declared floor, nothing is stated**, and the sentence names the
  reason from §1.4 instead of falling silent.

### 4. The rate for the whole run, options without a choice

*Proposed for decision 4; none of these is chosen here.*

- **(a) A declared upper bound.** Let `p_i` be the stated rate of each check
  with a floor. The expected number of false *worse* among them is `Σ p_i`,
  by linearity of expectation, which holds without any independence. The
  probability of at least one is at most `min(1, Σ p_i)`, by a union bound,
  which also needs no independence. Both inherit §1.2's assumptions. Both
  leave out flips and the checks with no floor, and must say so.
  At 20 checks at K = 5 and w = 2 the bound already reads more than 1, which
  is what it should read: it is not a promise of anything.
- **(b) Nothing.** The run reports per check only, and says that a run-level
  rate is not stated.
- **(c) A measurement.** Run an unchanged system n times against one reference
  and count the runs with any regression. That is the false-alarm rate of the
  run, flips included, with a binomial interval on n. It is new work: a
  command or a recipe, a definition of *unchanged* that a person declares, and
  n live runs paid for. It is what P-1924's planted-fault plan needs on its
  clean side.

### 5. The t tail, in pure code

*Proposed.* `digline.core` imports only the standard library, which in
`core/compare.py` is `math` and `statistics`. P-1925 said `statistics` only;
the module imports `math` as well, and the proposal uses only `math`.
`statistics` has `NormalDist` and no t.

K−1 is always a positive integer, so the tail has a closed finite form
(Abramowitz and Stegun, 26.7.3 and 26.7.4). With `θ = atan(t / √ν)`:

- **ν odd:** `A = (2/π)(θ + sin θ · (cos θ + (2/3)cos³θ + … + ((2·4…(ν−3))/(1·3…(ν−2)))·cos^(ν−2)θ))`, and for ν = 1 the sum is empty.
- **ν even:** `A = sin θ · (1 + (1/2)cos²θ + … + ((1·3…(ν−3))/(2·4…(ν−2)))·cos^(ν−2)θ)`.

Then `P(T > t) = (1 − A) / 2`.

**Precision.**
- There is no iteration and no series to truncate. The error is floating-point
  rounding over at most ν/2 terms.
- `1 − A` loses relative precision deep in the tail. In absolute terms it stays
  near 1e-16, and the rate is printed to a few digits.

**How it is verified**, by a test the change brings:
- against tabulated one-sided critical values at 5% and 2.5% for ν = 1, 2, 3,
  4, 5, 9, 10 and 29. Tables round t to three decimals, so the tolerance is
  5e-4. A script written for this record measured a largest gap of 0.00004;
- against two exact values: at ν = 1, `P(T > 1) = 1/4`; and at ν = 2,
  `P(T > t) = (1 − t/√(t²+2))/2`;
- against ADR 0050's own figures, 0.0581 and 0.1151 at ν = 4;
- with a mutation control, a swapped parity branch, which must turn the table
  red.

### 6. The contract

*Proposed.*

**Keys,** added on a comparison's row and on `explain`'s check, beside
`noise_width`, `noise_sd` and `noise_judged`, which were added under
`OUTPUT_VERSION = 2` for ADR 0050:

| Key | Type | Value |
|---|---|---|
| `noise_false_worse` | number or `null` | the rate of §1; `null` where §1.4 applies |
| `noise_degrees_of_freedom` | integer or `null` | K−1, so a reader can recompute the rate |
| `smallest_reported_drop` | number or `null` | the value of §2 |
| `smallest_reported_drop_from` | `"tolerance"`, `"floor"` or `null` | which term won |
| `false_worse_reason` | string or `null` | which reason of §1.4 applies, in digline's own words |

**Versions.**
- **`OUTPUT_VERSION`:** stays 8. Each key gets its comment and its entry in
  `_ADDED`. This is the precedent of ADR 0011, where an added key is within the
  version's stated rule, and of every key since.
- **Run document:** nothing is written into it. The values are derived when a
  comparison is read, from what the reference already holds. So
  `SCHEMA_VERSION`, `config_hash` and every stored document are untouched, and
  a reference written before this reads the same way.

**The report, explain and `digline view`.** They print the sentence, in the
report's locale table in both languages. The wording proposed for English,
with the rate of §1's example and an illustrative floor and tolerance:

> If nothing changed, a run reports this check worse about 6 times in 100.
> That is for this check alone, not for the run, and assumes its samples vary
> the same way in the run as in this reference; a drop from pass to fail is
> reported whatever this says. The smallest drop it reports is 0.031 (its noise
> floor; its tolerance is 0.02).

*"About 6 times in 100"* instead of *"5.8%"* in prose, so that it is not read as
a measured property of this run. The figure to three digits goes in `--json`
and in the detail beside the floor's inputs.

Which function renders the comparison on the page `digline view` serves was not
traced for this record. What is proposed is that the page say what the report
says, through the same text key.

**Projection.** The values are numbers, which ADR 0034 §4 excludes from
classification, and the reason is digline's own vocabulary. They cross where
`noise_width` and `noise_sd` already cross, and nowhere wider.

**The README.** If a line the README quotes changes, the row in `RELEASING.md`'s
*Owed to the next version* is owed. Whether any does is measured when the code
is written.

### 7. Alternatives rejected

- **A normal reference.** ADR 0050's correction already rejected it: at K = 5 it
  understates the rate (one tail at 2 is 2.3% under a normal against 5.8%).
- **Power, or *the smallest worsening detected with probability p*.** This
  needs `σ` and a noncentral t. With `s` put in place of `σ` it becomes an
  estimate on top of an estimate at K = 5. Deferred: §2 says what can be read
  exactly, and says that it is not power.
- **A bootstrap of the reference's samples.** At K = 3 to 10 it reproduces the
  samples and not their distribution.
- **An exact test over the run with a declared error budget, abstaining below a
  minimum of evidence.** This is the approach of a neighbouring project: per
  case a sign of win or loss, an exact binomial sign test across cases, the
  error budget divided across the candidates compared, and a third exit, *not
  enough evidence*. Here is what it would cost digline, and why it is not
  proposed:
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

  If decision 4 chooses (c), the question of a budget over the run comes back
  on measured data. It is not ruled out for then.

## What this record does not claim

- That a check with a low stated rate is a good check. A check can be quiet and blind.
- That the rate holds for the reference actually promoted. It is an average over references (§1.2).
- Anything about checks with no floor, about binary checks, or about flips, beyond saying that nothing is stated.
- That the run-level figure of §4 (a), if chosen, is a rate. It is a bound, and is printed as one.

## Test plan, if accepted

- The tail of §5 against the tables, the exact values, ADR 0050's two figures, and its mutation control.
- Per reason of §1.4, a comparison whose key is `null` and whose sentence names the reason. Plus one control per reason: change it, and the key is no longer `null`.
- `smallest_reported_drop` equal to the tolerance where the tolerance is wider, and to the floor where it is narrower, and the flip clause where the threshold is nearer.
- The sentence in both locales, and the keys in `_ADDED`.
