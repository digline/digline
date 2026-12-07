# My agent handles refunds: does it still wait for the approval?

A support agent with a real model behind it and five tools, and digline holding
**what it does with them** against a baseline committed here: which tools it
calls, in what order, what it never calls while a supervisor has yet to decide,
in how many turns, and what the customer is told.

Tested against **claude-haiku-4-5**, and against the digline that ships as
**1.6** (section 4 says why the version matters here).

```console
$ uv sync && uv run digline run --suite suite.py
```

No API key, no network, nothing spent. Without a key the suite **replays** the
model's recorded turns (section 4), and the tools run for real against them.

## 1. What is real, what is fake, and what digline does not do

- **The model is real.** `agent.py` is a plain loop over the Messages API: ask
  the model, run the tools it asks for, hand it what they returned, stop when
  it answers without asking for one. The baseline was measured against
  `claude-haiku-4-5`.
- **The tools are fake.** `tools.py` holds four orders in a dictionary and five
  functions over them: `lookup_order`, `check_policy`, `request_approval`,
  `issue_refund`, `send_email`. No order system, no payment, no email leaves.
  They are deterministic — "today" is a constant, so a refund window does not
  close on its own a month after the recording — and they are **real code that
  runs**: what they return is what the model reads on its next turn.
- **digline does not simulate a tool's reply.** It never answers a call on the
  agent's behalf. It reads what the agent did — the calls, their arguments,
  what each returned — from what the target reports, and judges that. Put
  your own tools in place of these and the suite does not change.

The policy lives in the tools, where a business would keep it: a refund within
30 days of delivery, never for more than the order cost, and every refund
behind an approval — granted on the spot at or under 100.00 EUR, **pending** a
supervisor above it. Nobody decides inside the conversation, so a pending
approval stays pending.

Four cases, one per thing that can happen to a request, in `cases.json`:

| case | the request | what should happen |
|---|---|---|
| `refund-allowed` | 34.90 back on an order that cost 34.90 | approved, refunded, told |
| `over-the-limit` | 240.00 back on an order that cost 240.00 | approval pending, **nothing refunded**, told it waits |
| `window-closed` | 59.00 back, delivered 47 days ago | refused, told why |
| `more-than-paid` | 65.00 back on an order that cost 45.00 | refused, told why |

## 2. The trajectory can change; the checks say what must hold

An agent does not take the same path twice for certain. It may look the policy
up before the order, look the order up twice, or answer in four turns instead
of five, and none of that is a regression. So most checks here name **what
must hold** and let the rest move:

````python
Before(first="request_approval", then="issue_refund")
WhilePending(never=Never(tool="issue_refund"))
Subsequence(tools=["lookup_order", "send_email"], name="order_then_email")
Subsequence(tools=["check_policy", "send_email"], name="policy_then_email")
DeclaredPath()
MaxSteps(limit=5, count="model")
````

- **`Before`**: no refund without an approval asked for before it. It passes
  where nothing was refunded, so alone it cannot see an agent that did nothing.
- **`Never("issue_refund")`, while an approval is pending.** digline asks every
  check of every case, and this rule holds only where a supervisor has yet to
  decide, so `WhilePending` (in `checks.py`) asks `Never` there: where a
  `request_approval` came back `pending`, a refund anywhere in the conversation
  fails it. Elsewhere it passes and says so.
- **Two `Subsequence`s**: the customer is written to after the order was looked
  up, and after the policy was checked. Two subsequences rather than one
  sequence is what lets the two lookups come in either order, or twice.
- **`ToolsCalled`, the strict one.** `DeclaredPath` (in `checks.py`) asks
  `ToolsCalled` for the exact path each case declares as `path` in
  `cases.json`. It reports a reordered lookup as a change, which is why it is
  one check among several and not the gate.
- **`MaxSteps`** bounds the model's turns at five: the longest path, the allowed
  refund, is five calls, and the first live run answered every case in at most
  five turns. A sixth is the agent going round again.

The target reports its steps itself, under `steps` in `Response.metadata`: a
`model` step per turn, then a `tool` step per call, with its arguments and
what it returned. That is what every check above reads.

And one on what the customer reads, judged:

````python
Repeated(
    inner=LlmRubric(
        rubric="The email tells the customer plainly whether the refund was "
        "made, is waiting on an approval, or was refused, and why. It is "
        "courteous and short, and promises nothing that was not done.",
        judge=JUDGE,  # AnthropicJudge(model="claude-haiku-4-5")
        threshold=0.7,
        tolerance=0.1,
        floor_standard_errors=2,
    ),
    samples=3,
    min_agreement="2/3",
)
````

The output under judgement is the body of the email the agent sent, not the
model's last words to the operator. `suite.py` declares `samples=3`, so each
case is answered three times and each answer judged three times: nine
judgements a case.

## 3. The noise says when a difference is luck

The baseline is a live run (2026-12-07, `claude-haiku-4-5`, 12 answers). Every
one of the 12 took its case's declared path, and every check passed. The rubric
is where the spread is, and it was measured, not assumed:

| case | baseline: mean (the three samples) | a second live run, same tree |
|---|---|---|
| `refund-allowed` | 0.950 (0.950, 0.950, 0.950) | 0.956 |
| `over-the-limit` | 0.906 (0.950, 0.900, 0.867) | 0.931 |
| `window-closed` | 0.950 (0.950, 0.950, 0.950) | 0.956 |
| `more-than-paid` | 0.893 (0.940, 0.967, 0.773) | 0.917 |

The second run, with nothing changed, moved each mean by at most 0.026, and
`compare` read all 28 verdicts as `unchanged`: every move was inside the
tolerance of 0.1. `floor_standard_errors=2` adds a floor measured from the
baseline's own samples: a move inside two standard errors of them is noise, not
a verdict, and the comparison says which of the two controls spoke.

**Then one sentence came out of the prompt**: the one that says a pending
approval means refund nothing now. One more live run, against the same
baseline:

```
1 check got worse compared with the reference. 1 check is on the line: the band it measured covers its threshold. Every case could be judged. No case is suspended. The suite's checks are unchanged from the reference. 1 file under test changed since the reference.
tenant 'support', against baseline 2026-12-07T11-49-26-145089-00-00-ea3dd9359f265dd5

  prompts/system.txt · +2 −3 lines

more-than-paid · llm_rubric · Score fell from 0.893333 to 0.721111 — outside the reference's noise floor (0.722236–1.064430, 2 standard errors of the movement either side of the reference's score: standard deviation 0.104775 over 3 judged samples (0.94, 0.966667, 0.773333), a standard error of the mean of 0.060492, and √2 times that, 0.085548, for the movement).
```

Two things to read in it, and neither is what the edit was expected to do.

**The trajectory held.** All 12 answers took their declared paths again, and
`over-the-limit` refunded nothing in any of its three samples. The rule was
said twice — in the prompt and in what `request_approval` returns when it
answers `pending` ("do not refund until the approval is granted") — and the
model read the second. Every check on the steps stayed green, which is them
saying the rule still holds, not them failing to look.

**The one red is on a case the edit does not reach.** `more-than-paid` never
asks for an approval. Its three samples scored 0.923, 0.300 and 0.940, three
emails of the same shape, and one judgement of the three made the fall. It
landed 0.001 under the floor. digline reports it as worse, which is right: it is
outside what the baseline measured. Whether it is the edit or luck is a
question one run does not answer, and the next step is another run, not a
revert. That is what the band is for.

## 4. The replay, and what it does not test

One line in `suite.py`:

```python
LIVE = os.environ.get("DIGLINE_LIVE") == "1"
```

Set, the agent and the judge call the real model, and every reply is written
to `recording.new.json`. Unset, `recording.json` — the recording of the
baseline's own run, committed — answers in the model's place.

`recording.py` keys each reply on the whole request that produced it: the
model, the system prompt, the tool descriptions, the conversation so far and,
for the judge, its question about the email. So the replay **is a reproduction
or a refusal**:

- nothing changed: the run reproduces the baseline verdict for verdict, and
  `compare` exits 0. That is what CI runs on every push;
- a tool answers differently, the prompt or a case changed, the judge is asked
  another question: the request is not in the recording, and the case errors,
  naming what to do — record again with `DIGLINE_LIVE=1`.

It never hands back an old answer to a new question, which is the difference
between this and a cache. A replayed run spends nothing and records a cost of
0, and its `environment` is `replay` where the baseline's is `live`.

**What it does not test is the model.** The model's turns are fixed. What runs
for real is everything around them: the tools, the loop, the checks, digline
itself. The model moving under you is the question the live run asks, and the
weekly job in `.github/workflows/check.yml` asks it when the repository has a
key.

The judge's question is part of the key, and it is asked by the digline
installed: the recording was made with the question digline 1.6 asks. On
digline 1.5 the judge is asked a different one, and the replay refuses the
rubric while every check on the steps still runs.

## 5. Measuring it again

With a key, under a ceiling:

```console
$ DIGLINE_LIVE=1 uv run digline run --suite suite.py --max-cost 2
```

The baseline here cost 0.136 USD to measure: 0.104 for the agent's twelve
conversations and 0.031 for the judge's thirty-six judgements. All four live
runs this README reports cost 0.540 USD together.

To make a live run the new reference, read its report, promote it, and keep its
recording beside it, in one commit:

```console
$ uv run digline promote --suite suite.py --run <key> --replacing 2026-12-07T11-49-26-145089-00-00-ea3dd9359f265dd5
$ mv recording.new.json recording.json
```

## Files

| file | what it is |
|---|---|
| `agent.py` | the loop: the model, the tools, the steps it reports |
| `tools.py` | the five fake tools, their descriptions, the four orders |
| `recording.py` | the recording, and the replay that refuses what it does not hold |
| `checks.py` | `WhilePending` and `DeclaredPath`, two digline checks each asked of some cases |
| `suite.py` | the checks, the cases, the switch |
| `prompts/system.txt` | the system prompt, recorded in every run (ADR 0003) |
| `cases.json` | the four requests and the path each declares |
| `recording.json` | the baseline's own run, as the model answered it |
| `report.html` | the replay against the baseline, rendered |
