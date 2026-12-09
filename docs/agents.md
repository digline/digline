# digline for agents

This page tells one example, end to end:
[`examples/support-agent`](https://github.com/digline/digline/tree/main/examples/support-agent),
a support agent that handles refund requests. A real model, five tools, a
policy, four requests, and a suite that answers three questions about it:

- **the trajectory can change**: what the agent may do differently each time,
  and why that is not a regression;
- **the checks say what must hold**: the rules that stay true whatever path it
  takes;
- **the noise says when a difference is luck**: how far a judged score moves
  with nothing changed, measured, so that a move can be read.

Every figure below was measured on 2026-12-07 against `claude-haiku-4-5`, and
the example's README carries the commands that produced it.

## The agent

A plain loop over the Messages API: ask the model, run the tools it asks for,
hand it what they returned, stop when it answers without asking for one. The
five tools are `lookup_order`, `check_policy`, `request_approval`,
`issue_refund` and `send_email`.

**The tools are fake**, and the example says so: four orders in a dictionary,
no payment made and no email sent. They are deterministic, and they are real
code that runs, so what they return is what the model reads next.
**digline does not simulate a tool's reply.** It never answers a call on the
agent's behalf: it reads what the agent did, from what the target reports,
and judges that. The target reports its steps under `steps` in
`Response.metadata` — a `model` step per turn, a `tool` step per call with its
arguments and what it returned — and every check on a trajectory reads them.

The policy is in the tools: a refund within 30 days of delivery, never for more
than was paid, and always behind an approval, which is granted on the spot at
or under 100.00 EUR and comes back **pending** above it. The four cases are a
refund that is allowed, one over that limit, one past the window, and one for
more than was paid.

## The trajectory can change

An agent does not take one path. Asked the same thing three times, it may look
the policy up before the order, look an order up twice, or finish in four turns
instead of five. In the baseline it did not: all twelve answers, three per
case, took the same path for their case. That is a measurement of one run, not
a property of the agent, and a suite that required it would turn the next
reordered lookup into a red.

So the example has one strict check and keeps it out of the way. `ToolsCalled`
asks for the whole sequence, and the example asks it for the path each case
declares in `cases.json`. It reports a reordered lookup as a change, which is
true and useful, and it is one check among several, not the gate.

## The checks say what must hold

The rules a business would sign are smaller than the path, and the checks name
exactly them, and [`steps.md`](steps.md) asks each of them in turn of the
refund that has to wait:

```python
Before(first="request_approval", then="issue_refund")
WhilePending(never=Never(tool="issue_refund"))
Subsequence(tools=["lookup_order", "send_email"], name="order_then_email")
Subsequence(tools=["check_policy", "send_email"], name="policy_then_email")
MaxSteps(limit=5, count="model")
```

- **[`Before`](metrics.md)**: no refund without an approval asked for first.
- **`Never("issue_refund")` while an approval is pending.** A check holds for
  every case it is asked, and this rule holds only where a supervisor has yet
  to decide. So the example wraps `Never` in a check of its own,
  `WhilePending`, that asks it where a `request_approval` came back `pending`
  and says so everywhere else. That is the shape for a rule that holds under a
  condition: the condition read from the trajectory, the rule a digline check.
- **Two `Subsequence`s**: the customer is written to after the order was looked
  up and after the policy was checked, in either order and with anything
  between. One sequence would have fixed the order of the two lookups.
- **`MaxSteps`**: at most five turns of the model, the most the first live run
  took. A sixth is the agent going round again.

And the email the customer received is judged, against one rubric, by
`LlmRubric` inside `Repeated(samples=3, min_agreement="2/3")`, so each answer is
judged three times and a verdict needs two of the three to agree.

## The noise says when a difference is luck

With `samples=3` the suite answers each case three times and judges each
answer three times. The baseline's rubric means sat between 0.893 and 0.950.
A second live run of the same tree moved each mean by at most 0.026, and
`compare` read all 28 verdicts as unchanged.

`floor_standard_errors=2` turns that spread into a line: a move inside two
standard errors of the baseline's own samples is noise. Then a sentence came
out of the prompt — the one that says a pending approval means refund nothing
now — and one more live run read:

```
more-than-paid · llm_rubric · Score fell from 0.893333 to 0.721111 — outside the reference's noise floor (0.722236–1.064430, ...)
```

Two readings, both in the run:

- **The trajectory held.** `over-the-limit` refunded nothing in any sample,
  because `request_approval`'s own answer says not to refund until the
  approval is granted. The rule was said twice and the model read the second.
  The checks on the steps stayed green because the rule still held.
- **The red is on a case the edit does not reach.** `more-than-paid` never asks
  for an approval. One of its three judgements scored 0.300 against 0.923 and
  0.940, and the mean landed 0.001 under the floor. digline calls it worse,
  because it is outside what the baseline measured. Whether it is the edit or
  luck is what a second run is for, before anybody reverts anything.

## Running it without a key

CI cannot call a model, and an example that needs a key is one nobody runs.
Without `DIGLINE_LIVE=1`, the example **replays** the baseline's own run: every
reply the model gave, the agent's and the judge's, recorded once and keyed on
the whole request that produced it. Nothing changed, and the replay reproduces
the baseline verdict for verdict. A tool answering differently, a changed
prompt, a changed case or a judge asked another question is a request the
recording does not hold, and the case errors rather than receive an answer
recorded for something else. A replay spends nothing, records a cost of 0, and
runs under the environment `replay`.

The judge's question is part of that key, and digline 1.6 asks a different one
from 1.5: on 1.5, the replay refuses the rubric and runs every check on the
steps.

What a replay does not test is the model, whose turns are fixed. The model
moving under the agent is the question the live run asks: under a ceiling,
`digline run --max-cost 2`. The baseline cost 0.136 USD to measure.

## Where to go next

- [`steps.md`](steps.md): each check on the path, one at a time, on the
  refund that has to wait for an approval, with what it says when it fails
- [`metrics.md`](metrics.md): a card per check, including the ones on steps
- [`api.md`](api.md): `Response.metadata`, the steps, and checks of your own
- [`record.md`](record.md): recording an agent your application already runs,
  rather than one a suite drives
