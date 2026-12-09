# ADR 0075 — The distance between two outputs, without a judge: measured, and deferred

- Status: accepted 2026-12-09, by Alessandro Prandini, **as a deferral**:
  nothing is built, and the record exists so that whoever picks the question
  up starts from the measurement rather than from the beginning. The two
  conditions that reopen it are under *Decision*. What would be built then is
  written here as the specification, and is not decided until it is reopened
- Shipped: unreleased
- Date: 2026-12-09
- Opens: **nothing.** No code, no `SCHEMA_VERSION`, no `OUTPUT_VERSION`, no
  name in `digline.core`
- Amends: nothing. [ADR 0006](0006-repeated-samples-and-the-noise-floor.md)
  stays the measurement of noise, as amended by
  [ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md)
- Assumes: [ADR 0015](0015-the-recorded-output-and-the-declared-re-judge.md)
  §5 (promotion strips the recorded outputs, so a baseline holds none);
  [ADR 0008](0008-the-two-run-report.md) §1 (a verdict exists only against an
  approved reference)
- Touches, in `CLAUDE.md`'s *fixed* section: nothing. Decision 3 is not
  reached, because what is specified below is never an assertion. Decision 9
  would hold if it were built: the distance and its parts are numbers, and its
  explanation quotes no text
- Owed: the three lines on digline.dev that every new record needs

## Context

Today digline says an output got worse only through a check: a comparison
with an expected value, or a judge. Nothing says **how far two outputs are
from each other**. What exists measures either equality or the distance
between scores:

| where | what it measures |
|---|---|
| `Levenshtein` and `levenshtein_distance` in `digline.core.assertions` | an output against the case's `expected`, by character edit distance. It needs an `expected` and does not compare two outputs |
| `Faithfulness` | an output against its context, by a judge |
| `diff()` and `compare()` | the scores of checks across two runs. Neither reads an output |
| `digline record compare` | answers by the digest of their text: equal or not |
| `digline record import` | the shape of an output (its kind; for an episode its actors and last finish), and equality of answers |
| `digline suggest` | the longest run of tools common to every recording: a regularity, not a distance |

Three uses were proposed for a distance between two outputs, pure,
deterministic, with no model and no network, in [0, 1]:

1. **A noise floor without a judge.** The distance between the samples of one
   case gives the band inside which a new output is "the same thing".
2. **Moved without getting worse.** In a comparison, a case whose checks are
   all green but whose output is far from the reference is named, not judged.
3. **Which cases to look at first.** In `suggest` and `import`, the cases whose
   recordings vary most come first.

Every figure below was read without a call to a model, from four sources:

- **support-agent**: the example's committed `recording.json`, replayed by its
  own suite with recording of responses on. Claude Haiku 4.5, four cases,
  three samples each, every check green. Its emails are free text and its steps
  are a trajectory of tool calls.
- **The judge's replies** in the same recording: eleven requests each repeated
  (three or six times), thirty-six replies, each a JSON object with a `score`
  and a free-text `reason`.
- **prompt-first**: two runs of the example's suite under one configuration
  digest, made on 2026-09-22 in a local checkout and **not committed**, so a
  reader cannot reread them. One is the scripted model (two samples a case),
  the other Claude Haiku 4.5 live (five cases, two samples each).
- **langgraph**: three runs of the example's scripted model, as a control.
  Each candidate must read 0 between a case and itself.

The figures come from a script that is not committed.

## Options

Seven distances, each 0 for identical inputs and in [0, 1]. The costs are
the time per pair measured on the support-agent emails (about 360 characters)
and on the trajectories dumped as JSON (about 1 000 characters), in pure
Python.

| candidate | cost per pair | sees | does not see | text / JSON / steps |
|---|---|---|---|---|
| **character edit distance**, over the longer length | O(n·m): 7.7 ms on an email, 71 ms on a trajectory dump | order, typos, small edits | synonyms, reordered sentences | text; JSON only as text, so whitespace and key order count; steps only as a dump |
| **Jaccard on word sets** | O(n): 14 µs | shared vocabulary | order and negation: *not* weighs as any word | text; JSON and steps as a dump, where the keys inflate the overlap |
| **Jaccard on word 3-grams** | O(n): 21 µs | shared phrases | synonyms. It saturates near 1 on free text: the median between samples of one case was 0.77 to 0.93 | as above |
| **length ratio plus shared sentences**, half each | O(n): 16 µs | identical sentences, length | anything inside a sentence | text only. No use on JSON |
| **structural JSON**: leaves flattened by path, distance = 1 − (the leaves' similarities, summed) / \|union of paths\|, shape = Jaccard of the paths | O(leaves): 3 µs, more with long string leaves | shape and values apart, numbers by proportion | the text inside a leaf, which falls back to edit distance | JSON only; *not applicable* where either side does not parse |
| **trajectory sequence**: edit distance over the steps' `actor:tool` | O(k²), k the number of steps | which tools, in which order | arguments, results | steps only |
| **trajectory structure**: structural JSON over the steps with their arguments | as structural JSON | tools and arguments | the text the model wrote | steps only |

## What was measured

### Use 1 — a band from a case's own samples

*Within* is every pair of samples of one case, and *between* every pair of
outputs of two different cases. For a band to mean "the same thing", the
smallest distance between cases must exceed the largest within one. The
*gap* is the first minus the second, and it has to be positive.

| data | candidate | within: median / max | between: min / median | gap |
|---|---|---|---|---|
| support-agent emails | character edit | 0.379 / 0.539 | 0.526 / 0.634 | −0.012 |
| | word Jaccard | 0.441 / 0.537 | 0.622 / 0.766 | **+0.085** |
| | 3-gram Jaccard | 0.767 / 0.878 | 0.872 / 0.963 | −0.006 |
| | length + sentences | 0.445 / 0.542 | 0.397 / 0.535 | −0.145 |
| prompt-first, live | character edit | 0.571 / 0.686 | 0.525 / 0.707 | −0.162 |
| | word Jaccard | 0.621 / 0.661 | 0.625 / 0.758 | −0.036 |
| | 3-gram Jaccard | 0.928 / 0.966 | 0.871 / 0.969 | −0.094 |
| | length + sentences | 0.520 / 0.610 | 0.505 / 0.571 | −0.104 |
| support-agent steps | trajectory sequence | 0.000 / 0.000 | 0.000 / 0.250 | 0.000 |
| | trajectory structure | 0.022 / 0.036 | 0.049 / 0.496 | **+0.013** |
| judge replies | structural JSON | 0.198 / 0.395 | 0.037 / 0.292 | −0.358 |
| prompt-first, scripted, and langgraph (controls) | every text candidate | 0 / 0 | above 0 | — |

**On free text from a live model, a case's own samples are as far apart as
two different cases are.** One candidate on one set has a positive gap: word
Jaccard on the emails, by 0.085. The same candidate on prompt-first has a
negative gap. The tool sequence never moved between samples of one case, but
two different cases share one, so it separates nothing. The trajectory
structure separates by 0.013, and part of that comes from the order number,
which the arguments carry and which differs by case. The judge's replies
vary within a request through their free-text `reason`. Their distance
between requests is small for a legitimate reason: different emails received
the same judgement.

### Use 2 — naming a case that moved

**There is no instance in this repository of a case whose checks all passed
and whose output moved away from the reference.** Two things were measured
instead.

**False alarms**, by leaving one out on the support-agent emails, all green:
each sample in turn is the new output and the other two are the reference. A
false alarm names as moved a sample of the system that produced the
reference.

| candidate | false alarms, per-case band (the two reference samples) | false alarms, suite band (the largest within-case distance of the other cases) |
|---|---|---|
| character edit, word Jaccard, 3-gram Jaccard, length + sentences | 4 of 12 | 0 of 12 |

**A true positive, and only of the other kind**: prompt-first live against
the scripted run, with the same configuration digest. Every candidate puts
every live sample beyond the live samples' own band, in all five cases (for
character edit, from 0.71 to 0.77 against bands from 0.46 to 0.69). But in
that run every check fails in every case: it is *moved and worse*, not *moved
without getting worse*. It shows the distance reacts when the output moves,
and nothing more.

### Use 3 — which cases vary most

The mean distance between a case's samples, ranked:

- **support-agent emails:** the four text candidates agree on which case
  varies most and which least. The two in between swap places.
- **prompt-first live:** three of the four agree on the first and the last
  case, and the fourth (length + sentences) ranks the first fourth.
- **Steps:** the sequence reads 0 for every case and orders nothing. The
  structure spreads them between 0.014 and 0.029.

With two or three samples a case, an ordering holds at its ends only.

## Decision

**Deferred. Nothing is built.**

On free text, a distance without a judge does not tell the same case resampled
from another case (*Use 1*). So it is **not a noise floor and does not replace
one**: [ADR 0006](0006-repeated-samples-and-the-noise-floor.md), as amended by
[ADR 0050](0050-the-noise-floor-compares-a-range-with-means.md), stays the
measurement of noise. Use 2 has no instance to be measured on, and use 3
holds only at its ends.

**It is reopened under either of two conditions, and not otherwise:**

1. **A pilot with structured outputs**, JSON or trajectories, which is where
   the measurement separated, and which asks "how far did it move?".
2. **Data for use 2**: a run whose checks all pass on a case whose output is
   far from the reference.

## What would be built if it were reopened

This is the specification, so that reopening starts from it. It is not
decided until it is reopened, and the measurement is taken again on that
data first.

- **One pure function in `digline.core`**: `distance(a, b) -> Distance`, with
  `value: float`, `parts: Mapping[str, float]` and `why: str`. No dependency,
  not even `jsonschema`.
- **The value is the largest of the components the output's kind admits**:
  word-set Jaccard for text; shape and leaves, apart, for JSON; sequence and
  structure for steps. A component that does not apply is absent, never 0.
- **`why` names components and numbers, and quotes no text** (decision 9), as
  in `steps 0.00 · shape 0.00 · text 0.44 (word overlap)`.
- **Never an assertion.** It has no threshold, decides no verdict, gates
  nothing and moves no exit code. Its name is *distance*, never *similarity*,
  never *drift*.
- **The band is the suite's, never a case's**: the largest within-case
  distance pooled over the suite's samples. A per-case band from two samples
  gave 4 false alarms in 12, and the pooled band gave 0. The line in a report
  says what it was read from, as in `moved: <case> · distance 0.62 · band
  0.54 from 18 pairs · every check green · named, not judged`.
- **The reference's outputs are read from the promoted run, and that run is
  named.** A baseline holds no output (ADR 0015 §5) and must not. Where the
  promoted run is no longer in `runs/`, use 2 says it cannot be read. A band
  carried with the reference would be a key in the stored document, and that
  key rides a schema train when this is reopened, not before.

## Test plan, at reopening

- Each component reads 0 on identical inputs, is symmetric under a swap, and
  lies in [0, 1].
- The JSON shape and the JSON leaves are tested apart: a renamed key moves the
  shape, a changed value moves only the leaves.
- A component that does not apply, such as JSON on text that does not parse,
  is absent from `parts` and is not read as 0. A pair of empty outputs reads 0.
- `why` contains no substring of either input of three characters or more
  that is not digline's own word, held as a property test.
- A mutation that takes the mean of the parts instead of the largest must turn
  red the test where only the steps moved.
- `tests/test_layering.py` holds: the module imports nothing outside
  `digline.core`.
- At least one failing case per component, as every check has, though this is
  not a check: two outputs that differ must not read 0.
