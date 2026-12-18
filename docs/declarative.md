# The suite as data

A suite can be a `suite.py` or a `suite.toml`. The extension chooses; there is
no flag. Both build the same objects and run through the same engine, and a
suite ported from one to the other keeps its baseline.

Reach for the TOML form when the suite is plain data — cases, checks,
thresholds, an endpoint — and nobody on the team writes Python. Reach for the
Python form when it is not, which the next-to-last section names exactly.

The reasoning behind every rule here is
[ADR 0007](adr/0007-the-declarative-suite-format.md).

## The two files

A suite is always two files. The rules and the data change at different rhythms,
usually by different hands, and a diff has to say which one moved.

```toml
# suite.toml
[suite]
tenant = "northwind"
environment = "staging"
name = "support"
cases = "cases.json"

[target]
type = "http"
url = "http://127.0.0.1:8730/answer"
output_path = "data.answer"
cost_path = "usage.cost_usd"

  [target.body]
  question = "case.vars.question"

[[assertions]]
type = "contains"
needle = "Northwind Support"

[[assertions]]
type = "cost_budget"
max_usd = 0.02
tolerance = 0.05
```

**Two numbers every check carries.** A check scores each case between 0 and 1,
and **`threshold`** is the score it must reach to pass: a `cost_budget` passes
at `0.5` unless it says otherwise, and a `contains` at `1.0`. **`tolerance`**
is read later, by `digline compare`, against the reference: a score that moved
by no more than the tolerance is *unchanged*, and one that dropped further,
and beyond the noise the reference measured where it measured any, *got
worse*. It is what a reviewer decided is acceptable. A judge's check has no
default for either, and a budget none for its tolerance, because there no
default could be right ([API reference](api.md#the-assertions)). Where a judge gives the score, how
far to trust it, and so where to put both numbers, is
[calibrating the judge](calibration.md).

```json
[
  {"id": "where-is-my-order", "vars": {"question": "Where is order 4821?"}},
  {"id": "how-do-i-return",   "vars": {"question": "How do I send it back?"}}
]
```

A case is a JSON object whose keys are `Case`'s fields, so the file needs no
schema of its own: `id`, `vars`, `expected`, `label`, `group`, `context`,
`metadata`, `suspended`, `canary`, `calibration`, `reviewed_answer`, `expect`
([below](#each-case-its-own-expectation-needle_from)). Name one
that does not exist and the loader lists the ones that do. `calibration` and
`reviewed_answer` are the two fields that are objects, and their own keys are
refused by name the same way:

```json
{"id": "half-supported",
 "context": ["Refunds take 30 days.", "A receipt is required."],
 "calibration": {"output": "Refunds take 30 days and need no receipt.",
                 "check": "faithfulness", "low": 0.3, "high": 0.7,
                 "input": "How do refunds work?"}}
```

What it is, and what it refuses, is in the
[API reference](api.md#casecalibration-watching-the-judges-scale).

A reviewed answer is a recorded answer and a person's yes or no about it,
`good` as JSON's `true` or `false`. Here one answer was reviewed good and
another not:

```json
[
  {"id": "cap-5c1e0a9d2b7f4e31-9f8e7d6c",
   "reviewed_answer": {"output": "Fourteen days from the day the parcel is back with us.",
                       "check": "llm_rubric", "good": true,
                       "input": "How long does a refund take?"}},
  {"id": "cap-5c1e0a9d2b7f4e31-4c3b2a1d",
   "reviewed_answer": {"output": "Refunds are instant.",
                       "check": "llm_rubric", "good": false,
                       "input": "How long does a refund take?"}}
]
```

The target is not asked for it, the check it names judges the answer, and a
judge that says the other of what the person said fails the case: `digline
report` and `digline compare` exit `1`. An answer taken from an episode
carries its steps, and the suite's `tools_called`, `tool_called_with`,
`subsequence`, `before`, `never` and `max_steps` run on it too: on a yes, a
red one fails the case the same way. What it is, and what it refuses, is in
the
[API reference](api.md#casereviewed_answer-a-persons-yes-or-no-about-an-answer).

Then the cycle you already know:

```console
$ digline run     --suite suite.toml
$ digline promote --suite suite.toml --run latest --replacing none
$ digline compare --suite suite.toml --run latest
```

A complete, runnable version of this is in `examples/quickstart-toml/`, with the
application it talks to.

**Every relative path is relative to the suite file**, never to the directory
you happen to run from: `cases.json` sits beside `suite.toml`, and so does the
prompt a `[target]` names.

## `[suite]`

The same names as `Suite`'s own fields, the same defaults, the same refusals.

| Key | |
|---|---|
| `tenant` | mandatory. The perimeter, and a directory: everything lands in `.digline/<tenant>/` |
| `environment` | mandatory, no default. Where inside the perimeter this ran — `staging`, `production` |
| `name` | mandatory. The suite's name, which is what a baseline is filed under |
| `cases` | mandatory. The cases file, always a file, or an array of files read in order: `["cases.json", "captured.json"]` |
| `samples` | how many times to ask the target per case. Default 1 |
| `min_agreement` | mandatory as soon as `samples > 1`. Written as a count: `"2/3"` |
| `artifacts` | files that *are* the thing under test — a prompt above all. Each path is written from the suite's directory, and must resolve inside the root, or be a file the root's entry in `digline.toml` lists in `shared`: a shared file is recorded under `repo:/<path from the top>`, as in `../../agent/instructions.md` recorded as `repo:/agent/instructions.md` ([where digline lives in a repository](repository.md)) |
| `pinned` | files among `artifacts` that must not drift: a run whose pinned file changed is not promoted without `--accepting-pin`. The same paths, held to the same perimeter, a shared file included, which is pinned under its `repo:/` key |
| `record_responses` | `true` to keep what the target answered in the run, one entry per sample, so `digline rejudge` can judge it again. Default `false`. It is written inside the perimeter and never crosses it. It governs the answers and not the judge's words: where a judged check's samples disagree, what each said is kept in the run either way. Outside `config_hash` |
| `deterministic_output` | `true` where the same input gives the same answer. Default `false`, never deduced from the checks. Read only by `digline record import`, where a yes then also writes the answer as an `expected`. Outside `config_hash` |
| `review_rule` | What a person's yes means for this suite's reviewed answers, in your words: the [review page](view.md#the-review-one-answer-at-a-time) shows it above every verdict. Outside `config_hash` |

`disclosure` is **not** settable here. See "What it cannot say".

## `[capture]`

Where the cases `digline record import` writes go, under which regime, and for
which judged check:

```toml
[suite]
cases = ["cases.json", "captured.json"]

[capture]
cases_file = "captured.json"
repository = "private"
check = "llm_rubric"
```

| Key | |
|---|---|
| `cases_file` | mandatory. Capture's own file, read from the suite file's directory |
| `repository` | mandatory, no default: `"private"` or `"public"`. Under `"public"` the import lists and refuses to write |
| `check` | the judged assertion the cases are reviewed for. Without it the import lists and refuses to write |

The suite loads the file itself, as one of `cases`; one that declares
`[capture]` and leaves the file out of `cases` is refused when it loads,
naming the cases left out. Until the first import the file does not exist, and
that is no case: a suite that declares `[capture]` may hold none, and its run
judges nothing and exits 2. A table in a reviewed file is the change ADR 0007 §7 asks for,
so a data suite declares its source as a `suite.py` does
([ADR 0059](adr/0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md)
§4). The import is in [`record.md`](record.md).

## `[suggest]`

The model `digline suggest` asks to fill its proposal, by coordinates as a
judge is. It is no part of the suite: no run reads it, and the suite's
`config_hash` is the same with it or without it. `model` is its one key, and
any other is refused by name ([suggest.md](suggest.md#the-assistant)):

```toml
[suggest]
model = "anthropic/claude-haiku-4-5"
```

A suite that samples without a floor, declares no assertions, repeats a case id
or asks for a ratio no sample count can produce is refused when it loads — with
the same sentence the Python form gives, because it is the same check running.

## `[[assertions]]`

An ordered list. `type` selects the check; every other key is passed to it as
its own parameter, and the parameters are the ones in
[`docs/metrics.md`](metrics.md) — this format adds none and renames none.

The order is kept, because it is the order the report shows.

```toml
[[assertions]]
type = "regex"
pattern = "^[A-Z]"
name = "starts_capitalised"
```

`name` is worth setting whenever a suite has two checks of one kind: it is what
the report prints and what a comparison pairs on.

**`criteria`, on a composite judged check.** The
names of the judged checks that ask apart what this one asks in one rubric:
`criteria = ["addressee", "language"]`. The agreement reading then names the
reviewed answers on which the composite is not the conjunction of its
criteria ([calibration](calibration.md#choosing-the-judge)). It is the suite's
and not the check's: written in `[suite]` it is refused with where it goes,
and it is outside `config_hash` and every identity.

**A date or a time goes in quotes.** TOML has date and time literals, and
`arguments = { when = 1999-09-09T09:00:00Z }` is one. A model sends JSON, which
has none, so the value arrives as text, and a literal could never match it:
`tool_called_with` refuses one when the suite loads. Write
`when = "1999-09-09T09:00:00Z"`, the text the model sends.

**Per case:** `equals`, `contains`, `not_contains`, `affix`, `is_json`,
`json_schema`, `length`, `levenshtein`, `one_of`, `regex`, `llm_rubric`, `faithfulness`,
`pii_absent`, `tools_called`, `tool_called_with`, `subsequence`, `before`,
`never`, `max_steps`, `cost_budget`, `latency_budget`, `repeated`.

**Per run:** `precision`, `recall`, `accuracy`, `f1`, `pass_rate`; the last
needs no label on the cases.

The token is the name the check already carries in a report and in a baseline,
so if you have read the output you can write the file.

### Each case its own expectation: `needle_from`

A check holds for every case that declares what it
reads. When each case expects something of its own, the check names a key,
and each case says its value under `expect` in the cases file:

```toml
[[assertions]]
type = "contains"
needle_from = "must"

[[assertions]]
type = "not_contains"
needle_from = "must_not"
```

```json
[
  {"id": "where-is-my-order", "vars": {"question": "Where is order 4821?"},
   "expect": {"must": "4821", "must_not": "refund"}},
  {"id": "how-do-i-return", "vars": {"question": "How do I send it back?"},
   "expect": {"must": "label"}}
]
```

`contains`, `not_contains` and `affix` take `needle_from` and `affix_from`,
and `llm_rubric` takes `rubric_from`, in place of `needle`, `affix` and
`rubric`: writing both, or neither, is refused by name. `expect` is a table of
names to text, and an empty table, an empty name, empty text or a value that is
not text is refused, naming the case.

`one_of` takes `choices`, an array, or `choices_from`, and `field` for a
structured output. A value in `expect` may be an
array of texts, which `one_of` reads as the case's own list; an empty array,
an empty text in it and a text listed twice are refused, naming the case, and
a check that reads one text meets an array as an `error`:

```toml
[[assertions]]
type = "one_of"
choices_from = "labels"
field = "data.label"
```

```json
[
  {"id": "t-01", "vars": {"ask": "My parcel never came"},
   "expect": {"labels": ["refund", "shipping"]}},
  {"id": "t-02", "vars": {"ask": "Thanks!"}, "expect": {"labels": "other"}}
]
```
 A case that declares no value for a key
is **not asked** that check, and the line before the run says so: here
`how-do-i-return` is not asked `not_contains`. The key's name is part of the
check, and the values are the case's data, so an expectation rewritten
between two runs is compared as the same check, and `digline compare` says
*the case's expectation changed*. What else it means, for an aggregate, a
calibration case and a reviewed answer, is in the
[API reference](api.md#an-expectation-per-case-needle_from-affix_from-rubric_from).

### Aggregates go in the same list

They are written as entries like any other and land where they belong. `over`
names a **check's name**, not a type:

```toml
[[assertions]]
type = "precision"
over = "contains"
threshold = "9/10"
tolerance = "1/10"
```

A `threshold` that is really a count of cases is written as one. An `over` that
matches nothing is refused; so is one that matches two, and the fix is to give
one of them a `name`.

### `by_group` splits an aggregate by class

An aggregate over the whole run is an average, and an average carries a class
that is broken. Give the cases a `group` and set `by_group` on the aggregate,
and you keep the whole-run figure and gain one per class:

```json
[
  {"id": "art-01", "label": "positive", "group": "refunds", "vars": {"question": "…"}},
  {"id": "art-02", "label": "negative", "group": "travel",  "vars": {"question": "…"}}
]
```

```toml
[[assertions]]
type = "precision"
over = "contains"
threshold = "1/2"
tolerance = "1/2"
by_group = true
```

That suite gates on three names rather than one — `precision`,
`precision[group=refunds]`, `precision[group=travel]` — with the threshold, the
tolerance and the ADR 0006 noise floor inherited and computed over each group's
own cases. The groups come from the cases and never from a declaration, so a
class appears the moment a case names it.

Nothing to learn beyond those two words: `group` is a `Case` field like any
other and `by_group` is a parameter like any other, which is why neither needed
a rule of its own here.

**There is no `group` on an assertion.** You get every class or none — the class
that degrades is the one you were not watching — and the near miss is caught by
name:

```
suite.toml, [[assertions]] #2: `precision` has no parameter `group`.
Did you mean `by_group`?
```

Nor a narrower form by group: every case is asked every entry of the list,
except a check that reads a key of `expect` the case does not declare
([above](#each-case-its-own-expectation-needle_from)), so write a check only
where every case it is asked holds it.

**Two bars on one figure, a strict one and a loose one, are two entries with
two `name`s.** Without them both entries are called `precision` and share an
identity, and a comparison can pair them only by their order. Both are gates;
a bar you want to watch without gating on goes in a suite of its own, below
([`api.md`](api.md#per-class-by_group)).

**A run judges every case of its suite, and never a group of them.** There is
no way to run one group, as there is none to gate on one
([ADR 0010](adr/0010-per-group-aggregates.md) §5). So the cases of an
experiment you want to keep apart, a rubric tried on a handful of answers or a
class you are not ready to gate on, go in **a suite of their own**, with its
own `name` and its own cases file. Its runs, its baseline and its comparisons
are then its own, and the suite that gates is not moved by them.

The reasoning is in [ADR 0010](adr/0010-per-group-aggregates.md).

### `repeated` wraps another check

For judge noise: the same output graded several times.

```toml
[[assertions]]
type = "repeated"
samples = 3
min_agreement = "2/3"

  [assertions.inner]
  type = "llm_rubric"
  rubric = "Does the reply answer the question in at most three sentences?"
  judge = "anthropic/claude-haiku-4-5"
  threshold = 0.7
  tolerance = 0.05
```

`[assertions.inner]` is a check written the same way as any other — the rules
above, applied again.

The suite's own `samples`, at the top of the file, asks the target for that
many answers a case, and the `repeated` grades each of them: `samples = 2`
above a `repeated` of 3 is **6 judgements a case**. `digline run` says that figure before the first call
(*each answer is judged 3 times by llm_rubric, 6 judgements a case*), and the
run report prints beside each case's mean how many single judgements it rests
on and how many passed (*6 judgements, 4 in favour*).

Those judgements are paid for. `digline run` says before the first call what
the suite's newest stored run cost per case and sample, scaled to this
run's cases times its samples (the newest of the
same `--series` where there is one, never a replay, and the line names the
series and the configuration it read), and
`digline run --suite suite.toml --max-cost 0.50` stops the run between two
cases once what it has measured is above 0.50 USD, exit 2, with the `--resume`
command that finishes it. It stops after the case that crossed the ceiling, so
the run can spend more than 0.50 USD by at most one case, and what one case
costs is not known before it is made. The ceiling is the command line's, not the file's:
a suite does not declare one. ([ADR 0064](adr/0064-a-runs-cost-estimated-before-and-capped-during.md))
So is a ceiling over several runs: `--series NAME
--max-cost-series USD` adds up the finished runs that name the series before
the first call, refuses the run with 64 where they reached the ceiling, and
otherwise gives it what is left as its `--max-cost`.
([ADR 0073](adr/0073-the-cost-of-a-series-of-runs.md))

**`samples` and `repeated` decide the same way.** Both fold the judgements
into their mean and hold it against the check's `threshold`, and
`min_agreement` is a floor on the share of them that reached the majority
verdict: below it the verdict is `error`, never a pass. Neither is a majority
vote. Three judgements of 1, 0 and 0 against a `threshold` of 0.3 pass at
0.333333, though two of the three said no. What differs is what is asked
again: `samples` asks the target for another answer, and `repeated` asks the
judge about the same one.

**At least k of n, before 1.4.** With a judge that answers 0 or 1, the mean is the share
that passed, so the threshold is k/n written at the six decimals a score is
kept at. *At least 2 of 3* is `threshold = 0.666667`, with `min_agreement =
"2/3"` so that a split of two to one is a verdict and not an `error`: two of
three pass at 0.666667, and one of three fails at 0.333333. `0.67` fails two
of three. A judge whose scores fall between 0 and 1 gives a mean that is not
a count, and no threshold reads it as one. Measured on 2026-11-14 on both,
`samples = 3` and a `repeated` of 3, with a judge that voted in turn.
From digline 1.4 the count is said as one, below.

### At least k of n: `at_least`

A judged check, or a `repeated`, may pass on a
count of its judgements instead of on their mean:

```toml
[[assertions]]
type = "repeated"
samples = 3
min_agreement = "1/3"
at_least = "2/3"

  [assertions.inner]
  type = "llm_rubric"
  rubric = "Does the reply answer the question in at most three sentences?"
  judge = "anthropic/claude-haiku-4-5"
  threshold = 0.7
  tolerance = 0.05
```

The check passes where **at least 2 of its 3 judgements each reached the
`threshold`**, 0.7 here. In Python it is `at_least="2/3"`, on `LlmRubric`,
`Faithfulness` or `Repeated`.

**How it differs from `threshold` on the mean.** Three judgements of 0.9,
0.8 and 0.2 have a mean of 0.633333: held against 0.7 the check fails,
though two of the three passed. At `"2/3"` it passes. And 1, 0 and 0
against a `threshold` of 0.3 pass on the mean at 0.333333, though two of
the three said no: at `"2/3"` they fail. A threshold reads how high the
judgements were, `at_least` how many of them cleared the bar, whatever
scale the judge answers on.

**What the verdict says.** Its score is the share of the n judgements that
reached the threshold, `2/3` as 0.666667, and its threshold is k/n: the
status is the comparison it is on every other check. The mean is kept
beside the count, as `mean_score` in the verdict's metadata, with `at_least`
and `at_least_of`, k and n, and `judgement_threshold`, the bar each
judgement was held to; the run report shows it, *3 judgements, 2 in favour
· mean 0.633333*. Since the score is the count, `compare`'s `tolerance` and
the *uncertain* fact read the count, not the mean: at n = 3 one judgement
moves the score by 0.333333. A judgement that could not be judged is not in
favour.

**n is the judgements the suite produces**, its `samples` times the
`repeated`'s: `samples = 2` above a `repeated` of 3 is `"k/6"`. Any other n is
refused when the suite loads, naming both numbers:

```
suite.toml: suite 'support': check 'llm_rubric' declares at_least "2/3",
n = 3, and the suite gives it 6 judgements a case (samples 2 × repeats 3):
n is that number
```

It is written `"k/n"` and nothing else, because n is checked: a decimal or
a reduced fraction would lose it. k is at least 1, since *at least none*
passes every answer, and n at least 2. On a `repeated` it is declared on the
`repeated`, never on what it wraps. `min_agreement` still applies as it
does without it: below it the verdict is `error`, so a floor of `"1/3"`
lets a two-to-one split be counted.

**What it moves.** `config_hash`, so a reference is not promoted across it,
and only for a suite that declares it: no other suite's hash moves. No
check's identity moves, so a run before and after it still pairs, and the
first comparison shows the score moving from a mean to a count. There is no
default: a check without it folds by the mean, as before
([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §7).

## The judge, by coordinates

```toml
judge = "anthropic/claude-haiku-4-5"
```

Or, where it needs settings of its own, a table: see
[A judge set up in the file](#a-judge-set-up-in-the-file-a-table) below.

`provider/model`. The provider half is the name a plugin registers under; the
model half is handed to that plugin untouched, so an identifier with slashes of
its own — a Bedrock inference profile ARN, say — arrives whole.

The plugin has to be installed: `uv add digline-anthropic`, or the equivalent
for `digline-openai` and `digline-bedrock`. Naming one that is not installed
tells you which package to install.

One coordinate answers for both kinds of judge. `llm_rubric` is given the
plugin's scoring judge and `faithfulness` its claim judge, because every plugin
ships both.

**No key appears in a suite file.** There is no `api_key` and there will not
be: a suite is a file that gets committed, and each provider's own SDK reads the
key from the environment. Set `ANTHROPIC_API_KEY` (or the equivalent) where the
run happens.

**A coordinate carries the instrument, not its settings.** Written as a
string, the judge grades with the plugin's own defaults. A judge that needs a
different `max_tokens` or a different temperature is written as a table
(below); a judge with rules of its own is an object, and objects live in a
`suite.py`.

**Its price is not a setting.** A model the plugin's price list does not have
cannot be priced, so every check its judge judges errors with its cost not
known, and the sentence names the key to write. `judge_pricing`, beside
`judge`, declares the rates in USD per million tokens,
in the shape [`[target.pricing]`](#what-the-endpoint-charges-targetpricing)
has:

```toml
[[assertions]]
type = "llm_rubric"
rubric = "Does the answer name the refund window?"
judge = "anthropic/claude-newest"
judge_pricing = { input_per_mtok = 1.0, output_per_mtok = 5.0 }
```

`input_per_mtok` and `output_per_mtok` are mandatory, `cache_read_per_mtok` and
`cache_write_per_mtok` optional, as the provider lists them. A model the
plugin lists needs none.

### A judge set up in the file: a table

`judge` may be a table of five keys instead of a
string:

```toml
[[assertions]]
type = "llm_rubric"
name = "tone"
rubric = "Is the answer courteous and plain?"
judge = { model = "openai/gpt-5-mini", max_tokens = 2048, temperature = 0.2 }
threshold = 0.7
tolerance = 0.05
```

| Key | |
|---|---|
| `model` | mandatory. The coordinate, with the string form's rules |
| `max_tokens` | a whole number of at least 1, handed to the plugin's judge as its own `max_tokens` |
| `temperature` | a number from 0 to 2, handed the same way. A plugin that refuses one refuses it when the suite loads, with its own reason: digline-anthropic's judges refuse every temperature |
| `pricing` | the rates, in `judge_pricing`'s shape and with its rules: `input_per_mtok` and `output_per_mtok` mandatory, the two cache rates optional |
| `language` | the language the judge writes its reason in, a name of one line: letters, spaces and hyphens, at most 40 characters, such as `"Italian"` or `"Brazilian Portuguese"` |

What the table sets wins over the plugin's
default, and a key it leaves out keeps that default. The judge it builds is
the one a `suite.py` builds with the same arguments, and the run records it
the same way: `max_tokens`, and `temperature` where one was sent, in the
run's `judge_config`, beside the digest of the judge's instruction.
`digline explain` shows them. Raise `max_tokens` in the file and the next
`compare` says the judge changed, as it says it for a judge built in Python.
Nothing records whether a value came from the table or from the plugin's
default: the run records what was sent.

**`language` asks for the reason in that language, and nothing else.** The
judge's instruction, digline's own, closes with one more line, *"Write the
reason in Italian; the score and the JSON shape are unchanged."*, and
nothing else in it changes:

```toml
judge = { model = "openai/gpt-5-mini", language = "Italian" }
```

A new line is a new instruction, so its digest in `judge_config` moves, and
`language` is recorded beside `temperature`: the first `compare` against a
reference judged without it says the judge changed, once, and promoted, the
next one does not. A `suite.py` passes the same `language=` to the plugin's
judge.

**Without `language`, the judge writes in the rubric's language.**
Before 1.6.0, a judge with nothing to go by wrote its reasons in
one language in one sample and another in the next. So a judge that grades
against a rubric closes its instruction with *"Write the reason in the
language the rubric is written in; the score and the JSON shape are
unchanged."* That is a new instruction, so its digest moves once: the first
`compare` under 1.6 against a reference judged before it says the judge
changed, and promoted, the next one does not. Nothing new is recorded, and
`language` still appears only where one was declared. A declared `language`
replaces the line. The judge that counts claims, for `faithfulness`, is
given no rubric and is asked as before. digline does not guess the language
itself: the judge is told where to read it.
([ADR 0068](adr/0068-a-judge-set-up-in-the-suite-toml.md) §1, as amended
2026-12-06)

`pricing` prices a model the plugin's list does
not have, and the judge's check that its model has a price, made before the
first call of the run, then lets it through:

```toml
judge = { model = "anthropic/claude-newest", pricing = { input_per_mtok = 1.0, output_per_mtok = 5.0 } }
```

**Refused when the suite loads**, each by its key: any key but these five,
naming them; a table with no `model`; a `max_tokens` that is not a whole
number of at least 1; a `temperature` that is not a number from 0 to 2;
a `pricing` without both of its mandatory rates; a `language` that is not
a name of one line of letters, spaces and hyphens, at most 40 characters; and `judge_pricing` beside a
table, which is two prices for one judge. Beside a string, `judge_pricing`
stays as it is.

The table holds no credential, no instruction of the judge's own, and no
other parameter of a plugin's, a `region` or a `base_url`: a judge set up
beyond these five is an object, in a `suite.py`
([ADR 0068](adr/0068-a-judge-set-up-in-the-suite-toml.md)).

## `[target]`

Two forms, and there is no third. And none, where the suite calls none: a
suite whose cases are all reviewed answers or calibration cases, which the run
never calls the target for, may leave `[target]` out. One case the target
answers needs it, and loading the suite without one is refused, naming that
case ([ADR 0059](adr/0059-a-reviewed-answer-a-grouped-listing-a-source-as-data.md)
§1).

### `type = "http"`

Your application, on the other end of a URL. It can be written in anything.
Its prompt and its model are inside it, so a run's `config_hash` does not see
them: compare setups through the recordings, with
[`digline record compare`](record.md#comparing-setups-digline-record-compare);
the run's identity is the suite's, not the app's.

| Key | |
|---|---|
| `url` | mandatory |
| `output_path` | mandatory. Where the answer lives in the response, dotted |
| `cost_path` | where the application reports what the call cost |
| `latency_from_response` | where it reports its own time. Left out, digline times the round trip, which includes the network |
| `config_path` | where it says which model answered and how it was set up. Worth writing: without it a run records nothing about the system under test |
| `expect_config` | the configuration you expect it to report. A reported value that contradicts it errors the case. See below |
| `tools_path` | where it lists the tools the model called, by name and in order |
| `tool_calls_path` | where it lists those calls with their arguments. See below |
| `usage_path` | where it reports the token counts. See below |
| `headers` | sent with every request |
| `timeout` | seconds. Default 30 |
| `[target.body]` | mandatory: the payload |

**Before the first case, digline sends a `HEAD` to `url`**, to ask whether
anything is listening: a service that is down fails once, with a sentence,
instead of once per case. Any status is an answer, a `404` or a `405` too.
So your application **answers a `HEAD` without calling the model**: a route
that treats every request as a question pays for one call to nobody, and if
it records its calls, through `digline record proxy` or a recorder of its
own, it records that call as well. The run's own calls are marked as the
gate's and kept apart (see [the recording's format](recording-format.md)),
which `digline record status` and the recorder page count as *from gate
runs*, but the cheapest call is the one not made.

#### The trajectory: `tools_path` and `tool_calls_path`

Without one of these, `tools_called` and `tool_called_with` **load and then
error on every case** — a check that cannot be answered rather than one that
refuses, which is the worse of the two. `subsequence`, `before` and `never`
read the same names. `max_steps` counts an agent's steps, which an HTTP
target does not report, so it errors on every case of this target.

Declare `tool_calls_path` alone and you are done: the names come from the calls,
so the two cannot disagree. Declaring both is allowed, and they must agree in
the same order — digline refuses the answer rather than choosing a reading.

```json
{"trajectory": {"calls": [
  {"tool": "activate_skill",
   "arguments": {"skill": "invoice"},
   "status": "success",
   "result": "ok"}
]}}
```

`status` is **mandatory** on every call and is one of `success`, `error` or
`not_reported`. There is no default: a tool that ran and failed must not be able
to report as one that worked by saying nothing. Report `not_reported` — with
`result_absence` beside it — where your application does not know.

A call your application could not name is `"tool": null`, which keeps its
position; `""` is refused rather than read as that absence. An argument never
leaves your perimeter: `tool_called_with` records how much of what you declared
matched, never what the model sent.

#### The counts: `usage_path`

An object, by digline's own names — `input_tokens` and `output_tokens` are
mandatory, `cache_read_tokens`, `cache_write_tokens` and `thinking_tokens`
optional. Any other key is refused, because a count under another name is a
count nothing adds up.

```json
{"usage": {"input_tokens": 120, "output_tokens": 44, "cache_read_tokens": 9}}
```

Leave `usage_path` out and the run records no counts, which is an honest answer.
It does not record zeros.

#### The review: `expect_config`

A configuration your application reports is written by your application. digline
checks its shape — the keys are closed, the values are scalars — but not its
truth, so `provider` and `model` reach a run, and cross a boundary, as values
nobody reviewed. That is what this key repairs: **you declare the system you
expect, your application reports, and a contradiction errors the case naming
both values.** The value in the record is then one that went through a pull
request.

```toml
[target]
type = "http"
url = "http://localhost:8080/answer"
output_path = "data"
config_path = "config"
expect_config = { provider = "gemini", model = "gemini-2.5-flash" }
```

**Partial on purpose: the keys you name are the keys checked.** Declare
`provider` and `model` and nothing else is constrained — a temperature you did
not name is recorded and not reviewed. Nothing is mandatory, including `region`.
What *is* refused, at load time rather than mid-run:

- `expect_config` without `config_path`, because then no configuration is ever
  read, the check never runs, and the run is green whatever answered;
- an empty `expect_config`, which accepts everything — exactly what leaving the
  key out does, except that it looks like a review;
- a key outside the closed table, or a value that is not a scalar, because an
  application could never report one and the expectation could never be met.

A key you declare and your application never reports is a mismatch too. Absence
is not agreement: you asked, and got none of an answer.

!!! warning "What this does not fix"

    **A suite that declares no `expect_config` is in exactly the position it was
    before**, which is every suite that has not adopted the key: `provider` and
    `model` are values your application chose, they travel in clear, and nobody
    checked them. Worse, a *reader of the run* cannot tell the two apart — the
    fact that a configuration was reviewed is not yet recorded in the document.
    [ADR 0030](adr/0030-the-configuration-an-application-reports.md) §5.1 owes
    that field to a schema bump and §6 says plainly what stays open until then.
    Declaring the paths above does not close it; declaring `expect_config` closes
    it for your suite only.

`[target.body]` is shaped like the payload itself. A leaf string that starts
with `case.` reads from the case; anything else is a literal:

```toml
  [target.body]
  question = "case.vars.question"
  channel  = "email"
```

Readable: `case.id`, `case.expected`, `case.context`, `case.vars.<key>`,
`case.metadata.<key>`. One level of reference and no expressions — no
concatenation, no conditionals, no formatting — so the nesting, the arrays and
the types of a real payload survive, because the table *is* the payload. A
reference that names no case field is refused when the suite loads, not once
per case half way through a run.

The one shape this gives up is a body that has to be *computed*. That is what
`HttpTarget(request=…)` remains for, in a `suite.py`.

### `type = "provider"`

A model, called directly. This one needs a key in the environment.

```toml
[target]
type = "provider"
provider = "anthropic/claude-haiku-4-5"
prompt_file = "prompt.md"
max_tokens = 500
```

`provider` is the coordinate. Everything else is a parameter **that plugin**
names — `prompt_file`, `system`, `system_file`, `max_tokens`, `prefill` and its
peers; a misspelling is refused with what the plugin does accept. `model` is
not among them: it is the coordinate's second half, and writing it twice would
give one fact two places to be wrong. The anthropic plugin refuses `temperature`
by name: Anthropic's API no longer accepts it, and the `anthropic` SDK has not
since 1.0.0.

`client` is not configuration either — it is where a test injects a stand-in,
and a data file has nothing to put there.

#### What the endpoint charges: `[target.pricing]`

A plugin prices calls from its provider's own list. Pointed at an
OpenAI-compatible aggregator, a corporate gateway or a model you host, that list
is somebody else's prices, and a `CostBudget` over it measures a cost your calls
never incurred. Declare what the endpoint actually charges:

```toml
[target]
type = "provider"
provider = "openai/gpt-5.6-sol"
base_url = "https://api.aggregator.example/v1"
prompt_file = "prompt.md"

  [target.pricing]
  input_per_mtok = 1.10
  output_per_mtok = 4.40
  cache_read_per_mtok = 0.11     # optional: absent means no cached tier
  cache_write_per_mtok = 1.375   # optional
```

USD per million tokens. The declared price replaces the plugin's entry for this
model, and the run records `pricing = "declared"` beside the rates. A model you
host is four zeros, written down — a zero nobody wrote would be a budget that
cannot fail. An `http` target reads its cost out of the response and refuses the
table.

**A declared price is part of the suite's identity.** It enters `config_hash`,
because the rate is the ruler a `CostBudget` reads cost on: declaring one, or
changing one, makes the baseline comparable and no longer promotable, and the
comparison says the rules changed.

**At a named endpoint the rates are withheld** — a negotiated rate is the
customer's commercial fact — and the withholding has a limit worth stating
exactly:

> **Withholding a declared rate is a latch, not a constraint** — the value never
> prints, but the hash narrows it; a rate you cannot afford to narrow belongs in
> a Python suite, or at an unnamed endpoint.

[ADR 0022](adr/0022-the-declared-price.md) is the reasoning.

## What it cannot say

Deliberately. What a data file cannot express is what a data file should not be
able to smuggle past a review.

| | |
|---|---|
| A judge with rules of its own | it has no coordinates |
| A judge set up beyond `model`, `max_tokens`, `temperature` and `pricing` | a plugin's own parameters are an object's, not the file's |
| A target that is a function | an agent your own code calls, or anything that is your own code, and an HTTP body that must be computed |
| A custom assertion, and `from_autoevals` | a scorer is a Python object |
| `each_step` | its state and its rule are Python functions |
| Custom `pii_absent` patterns | they carry a checksum function |
| `disclosure` | see below |

Each of these fails when the suite loads, with a sentence that names the wall
and where to go — never "invalid value".

**An agent your own code calls is a target that is a function**, so it lives
in a `suite.py`: `def target(case: Case) -> Response`, beside a `Suite(...)`
written in Python, calling your agent and returning what it answered. What it
may report, the calls it made and their steps, is [the API reference's *The
target*](api.md#the-target); an agent whose client goes through
`digline.recorder.wrap()` has its calls read by the run, as
[`digline record`](record.md#steps-live) says. **An agent behind a URL stays
in a `suite.toml`**, as an `http` target whose `tool_calls_path` or
`tools_path` reports the calls it made
([above](#the-trajectory-tools_path-and-tool_calls_path)): `tools_called`,
`tool_called_with`, `subsequence`, `before` and `never` read them, and
`max_steps` errors on every case, because an HTTP target reports no steps.

**A suite that takes a parameter is a `suite.py` too.** No command passes an
argument to a suite, and a `suite.toml` has no way to write a value that comes
from an environment variable: what it runs is what the file says. The key a
provider needs is the exception, and it is read by the provider's own SDK, never
by the file. A suite that has to change with a variable reads it in Python
([`api.md`](api.md#a-parameter-reaches-a-suite-through-the-environment)).

**`disclosure` deserves its own line.** It is not settable from a data file at
all, and that is a security property rather than a limitation: what a
`Disclosure` widens is what leaves the end company's perimeter, and a data file
is the artifact most likely to be generated, templated, or copied between
customers. A suite that is data cannot widen the boundary. Widening it means
writing Python, in a repository, under review.

## Moving between the two forms

Neither form is the advanced one. They build the same objects, so the same
suite written both ways has the same assertion identities and the same
`config_hash` — which is what a stored baseline is matched on.

So a suite can be ported in either direction **without re-promoting**: rewrite
it, run it, and `compare` against the baseline you already had. If the
comparison reports the suite as changed, the two are not the same suite, and the
difference is a real one worth finding.

## When something is wrong

Every refusal names the file, the entry inside it, and the key. `digline run`
refuses before any call, on standard error, and exits `64`:

```console
$ digline run --suite suite.toml
digline: suite.toml, [[assertions]] #2: `contains` has no parameter `treshold`. Did you mean `threshold`?
```

An unknown key is always an error, never a warning and never ignored. A
silently dropped `treshold` would be a check running on its default, and for a
threshold the default a typo falls back to is the one that passes — a check
that is present, green, and never set.
