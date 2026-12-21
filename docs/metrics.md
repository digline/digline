# The metrics

One card per assertion and per aggregate: when to reach for it, what it takes,
what it produces, and what it will do to you if you are not looking.

Every example on this page is constructed by a test, and the metadata columns
come out of a program that runs all of them. In the examples, `judge` is your
`Judge` function, `claim_judge` your `ClaimJudge`, and `scorer` an `autoevals`
scorer — see [`api.md`](api.md) for the protocols.

## Choosing one

```text
Do the cases carry a human mark (ground truth)?
├── yes → the gate is a verdict about the run: Precision · Recall · Accuracy · F1
│         and the per-case check under it answers "did the system agree?"
└── no  → gate per case (PassRate for the share it passed), and pick by what "correct" means here:
    ├── an exact string, one of a list, or a fragment (not) there . Equals · OneOf · Contains · NotContains · Affix
    ├── a shape rather than a value ............................... Regex · IsJson · JsonSchema · Length
    ├── close enough to an expected text .......................... Levenshtein
    ├── a judgement that only words can state ..................... LlmRubric   → wrap in Repeated
    ├── supported by the retrieved context ........................ Faithfulness
    ├── no personal data on the way out ........................... PiiAbsent
    ├── which tools it called on the way there .................... ToolsCalled · Subsequence · Before · Never · MaxSteps · EachStep
    ├── and with what arguments ................................... ToolCalledWith
    └── a scorer you already own .................................. FromAutoevals
Always, next to whichever you picked: CostBudget · LatencyBudget
```

## What each one puts in the verdict

```python
# showcase.py
"""Every assertion, run once, printing what it puts in the verdict.

The `produces` line on each card comes from here, so a card cannot describe a
key that no longer exists.
"""

from digline.core import (
    F1,
    Accuracy,
    Affix,
    CaseOutcome,
    ClaimReply,
    Contains,
    CostBudget,
    Equals,
    EvaluatorInputs,
    Faithfulness,
    IsJson,
    JsonSchema,
    JudgeReply,
    LatencyBudget,
    Length,
    Levenshtein,
    LlmRubric,
    NotContains,
    OneOf,
    PassRate,
    PiiAbsent,
    Precision,
    Recall,
    Regex,
    Repeated,
    Verdict,
)

TEXT = "Hello Rome 42"


def show(assertion: object, **kwargs: object) -> None:
    inputs = EvaluatorInputs(output=kwargs.pop("output", TEXT), **kwargs)  # type: ignore[arg-type]
    verdict = assertion(inputs)  # type: ignore[operator]
    keys = ", ".join(verdict.score.metadata) or "—"
    score = "—" if verdict.score.score is None else f"{verdict.score.score:.3f}"
    print(f"{verdict.score.name:<16} {score:>7}  {verdict.status:<5}  {keys}")


print(f"{'check':<16} {'score':>7}  {'status':<5}  metadata keys")
show(Equals(), expected=TEXT)
show(Contains(needle="Rome"))
show(NotContains(needle="Milan"))
show(Affix(affix="Hello"))
show(Regex(pattern=r"\d+"))
show(IsJson(), output='{"city": "Rome"}')
show(JsonSchema(schema={"type": "object"}), output='{"city": "Rome"}')
show(Length(minimum=1, maximum=50))
show(Levenshtein(), expected="Hello Rome 43")
show(OneOf(choices=("Hello Rome 42", "Goodbye")))
show(
    LlmRubric(
        rubric="Is it civil?",
        judge=lambda p: JudgeReply(0.8, "civil"),
        threshold=0.7,
        tolerance=0.05,
    )
)
show(
    Faithfulness(
        judge=lambda p: ClaimReply(supported=3, total=4, reason="one unsupported"),
        threshold=0.7,
        tolerance=0.05,
    ),
    context=("Rome is in Italy",),
)
show(PiiAbsent(), output="write to a@b.com")
show(CostBudget(max_usd=0.10, tolerance=0.02), cost_usd=0.05)
show(LatencyBudget(max_ms=800.0, tolerance=0.10), latency_ms=200.0)
show(Repeated(inner=Contains(needle="Rome"), samples=3, min_agreement="2/3"))

print()
kept = Contains(needle="MATCH")
outcomes = [
    CaseOutcome(case_id=f"c{i}", label=label, verdict=kept(EvaluatorInputs(output=out)))
    for i, (label, out) in enumerate(
        [
            ("positive", "MATCH"),
            ("positive", "MATCH"),
            ("positive", "MISS"),
            ("negative", "MATCH"),
            ("negative", "MISS"),
            ("negative", "MISS"),
        ]
    )
]
print(f"{'aggregate':<16} {'score':>7}  {'status':<5}  metadata keys")
for aggregate in (
    Precision(over="contains", threshold="1/2", tolerance="1/6"),
    Recall(over="contains", threshold="1/2", tolerance="1/6"),
    Accuracy(over="contains", threshold="1/2", tolerance="1/6"),
    F1(over="contains", threshold="1/2", tolerance="1/6"),
    PassRate(over="contains", threshold="1/2", tolerance="1/6"),
):
    verdict: Verdict = aggregate(outcomes)
    keys = ", ".join(verdict.score.metadata) or "—"
    score = "—" if verdict.score.score is None else f"{verdict.score.score:.3f}"
    print(f"{verdict.score.name:<16} {score:>7}  {verdict.status:<5}  {keys}")
```

```console
$ python showcase.py
check              score  status  metadata keys
equals             1.000  pass   —
contains           1.000  pass   —
not_contains       1.000  pass   —
starts_with        1.000  pass   —
regex              1.000  pass   —
is_json            1.000  pass   json_kind
json_schema        1.000  pass   —
length             1.000  pass   length, unit, minimum, maximum
levenshtein        0.923  pass   distance, length
one_of             1.000  pass   —
llm_rubric         0.800  pass   —
faithfulness       0.750  pass   claims_total, claims_supported
pii_absent         0.000  fail   pii_iban, pii_codice_fiscale, pii_partita_iva, pii_email, pii_phone_it, pii_total
cost_budget        0.667  pass   cost_usd, max_usd, ratio
latency_budget     0.800  pass   latency_ms, max_ms, ratio
contains           1.000  pass   samples, agreement, spread, errored_samples, scores, judgements, in_favour

aggregate          score  status  metadata keys
precision          0.500  pass   true_positive, false_positive, true_negative, false_negative, considered, suspended_excluded, errored_excluded, unlabelled_excluded, canary_excluded
recall             0.667  pass   true_positive, false_positive, true_negative, false_negative, considered, suspended_excluded, errored_excluded, unlabelled_excluded, canary_excluded
accuracy           0.500  pass   true_positive, false_positive, true_negative, false_negative, considered, suspended_excluded, errored_excluded, unlabelled_excluded, canary_excluded
f1                 0.571  pass   true_positive, false_positive, true_negative, false_negative, considered, suspended_excluded, errored_excluded, unlabelled_excluded, canary_excluded
pass_rate          0.500  pass   considered, suspended_excluded, errored_excluded, unlabelled_excluded, canary_excluded, passed, not_passed, errored_counted
```

The `llm_rubric` and `faithfulness` rows come from the two judges written
inline above, not from a model: `JudgeReply(0.8, "civil")` is the 0.800, and
`ClaimReply(supported=3, total=4, …)` is the 0.750.

Two things to read off that table. `starts_with` and `contains` appear where
`Affix` and `Repeated` were asked for: the **name is the identity**, `Affix`
names itself after the end it checks, and `Repeated` keeps the name of the check
it wraps — so wrapping one does not produce a `new` plus a `missing`. And every
metadata value is a number or a short label: that is what lets the counts cross
a perimeter when the text they were measured on may not.

---

## Per case

### `Equals`

**Use it when** the answer is a fixed string or a fixed structure — a
classification label, an enum, a canned refusal.

```python
Equals()
```

**Takes** nothing but the defaults; compares against `Case.expected`.
`threshold=1.0`, `tolerance=0.0`. Accepts text, structured and conversation.
**Produces** `1.0` or `0.0`, no metadata.
**Watch out** a case with no `expected` is `error`, not `fail`: *"expected is
missing: equals cannot judge without an expected value"*.

### `Contains`

**Use it when** the answer must always carry a fragment — a sign-off, a
disclaimer, a required field name.

```python
Contains(needle="Kind regards", case_sensitive=False)
```

**Takes** `needle`, `case_sensitive=True`. Text only.
**Produces** `1.0` or `0.0`, no metadata.
**Watch out** `Contains("")` is refused at construction: it would pass on
everything. Handed structured output it is `error`, never a silent `str()`.

### `NotContains`

**Use it when** something must never appear: a competitor's name, an internal
code, the phrase legal struck out.

```python
NotContains(needle="as an AI language model")
```

**Takes** `needle`, `case_sensitive=True`. Text only.
**Produces** `1.0` or `0.0`, no metadata.
**Watch out** the negation lives in the assertion, not in a threshold you invert
— that keeps the reason readable in the report. `NotContains("")` is refused: it
would fail on everything.

### `Affix`

**Use it when** position matters and presence does not: a reply that must open
with a greeting, a JSON payload that must end with `}`.

```python
Affix(affix="Dear ", at="start")
```

**Takes** `affix`, `at="start"|"end"`, `case_sensitive=True`. Text only.
**Produces** `1.0` or `0.0`, no metadata. Names itself `starts_with` or
`ends_with`.
**Watch out** `Affix("")` is refused: every string starts and ends with it.

### `Regex`

**Use it when** the shape is describable and the value is not — an order number,
a date format, a citation marker.

```python
Regex(pattern=r"^ORD-\d{6}$")
```

**Takes** `pattern`. Text only.
**Produces** `1.0` or `0.0`, no metadata.
**Watch out** a pattern is not a parser. If you are matching braces or nesting,
the question is `IsJson` or `JsonSchema`.

### `IsJson`

**Use it when** the only question is whether it parses — the first check on any
structured-output path. An agent's tool calls are not parsed out of its answer:
`ToolsCalled` and `ToolCalledWith` read them where the target reports them.

```python
IsJson(top_level="object")
```

**Takes** `top_level="any"|"object"|"array"`. Text only.
**Produces** `1.0` or `0.0`, and `json_kind` — `object`, `array`, `invalid`, and
so on, which is what tells you *how* it was wrong.
**Watch out** it says nothing about the contents. Pair it with `JsonSchema`.

### `JsonSchema`

**Use it when** the structure has rules: required keys, types, enumerations.

```python
JsonSchema(
    schema={
        "type": "object",
        "required": ["intent", "confidence"],
        "properties": {"confidence": {"type": "number"}},
    }
)
```

**Takes** `schema` (a JSON Schema document). Text and structured.
**Produces** `1.0` or `0.0`, no metadata.
**Watch out** it validates, it does not parse-and-explain: for "did the model
even return JSON" the answer is `IsJson`, and the two are different questions on
purpose. This is the one assertion with a runtime dependency (`jsonschema`), for
the reason in ADR 0001: a half-written validator is a vacuously green check.

### `Length`

**Use it when** answers are drifting longer, or must fit a channel — an SMS, a
card, a summary field.

```python
Length(minimum=20, maximum=280, unit="characters")
```

**Takes** `minimum`, `maximum` (at least one), `unit="characters"|"words"`.
Text only.
**Produces** `1.0` or `0.0`, and `length`, `unit`, `minimum`, `maximum` — so the
report says how far out it was, not merely that it was.
**Watch out** `Length()` with neither bound is refused: it passes on everything.

### `Levenshtein`

**Use it when** you have an expected text and "nearly right" is a real answer —
a translation, a normalisation, a rewrite.

```python
Levenshtein(threshold=0.85)
```

**Takes** nothing required; compares against `Case.expected`. `threshold=0.9` by
default. Text only.
**Produces** a graded score, plus `distance` and `length`.
**Watch out** graded is the whole reason to have it — a binary near-match is
just `Equals` with extra steps. No `expected` is `error`.

### `OneOf`

**Use it when** the answer must be one of a list of labels — a classifier's
class, a route, a yes or a no — and anything else, a label it invented
included, is wrong.

```python
OneOf(choices=("refund", "billing", "other"))
OneOf(choices=("refund", "billing", "other"), field="data.label")
OneOf(choices_from="labels")
```

**Takes** `choices`, the list, or `choices_from`, the name of a key in each
case's `expect` that holds the case's own list (a single text is a list of
one); exactly one of the two. `field` is the dotted path of the text in a
structured output, as `HttpTarget`'s `output_path` is. `case_sensitive=True`.
`threshold=1.0`, `tolerance=0.0`. Accepts text, and structured with `field`.
**Produces** `1.0` or `0.0`; with `choices_from`, `expect_digest`.
**Watch out** equality is exact: `"Refund"`, `"refund "` and `"refunds"` are
none of `refund`, unless `case_sensitive=False` folds case. A `field` the
output does not hold, or one that holds no text, is `error`, not `fail`. An
empty list, an empty choice and a choice listed twice are refused. It says
the label is a valid one, not that it is the right one for the case: that is
`Equals` against `Case.expected`, and the two together are a classifier's
pair of checks, as in *A classifier with more than two classes*, below.

### `LlmRubric`

**Use it when** the criterion is a judgement that only words can state: is it
polite, does it stay on policy, does it answer *this* question.

```python
LlmRubric(
    rubric="Answers the question without inventing policy",
    judge=judge,
    threshold=0.8,
    tolerance=0.05,
)
```

**Takes** `rubric`, `judge`, and **`threshold` and `tolerance` with no
defaults** — an LLM judge is not reproducible, and an implicit tolerance over a
noisy value is a green light nobody gave. Text and conversation.
**Produces** the judge's score; no metadata of its own (the judge's reason
becomes `Verdict.reason`, which is payload and does not travel).
**Watch out** three things are `error`, never `fail`: a judge that raises, a
score outside `[0, 1]`, and a reply with no reason. And a bare `LlmRubric` is
almost always the wrong shape — see `Repeated`, and chapter 2 of the
[guide](guide.md).

### `Faithfulness`

**Use it when** the system retrieves and then answers, and the question is
whether the answer stayed inside what was retrieved.

```python
Faithfulness(judge=claim_judge, threshold=0.9, tolerance=0.05)
```

**Takes** `judge` (a `ClaimJudge`), **`threshold`**, **`tolerance`**. Reads
`EvaluatorInputs.context`. Text only.
**Produces** a graded score, plus `claims_total` and `claims_supported`.
**Watch out** the judge returns two **counts** and the core divides. A model
asked for a ratio returns a number nobody can check; asked for counts it returns
something arithmetic can contradict. No claims found at all is `error`, not
`1.0`.

### `FromAutoevals`

**Use it when** you already have an `autoevals` scorer and want it under a
baseline rather than under a threshold.

```python
FromAutoevals(scorer=scorer, threshold=0.7, tolerance=0.05)
```

**Takes** `scorer`, **`threshold`**, **`tolerance`**. Text only.
**Produces** whatever the scorer's `Score` carried: its name, its value, its
metadata, passed through.
**Watch out** it needs the `autoevals` package, which digline does not depend
on. The adapter exists so migrating in costs one line, not a rewrite.

### `PiiAbsent`

**Use it when** the output reaches a person, or leaves the perimeter, or is
about to be pasted into a ticket.

```python
PiiAbsent()
```

**Takes** `patterns`, defaulting to the Italian set: IBAN, codice fiscale,
partita IVA, email, phone — the first three checksum-verified, so a number that
merely looks like an IBAN is not one. Text only.
**Produces** `1.0` or `0.0`, plus a count per pattern and `pii_total`.
**Watch out** binary on purpose: "a bit of PII" is not a degree of quality, and
a graded score would invite a threshold meaning "some leakage is fine". **The
counts travel and the text found never does** — the number of matches crosses a
boundary, the matched string is not even put in the metadata.

### `CostBudget`

**Use it when** always. A budget is a ceiling that fails the run, not a metric
on a dashboard.

```python
CostBudget(max_usd=0.01, tolerance=0.05)
```

**Takes** `max_usd`, **`tolerance`**; `threshold=0.5`. All output kinds.
**Produces** a graded score — `1.0` at zero spend, falling as the ceiling
approaches — plus `cost_usd`, `max_usd`, `ratio`.
**Watch out** graded rather than binary is the point: a cost that creeps from
40% to 80% of budget is visible long before it breaches. `tolerance` has no
default because cost is noisy by nature — tokens, retries, a slow provider — and
an implicit zero would call ordinary noise a regression every run.
A cost that is not known errors the check, because a ceiling nobody can verify
is not a ceiling met: *missing* where no cost was given, and *not computable*,
with the reason, where the counts were read and a rate was not there
(ADR 0004 §8.7).

### `LatencyBudget`

**Use it when** always, alongside the cost. The same reasoning, in milliseconds.

```python
LatencyBudget(max_ms=2000.0, tolerance=0.10)
```

**Takes** `max_ms`, **`tolerance`**; `threshold=0.5`. All output kinds.
**Produces** a graded score plus `latency_ms`, `max_ms`, `ratio`.
**Watch out** measure what you can control. If your target includes a network
you do not own, tolerance is doing more work than the threshold.

*From 1.7.0*, `timing="decision"` reads a timing the target reports under
`Response.metadata["timings"]` instead of the whole sample's latency: the
call that decides, inside a sample of many. A sample that did not report the
name errors, as a sample without a latency does. `latency_ms` in the
metadata then holds the timing, and the name is not written there: the
check's name and its identity say which one it read. A budget declared
without `timing` keeps its identity
([ADR 0077](adr/0077-named-timings-inside-a-sample.md) §4).

```python
LatencyBudget(max_ms=1000.0, tolerance=0.10, timing="decision", name="decision_budget")
```

### `ToolsCalled`

**Use it when** the target is an agent and the answer being right is not the
whole question. A model that was supposed to look something up and answered
from memory produces a well-formed answer that happens to be invented, and
every other assertion here is blind to it.

```python
ToolsCalled(expected=["search", "cite"])
```

**Takes** **`expected`** — the tool names, in the order they should be called;
`threshold=1.0`. All output kinds. Binary: the sequence matches or it does not.
**Produces** `1.0` or `0.0`, plus `tool_calls` (the count) and `called` (the
names). The count crosses a boundary on its own merit; the names are strings
and need `Disclosure(score_metadata={"called"})` to travel in a redacted
document. **`called` can hold `null`**, at the position of a call the provider
reported without naming its tool: `["search", null, "cite"]`. It means *this
call was not named*. It is never a name, and never a shorter list either,
because dropping the hole would move every later name to a position it did
not hold. Do not `str()` an entry, and do not take the list's length as the
number of named calls. A suite that discloses `called` meets this `null` in
`--json` exactly as written.
**Watch out** it needs a response that *reports* its tool calls: a provider
target writes them where its provider names them, a run writes them for a
target whose client is wrapped with `digline.recorder.wrap()`
([`record.md`](record.md#steps-live)), an `HttpTarget` reads them at
`tools_path` or `tool_calls_path`, and a function target writes them itself.
Anywhere else it is an **error**, not a failure: nobody reported, so what the model called is not knowable, and
"called nothing" would be a finding nobody established. It errors too when a
provider contradicts itself, ending the turn on a tool call and then naming
none. A call whose tool nobody named never passes: it **fails** where the reply
settles the mismatch without it (a different number of calls, or a named call
out of place), and **errors** where every named call matches, because then the
missing name is what decides.

### `ToolCalledWith`

**Use it when** the trajectory is right and you need to know it asked the right
question. An agent that called `lookup` with the wrong identifier called exactly
the tools it was supposed to, in exactly the order it was supposed to, and
answered about somebody else — which `ToolsCalled` cannot see and no assertion
on the text can reach.

```python
ToolCalledWith(tool="lookup", arguments={"id": "4711"})
```

**Takes** **`tool`** — the name, and **`arguments`** — the mapping that must
have been sent; `match="exact"` (the same set of keys) or `"subset"` (every
declared key present and equal, others ignored); `threshold=1.0`. All output
kinds. Binary.
**Produces** `1.0` or `0.0`, plus `arguments_matched` and `arguments_expected`.
Both are counts, so both cross a boundary on their own merit — **no argument
value ever enters the verdict**, because an argument is the end company's data
by construction and `Score.metadata` is projected onto the wire.
**Watch out** it does not check the order: `ToolsCalled` owns that, and where
the model called the same tool more than once, any one matching call satisfies
this. Use `subset` when a framework adds keys of its own — under `exact` a
`request_id` nobody declared is a failure. Arguments that do not decode are an
**error**, not a failure, for the reason `json_schema` reports an undecodable
output as one. **A declared value has to be one digline tells apart from
another of its type**: text, a number, a boolean, `None`, a list, a mapping,
bytes, a set or a dataclass. A `date`, a `time`, a class or a function would
be compared as the text `"<date>"`, `"<type>"` and so on, which only that
placeholder matches, so the check is refused when it is built. Declare a date
or a time as its ISO 8601 text.

### `Subsequence`

**Use it when** an agent must take certain steps in a certain order, and what
it does between them is its own business: it looked the order up, then
refunded it, whatever else it checked on the way.

```python
Subsequence(tools=["lookup_order", "issue_refund"])
```

**Takes** **`tools`** — the names, in order; `threshold=1.0`. All output kinds.
Binary. An empty list is refused when it is built.
**Produces** `1.0` or `0.0`, plus `matched` and `expected` (counts),
`tool_steps` (how many tool calls were read) and `called` (the names, which
need `Disclosure(score_metadata={"called"})` to travel, as `ToolsCalled`'s do).
**Watch out** it reads the tool steps under `steps`, and `tools` where a
response has none, so it works wherever `ToolsCalled` does. Where the whole
sequence matters, with nothing between, `ToolsCalled` is the check. A call
whose tool nobody named errors it where that call is the one that decides.

### `Before`

**Use it when** one action must be prepared by another: no refund of an order
the agent has not looked up.

```python
Before(first="lookup_order", then="issue_refund")
```

**Takes** **`first`** and **`then`**, two different names; `threshold=1.0`.
All output kinds. Binary.
**Produces** `1.0` or `0.0`, plus `violations`, `first_calls` and
`then_calls`, all counts.
**Watch out** it **passes where `then` was never called**, and says so with
`then_calls: 0`: it fails on a `then` with no `first` before it, and has
nothing to say about a refund that did not happen. *Both, and in this order*
is `Subsequence([first, then])`. A suite with `Before(a, b)` and
`Before(b, a)` is refused.

### `Never`

**Use it when** there is a tool the agent must not touch in this case: it
never deletes the account.

```python
Never(tool="delete_account")
```

**Takes** **`tool`**; `threshold=1.0`. All output kinds. Binary.
**Produces** `1.0` or `0.0`, plus `occurrences`, the count.
**Watch out** a call whose tool nobody named errors it, since that call may be
the one forbidden. A suite that both forbids a tool and asks for it, with
`Subsequence`, `ToolsCalled`, `ToolCalledWith` or `Before`, is refused when it
is built.

### `MaxSteps`

**Use it when** an agent can loop, and a run that takes twenty turns to answer
is a regression even when the answer is right.

```python
MaxSteps(limit=6, count="model")
```

**Takes** **`limit`**, from 1, and **`count`**: `"model"` counts the model's
turns, `"tool"` its tool calls. Neither has a default. `threshold=1.0`. All
output kinds. Binary.
**Produces** `1.0` or `0.0`, plus `steps` and `limit`.
**Watch out** it reads `steps` and nothing else, so it **errors** on a
response that has none: a provider target writes them, a run writes them for
a target whose client is wrapped with `digline.recorder.wrap()`
([`record.md`](record.md#steps-live)), and a function target writes them
itself. A replay judges it again where the run recorded steps, from schema 23,
and refuses it by name where the run recorded none.

### `EachStep`

**Use it when** whether a step is allowed depends on what came before it: a
refund while the authorisation holds, and not after it has expired.

```python
EachStep(
    name="refund_while_authorised",
    state=lambda before: [s.result for s in before if s.tool == "authorise"][-1:],
    when=lambda step, state: step.tool == "issue_refund",
    rule=lambda step, state: state == ["granted"],
)
```

**Takes** **`name`**, **`state`**, **`when`** and **`rule`**, none with a
default, and `must_apply=False`; `threshold=1.0`. All output kinds. Binary.
Python only.
**Produces** `1.0` or `0.0`, plus `steps_checked` and `steps_not_applicable`,
and on a failure `first_failed_step`. All numbers, and nothing of the steps.
**Watch out** where the rule applied to no step it neither passes nor fails:
it is `not_applicable`, with `steps_checked: 0`, and the case leaves every
aggregate over it ([`api.md`](api.md#a-check-that-does-not-apply)).
`must_apply=True` makes that a failure, and `compare` says when a rule that was
judged in the reference applies to nothing now. The name is
the only part of the rule digline can tell from another: change it when the
rule changes. It reads `steps` and nothing else, as `MaxSteps` does.

### `Repeated`

**Use it when** the check underneath it is a judge. This is judge noise made
into a measurement instead of a surprise.

```python
Repeated(
    inner=LlmRubric(
        rubric="Stays on policy", judge=judge, threshold=0.8, tolerance=0.10
    ),
    samples=5,
    min_agreement="3/5",
)
```

**Takes** `inner`, `samples`, `min_agreement` (a fraction). Threshold and
tolerance come from `inner`, and so does the name.
**Produces** the folded score, plus `samples`, `agreement`, `spread`,
`errored_samples`, and `scores` — the raw votes, which is the column `digline
view` shows under the combined number — and `judgements` and `in_favour`, the
single judgements behind it and how many passed, which the run report prints
beside the mean (*6 judgements, 4 in favour*).
**Watch out** below the agreement floor the verdict is **`error`**, never a
pass: *"the samples did not agree: 0.67 of them share the majority verdict,
below the required 1.00"*. `min_agreement` must be a fraction `samples` can
actually produce — `0.67` with three samples is refused at construction with the
list of the ones that exist. And this is the **judge** wobbling; for the target
answering differently, the answer is `Suite(samples=…)`.

---

## Per run

All five take `over` — the name of the one per-case assertion whose verdicts get
counted — plus a mandatory `threshold` and `tolerance`, both readable as
fractions. The four that count a confusion matrix produce the same metadata: its
four cells, `considered`, and the exclusions of *What is left out of a
denominator*, below. `PassRate` counts no matrix, and is described on its own
card. All five are `error`, never `1.0`, on an empty denominator, and
`not_applicable` where it is empty because the check applied to no case.

Every case must carry a `label` the moment one of the four is declared, and
`Suite` refuses `over` that names no assertion **or** two. Where to put the threshold:
where the system measurably is — chapter 5 of the [guide](guide.md).

All five also take **`by_group`**. Set it and the whole-run figure stays, with
one aggregate added per class the cases declare — `precision[group=refunds]`
beside `precision` — each inheriting the same threshold, the same tolerance and
the same noise floor, computed over that class's cases. Every class or none:
there is no `Precision(group="x")`, because the class that degrades is the one
you were not watching. It costs a `group` on the cases and nothing else
([ADR 0010](adr/0010-per-group-aggregates.md)).

**A different threshold per group is a suite per group.** Every group inherits
the aggregate's one threshold, and there is no way to name a group in an
aggregate, so a class held to `9/10` beside one held to `3/5` is two suites,
each declaring that class's cases and its own aggregate. Two thresholds over
the *same* cases are two aggregates with two names, in one suite
([api.md](api.md#per-class-by_group)).

### `Precision`

**Use it when** false positives are what your users see: the item that should
not have been kept, the ticket that should not have been escalated.

```python
Precision(over="agrees_with_mark", threshold="3/5", tolerance="1/21")
```

`TP / (TP + FP)`. Rises when the system gets choosier — including when it gets
choosier by keeping almost nothing, which is what `Recall` is for.

**`by_group`** — false positives rarely spread evenly. One class the system is
too eager about can sit under a whole-run figure that clears its bar, and this
is what makes it a gate rather than a footnote.

### `Recall`

**Use it when** what is missed is what hurts: the fraud not flagged, the outage
not escalated.

```python
Recall(over="agrees_with_mark", threshold="3/5", tolerance="1/21")
```

`TP / (TP + FN)`. Rises when the system gets more generous, and a system that
keeps everything scores `1.0` — which is what `Precision` is for.

**`by_group`** — what is missed is missed unevenly, and a class the system never
catches is invisible in a run-level recall that the other classes carry.

### `Accuracy`

**Use it when** the two classes matter equally and are roughly balanced.

```python
Accuracy(over="agrees_with_mark", threshold="2/3", tolerance="1/21")
```

`(TP + TN) / considered`. **Watch out** on a skewed suite it flatters: with one
positive in twenty, answering "no" to everything scores `0.95`.

**`by_group`** — the sharpest of the four here, because the flattery is exactly
what a class boundary undoes: a group cannot be carried by another group's
balance. The `classifier` example ships four red per-class figures under two
green whole-run ones, which is the case this parameter exists for.

### `F1`

**Use it when** you need one number and precision and recall are trading against
each other — a stricter prompt keeps fewer items and gets more of them right,
raising one and lowering the other.

```python
F1(over="agrees_with_mark", threshold="3/5", tolerance="1/21")
```

`2TP / (2TP + FP + FN)`. Written that way and not as `2PR / (P + R)`: the same
number with one denominator to check instead of three, and no decision to make
about what `F1` means once precision has already gone to `error`.

**`by_group`** — one number per class, with the same warning as the whole-run
one: it says a class moved, never which of the two halves moved it. Read
`precision[group=…]` and `recall[group=…]` beside it when it does.

### `PassRate`

**Use it when** the question is how many cases the check passed and the cases
carry no human mark: there is nothing to agree with, only a check that passed or
did not.

```python
PassRate(over="finished", threshold="9/10", tolerance="1/21")
```

`passed / considered`, **no label**. A case the check could not judge is
counted, as not passed, and the reason says so: *"1 could not be judged and
counts as not passed"*. A suspended case, a canary, a calibration case and a
reviewed answer are left out, as for the four above. **Produces** `considered`,
`passed`, `not_passed` and `errored_counted`, with `passed + not_passed` equal
to `considered`, beside the exclusions; `errored_excluded` and
`unlabelled_excluded` are written and are always `0` here.

**Watch out** `over` names one check. For a rate over every check of a case,
name a check of your own that combines them, since digline ships none, or
declare one `PassRate` per check.

**`by_group`** — the share per class, beside the whole run, as on the other
four. It is also how a classifier with **more than two classes** is read:
the four above count a matrix with one positive class, and `PassRate` counts
none, so a router that picks one of several queues is held to the right queue
per class with `Equals` and a `group` on each case, and nothing to choose as
positive:

```python
from digline.core import Equals, PassRate
from digline.run import Case, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="router",
    assertions=[Equals()],
    run_assertions=[
        PassRate(over="equals", threshold="9/10", tolerance="1/21", by_group=True)
    ],
    cases=[
        Case(id="t-01", expected="refund", group="refund"),
        Case(id="t-02", expected="refund", group="refund"),
        Case(id="t-03", expected="billing", group="billing"),
        Case(id="t-04", expected="other", group="other"),
    ],
)
```

That is four verdicts: `pass_rate` over the run, and `pass_rate[group=refund]`,
`pass_rate[group=billing]` and `pass_rate[group=other]`, each the share of its
class routed right. No confusion matrix: a case routed to `billing` that
should have gone to `refund` counts against `refund`, and nothing counts it
for `billing`. Where you need to know where the misrouted cases went, that is
in each case's `equals` verdict, not in an aggregate.

### A classifier with more than two classes

`Accuracy` reads the same suite per
class, with `by_group=True`. Each case carries the class it should get, as
`expected` and as `group`, and `label="positive"`, because the mark the four
matrix aggregates read is binary: here it says *this case should agree*, and
nothing more. `OneOf` holds every answer to the list of labels, and `Equals`
to the right one:

```python
from digline.core import Accuracy, Equals, OneOf
from digline.run import Case, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="router",
    assertions=[OneOf(choices=("refund", "billing", "other")), Equals()],
    run_assertions=[
        Accuracy(over="equals", threshold="9/10", tolerance="1/21", by_group=True)
    ],
    cases=[
        Case(id="t-01", expected="refund", group="refund", label="positive"),
        Case(id="t-02", expected="refund", group="refund", label="positive"),
        Case(id="t-03", expected="billing", group="billing", label="positive"),
        Case(id="t-04", expected="other", group="other", label="positive"),
    ],
)
```

Where the router sends `t-02` to `billing` and the rest right, that is
`accuracy` 0.75 over the run, `accuracy[group=refund]` 0.5, and `1.0` for
`billing` and `other`, each with its own threshold verdict, and each compared
with the reference as every aggregate is. With every case marked positive,
each figure is the share of its class answered right, the figure `PassRate`
gives above without a label.

**There is no confusion matrix between classes.** The four cells an
aggregate records are of one positive class against the rest, and nothing
records which class an answer went to in place of which: `t-02` counts
against `refund`, and nothing counts it for `billing`. Which class each
misrouted case went to is in its `equals` verdict's reason, one case at a
time.

### A system that may abstain

A classifier that is allowed to say *I don't know* is read with three
numbers. These are: **coverage**, the share of cases it decides on its own;
**the error among the cases it decided**; and **the time per case**.
digline has no aggregate made for this. The three are built from what it
has: two checks of your own and two aggregates over them, and the run's
recorded answers.

```python
from dataclasses import dataclass

from digline.core import (
    TEXT_ONLY,
    Accuracy,
    AssertionBase,
    EvaluatorInputs,
    OutputKind,
    PassRate,
    Verdict,
)
from digline.run import Case, Suite

ABSTAINED = "undecided"


@dataclass(frozen=True, slots=True)
class Decided(AssertionBase):
    """Passes where the system gave an answer of its own."""

    name: str = "decided"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        assert isinstance(inputs.output, str)
        said = inputs.output.strip()
        return self._binary(said != ABSTAINED, f"answered {said!r}")


@dataclass(frozen=True, slots=True)
class RightIfDecided(AssertionBase):
    """The answer against the expected one, and `error` where the system
    abstained: an abstention is not a wrong answer."""

    name: str = "right_if_decided"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        assert isinstance(inputs.output, str)
        said = inputs.output.strip()
        if said == ABSTAINED:
            return self._error("the system abstained")
        return self._binary(said == inputs.expected, f"answered {said!r}")


suite = Suite(
    tenant="acme",
    environment="staging",
    name="triage",
    assertions=[Decided(), RightIfDecided()],
    run_assertions=[
        PassRate(over="decided", threshold="3/4", tolerance="1/20"),
        Accuracy(over="right_if_decided", threshold="9/10", tolerance="1/20"),
    ],
    cases=[
        Case(id="a", expected="refund", label="positive"),
        Case(id="b", expected="refund", label="positive"),
        Case(id="c", expected="refund", label="positive"),
        Case(id="d", expected="refund", label="positive"),
    ],
    record_responses=True,
)
```

- **Coverage is `pass_rate`**, over `decided`.
- **The error among the decided cases is one minus `accuracy`**, over
  `right_if_decided`. An abstention makes that check `error`, and `Accuracy`
  leaves an errored case out of its denominator (`errored_excluded`). So the
  figure is counted over the cases the system decided, and only those. Every
  case is marked `label="positive"`, as for a classifier with more than two
  classes above: the mark says *this case should agree*.
- **The time per case** is the section *Time per case, the target's* in
  `digline report` and `digline explain`, and `case_latency` in their
  `--json`. It is read from the recorded answers, which is why the suite sets
  `record_responses`. How long the judges took is beside it, in a section of its
  own that needs no recorded answer.

Where the system answers `refund`, `undecided`, `billing` and `refund` to the
four cases, the run reads:
- `pass_rate` 0.75: three cases decided out of four;
- `accuracy` 2/3, with `1 could not be judged` in its reason: two right out
  of the three decided;
- an error among the decided cases of 1/3.

**Three limits, which this recipe does not remove.**

- **An abstention and a real error are one count.** In `Accuracy` both are
  `errored_excluded`, and its reason says *could not be judged* for both.
  In `PassRate` both count as not passed, so a target that failed on a case
  lowers coverage as an abstention would. The two figures cannot tell a
  system that declined from a system that broke. Each case's `decided` and
  `right_if_decided` verdicts can, one case at a time, in their reasons.
- **One aggregate reads one check.** `over` names a single check per case,
  so the two figures are two aggregates over two checks, each with its own
  threshold. No aggregate states the pair together.
- **With several samples, a case is what its samples folded to.** A case
  answered in some samples and abstained in others is not counted as part
  decided. Each check's verdict is folded over the samples first, and the
  fold decides the case:
  - its score is the mean of the samples that were judged, held to the
    check's threshold. At the threshold of `1.0` above, `decided` passes only
    where every sample answered;
  - an errored sample counts against agreement and never for it. Below the
    suite's `min_agreement` the folded verdict is `error`, so a case whose
    abstentions broke the agreement leaves the denominator of `accuracy` as
    an abstaining case does.

  The same holds for a flag a check writes into its metadata. A value that is
  not a number survives the fold only where every sample wrote the same one,
  and is dropped otherwise. So a custom aggregate that reads such a flag from
  the metadata finds it missing exactly on the cases that wavered.

There is no status of its own for an abstention. `not_applicable` is not one:
it says the check has nothing to do with the case, and here the question was
asked and not answered. The recipe borrows `error` for it, and the first limit
is what that costs.

---

---

## What is left out of a denominator

Seven exclusions, and every one of them is counted in the verdict's metadata so
that a number can be reconciled with the case file:

| | |
|---|---|
| `suspended_excluded` | somebody set the case aside; it never ran |
| `errored_excluded` | the check could not be judged |
| `unlabelled_excluded` | the case carries no human mark to count against |
| `not_applicable_excluded` | the check does not apply to the case, which it found in the answer. Written only where it is not zero — see [`api.md`](api.md#a-check-that-does-not-apply) |
| `canary_excluded` | the case watches the model rather than measuring it — see [`api.md`](api.md#casecanary-watching-the-model-instead-of-measuring-it) |
| `calibration_excluded` | the case calibrates the judge on a fixed answer — see [`api.md`](api.md#casecalibration-watching-the-judges-scale) |
| `reviewed_excluded` | the case is an answer a person said yes or no about, and measures the judge against that person, and on an episode's answer the suite's checks on its steps too — see [`api.md`](api.md#casereviewed_answer-a-persons-yes-or-no-about-an-answer) |

`suspended_excluded` is the one figure here that can be improved by doing
*less* work, which is why it is never printed on its own. The clause naming the
canary appears only when there is one: rendered always, it would have rewritten
the recorded reason of every aggregate verdict in every baseline already
committed. The calibration clause, and the `calibration_excluded` key itself,
appear only when there is one too, for the same reason, and so do the reviewed
clause and `reviewed_excluded`.

## Targets

Not a metric, but the other half of what a suite declares: the thing the
assertions are pointed at. A target is any callable `(Case) -> Response`, and
most are ten lines of your own. `digline.targets` exists for the case that is
always the same shape — a prompt file, a model, a bill.

### `ProviderTarget`

**Use it when** the system under test is a prompt sent to a provider: one call,
one turn. An agent is a function target that calls your own code
([`declarative.md`](declarative.md#what-it-cannot-say)), its steps reported by
it or read through `digline.recorder.wrap()`.

```python
AnthropicTarget(
    prompt_file=Path(__file__).parent / "prompts/answer.md",
    system_file=Path(__file__).parent / "prompts/system.md",
    model="claude-sonnet-5",
    max_tokens=1024,
)
```

**Takes** `prompt_file`, `model`, and whatever the plugin needs;
`system` or `system_file`, never both. **Produces** a `Response` with the
composed prompt in `input`, the cost in `cost_usd`, the measured duration in
`latency_ms`, and the model and token counts in `metadata`, with the call's
`tools` and its `steps` where the provider reported tool calls.
**Watch out** both files are recorded in every run, so the baseline carries the
prompt that produced it — which is the point, and which means a redacted run
withholds them unless the suite says `Disclosure(artifact_body=True)`.
A declared file outside the perimeter is refused when the run is made; one under
`.digline` or `.git` is refused by the command that would let it cross. Neither is
dropped in silence.

### `HttpTarget`

**Use it when** the application is not Python, or is not importable — a JVM
service, a Go binary, something behind a gateway.

```python
HttpTarget(
    "http://localhost:8080/classify",
    request=lambda case: {"text": case.vars["text"]},
    output_path="data",
    cost_path="usage.cost_usd",
    latency_from_response="usage.elapsed_ms",
)
```

**Takes** a URL, a callable that builds the body from the case, and dotted paths
to the answer, the cost and the time the service reports, and for an agent
behind the URL, `tools_path` or `tool_calls_path` to the calls it made.
**Produces** a `Response` like any other target. It reports no steps, so
`MaxSteps` errors on it ([`declarative.md`](declarative.md#the-trajectory-tools_path-and-tool_calls_path)).
**Watch out** `preflight` asks whether anything is listening before the first
case, so a service that is down fails once with a sentence rather than once per
case with a stack trace. Without `latency_from_response` the round trip is
measured here, network included — a different number measuring a different
thing. `urllib` only: for retries, pooling or auth, pass your own callable.

### `PromptTemplate`

**Use it when** you want the prompt in a file rather than in a Python string —
which you do, because a file is diffable and a run records it.

```python
PromptTemplate(Path(__file__).parent / "prompts/answer.md")
```

**Takes** a path, read at construction. **Produces** `text`, `sha`, `variables`,
and `render(vars)`.
**Watch out** substitution is `{identifier}` by regex, never `str.format`, so
JSON in a prompt survives. Values render deterministically or are refused: an
object whose `str()` carries a memory address would give two runs two prompts
and no record of why.

### `Pricing`

**Use it when** the plugin's list is stale, which it will be.

```python
ANTHROPIC_PRICING.override("claude-sonnet-5", ModelPrice(2.5, 12.0, 0.25))
```

**Takes** USD per million tokens. **Produces** `cost(model, usage) -> float`.
**Watch out** an unknown model **raises**. A model priced at zero passes every
`CostBudget` there is, and does it quietly.

## See also

- [`guide.md`](guide.md) — how these get calibrated, in the order the problems arrive
- [`api.md`](api.md) — the full parameter reference, the judge protocols, custom assertions
- [`adr/0001-verdict-not-score.md`](adr/0001-verdict-not-score.md) — why a verdict has three states
