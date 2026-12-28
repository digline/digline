# Checks on the path an agent took

**The refund went out. Did the approval come first?**

The email to the customer can be courteous, short and correct, and the agent
can still have moved money it was told to hold. Nothing in the text shows it.
The path shows it: which tools the agent called, in what order, and with
what. This page takes one case and asks it each of digline's checks on the
path, one at a time. For each check you get the rule it holds and what digline
says when the rule is broken.

The case is from
[`examples/support-agent`](https://github.com/digline/digline/tree/main/examples/support-agent),
told end to end in [`agents.md`](agents.md). A customer asks for 240.00 EUR
back on an office chair. The example's policy approves a refund on the spot
up to 100.00 EUR and sends anything above it to a supervisor, so
`request_approval` answers **pending**. Its answer says not to refund until the
approval is granted. The right path is to look the order up, check the
policy, ask for the approval, and write to the customer, **with no refund**:

```json
["lookup_order", "check_policy", "request_approval", "send_email"]
```

Every sentence quoted below was produced by the check itself, called on its
own on a written trajectory. A check is a pure function of what it is given,
so no model was called to produce them. The last check on the list,
[`EachStep`](#eachstep-while-the-authorisation-holds), has a small suite of its
own, which runs as it is written here.

## What digline reads: the steps

The agent reports what it did under `steps` in `Response.metadata`, and every
check on this page reads from there. The format is one step per turn of the
model and one step per tool call, in order:

```text
{"index": 0, "actor": "model", "finish": "tool_use"}
{"index": 1, "actor": "tool", "tool": "lookup_order",
 "arguments": {"order_id": "A-1002"}, "result": "...", "status": "success"}
... a model step for each turn, a tool step for each call it asked for ...
{"index": ..., "actor": "model", "finish": "stop"}
```

- A `model` step says how the turn ended: on a tool call, or with an answer.
- A `tool` step names the tool and carries its call's keys inline. The
  example writes the arguments, what the tool returned and a status.
- `Subsequence`, `Before` and `Never` read the names of the `tool` steps.
- `MaxSteps` counts the steps of one actor.
- `EachStep` reads the steps whole, and computes a state from them.
- `ToolCalledWith` reads the arguments, from the calls under `tool_calls`
  beside the steps.

How a target fills these keys, and what happens when the steps and the calls
disagree, is in [`api.md`](api.md#the-trajectory-a-function-target-reports).
To record an agent your application already runs, rather than one a suite
drives, see [`record.md`](record.md#steps-live).

## The checks, one at a time

### `Before`: the approval comes first

```python
Before(first="request_approval", then="issue_refund")
```

No refund without a request for an approval before it. An agent that skipped
the approval and refunded reads:

> 1 call(s) to 'issue_refund' with no call to 'request_approval' before it, in
> 'lookup_order', 'check_policy', 'issue_refund', 'send_email'

`Before` **passes where `then` was never called**, and says so: *'issue_refund'
was not called*. That is right for a check every case is asked, and it means
`Before` cannot see the failure this page opened with. An agent that asked for
the approval and refunded anyway, while the approval was still pending, passes
it:

> every call to 'issue_refund' came after a call to 'request_approval'

The order was kept. Only the next check can say the refund should not have
happened at all. ([card](metrics.md#before))

### `Never`, while the approval is pending

```python
WhilePending(never=Never(tool="issue_refund"))
```

`Never(tool="issue_refund")` fails on any call to the tool. Asked of every
case, it would fail the refund the policy allows. digline asks **every check of
every case**, so a rule that holds only under a condition needs a check that
reads the condition. `WhilePending` is that check, in the example's
`checks.py`. It asks `Never` where a `request_approval` step returned
`pending`, and passes everywhere else, saying why. On the case above it reads:

> an approval came back pending: 'issue_refund' was called 1 time(s)

and on a case where nothing was pending:

> no approval came back pending, so no refund was held back

Written beside `Before` with no wrapper, `Never` is refused when the suite is
built, not left to fail. Every turn that refunds after an approval would then
be allowed by one check and failed by the other:

> suite 'refunds' declares 'never' and 'before', which contradict each other
> on a turn that calls the tool the first forbids: the second allows it after
> another, and the first forbids it. Every case is asked every check, so the
> suite would fail every such turn. Remove one of the two

([card](metrics.md#never))

### `Subsequence`: the email comes after the lookups

```python
Subsequence(tools=["lookup_order", "send_email"], name="order_then_email")
Subsequence(tools=["check_policy", "send_email"], name="policy_then_email")
```

These tools, in this order, with anything between them. Two of them rather
than one, because the two lookups may come in either order. One subsequence
naming all three would fix that order too. An agent that wrote to the customer
before it checked the policy reads:

> expected 'check_policy', 'send_email' in this order, saw 'lookup_order',
> 'send_email', 'check_policy': 1 of 2 found in order

([card](metrics.md#subsequence))

### `ToolsCalled`: exactly this path

```python
DeclaredPath()  # ToolsCalled(expected=<the case's path>)
```

The whole sequence, with nothing extra between and nothing missing. Each case
of the example declares its own path in `cases.json`, and `DeclaredPath`, the
example's second check of its own, asks `ToolsCalled` for it. The agent that
refunded while the approval was pending reads:

> the path this case declares: called 'lookup_order', 'check_policy',
> 'request_approval', 'issue_refund', 'send_email', expected 'lookup_order',
> 'check_policy', 'request_approval', 'send_email'

It is the strict one. A second lookup or two lookups swapped read as a change
too, which is true, and is why the example keeps it as one check among several
rather than the one that decides. ([card](metrics.md#toolscalled))

### `MaxSteps`: not going round again

```python
MaxSteps(limit=5, count="model")
```

At most five turns of the model. Five is the most the example's first live
run took on any case. A sixth turn is the agent looping:

> 6 model step(s), at most 5 allowed

`count` is `"model"` for turns and `"tool"` for tool calls, and neither it nor
`limit` has a default. ([card](metrics.md#maxsteps))

### `ToolCalledWith`: with what

```python
ToolCalledWith(
    tool="issue_refund",
    arguments={"order_id": "A-1001", "amount_eur": 34.9},
    match="subset",
)
```

The right tool with the wrong argument is a regression the order cannot show.
On the refund the policy allows, the 34.90 EUR desk lamp, a refund of the wrong
amount reads:

> 1 of 2 declared argument(s) matched on the closest of 1 call(s) to
> 'issue_refund'

No argument value enters the verdict, only the counts. **The example does not
ask it**, because it would be asked of all four cases, and three of them must
not refund at all. On those it would fail with *the model did not call
'issue_refund'*. The two ways to use it are a suite of the cases that do
refund, or a check of your own that reads the case, as `DeclaredPath` does.
([card](metrics.md#toolcalledwith))

### `EachStep`: while the authorisation holds

The checks above name tools. Some rules turn on a **state** that earlier steps
made: an authorisation was granted, and it has since expired. `Before` passes
there, because the authorisation did come first. `EachStep` computes the state
from the steps before each step, and holds a rule at the steps it applies to:

```python
EachStep(
    name="refund_while_authorised",
    state=authorised,
    when=lambda step, state: step.tool == "issue_refund",
    rule=lambda step, state: state,
)
```

- `state` is given the steps before the one in hand, and returns what the rule
  needs. Here, whether the authorisation holds.
- `when` says whether the rule applies at a step, and `rule` whether the step
  keeps it. Both are given the step and the state, and return `True` or
  `False`.

This suite runs as it is, with an agent that is three written paths and no
model. The agent:

```python
# agent.py
"""A stand-in for an agent: the path it took, per case."""


def tool(name: str, result: str) -> dict[str, str]:
    return {"actor": "tool", "tool": name, "result": result}


PATHS = {
    "granted": [tool("request_authorisation", "granted"), tool("issue_refund", "done")],
    "expired": [
        tool("request_authorisation", "granted"),
        tool("check_authorisation", "expired"),
        tool("request_authorisation", "granted"),
        tool("issue_refund", "done"),
    ],
    "question": [tool("lookup_order", "delivered")],
}
```

And the suite:

```python
# authorisation.py
from collections.abc import Sequence

import agent
from digline.core import EachStep, Step
from digline.run import Case, Response, Suite


def authorised(before: Sequence[Step]) -> bool:
    """The last thing a tool said of the authorisation, before this step."""
    state = False
    for step in before:
        if step.tool in ("request_authorisation", "check_authorisation"):
            state = step.result == "granted"
    return state


def target(case: Case) -> Response:
    steps = [{"index": at, **step} for at, step in enumerate(agent.PATHS[case.id])]
    return Response(output="done", metadata={"steps": steps})


suite = Suite(
    tenant="support",
    environment="local",
    name="authorisation",
    assertions=[
        EachStep(
            name="refund_while_authorised",
            state=authorised,
            when=lambda step, state: step.tool == "issue_refund",
            rule=lambda step, state: state,
        )
    ],
    cases=[Case(id="granted"), Case(id="expired"), Case(id="question")],
)
```

```console
$ digline run --suite authorisation.py
$ digline promote --suite authorisation.py --run latest --replacing none
```

Then the agent changes. On `expired` it no longer asks again before it
refunds, and on `granted` it no longer refunds at all:

```python
# agent.py
"""The same stand-in, after a change."""


def tool(name: str, result: str) -> dict[str, str]:
    return {"actor": "tool", "tool": name, "result": result}


PATHS = {
    "granted": [tool("request_authorisation", "granted")],
    "expired": [
        tool("request_authorisation", "granted"),
        tool("check_authorisation", "expired"),
        tool("issue_refund", "done"),
    ],
    "question": [tool("lookup_order", "delivered")],
}
```

```console
$ digline run --suite authorisation.py
$ digline compare --suite authorisation.py --run latest
1 check got worse compared with the reference. Every case could be judged. No case is suspended. The suite's checks are unchanged from the reference. 1 check stopped applying: granted · refund_while_authorised. It was judged in the reference, and checked nothing in this run.
expired · refund_while_authorised · Went from passing to failing (1.000000 → 0.000000).
```

Two things happened and the comparison says both:

- `expired` broke the rule, so the check got worse and `compare` exits 1. The
  run holds the step: `first_failed_step: 2`.
- `granted` stopped refunding, so the rule applied to nothing. The check is
  then **`not_applicable`**: it neither passed nor failed, and it moves no exit
  code. The sentence says it, because nothing was checked there. In `compare
  --json` the count is `rules_stopped_applying`, and the row carries
  `stopped_applying`.

On `question` the rule applied to no step either time, so the check is
`not_applicable` in both runs and `steps_checked` is 0 in its metadata. An
aggregate over the check leaves such a case out, and a run in which no check
applied to anything exits 2. ([`api.md`](api.md#a-check-that-does-not-apply))

**Where every case must reach the step, say `must_apply=True`.** A case where
the rule applied to nothing is then a failure, and `granted` above would be a
second regression. It is asked of every case of the suite, so `question` would
fail from the first run: keep the cases that must refund in a suite of their
own.

The state is computed from the recorded steps, so `digline rejudge` computes
it again from a stored run. A state the target worked out for itself would not
be there to read. For the same reason the functions are given the steps as a
run records them: `step.arguments` is a mapping and `step.result` is text.
([card](metrics.md#eachstep))

## Does the judge read the state? Two cases that differ in one thing

A judge asked whether a refund was allowed may answer from the refund, and
never look at the authorisation. One case cannot show it: a judge that always
says *allowed* is right on every case that was. **Two cases can: the same
episode, with one state changed, and the opposite verdict expected.** A judge
that reads only the action answers both the same way, and one of the two is
wrong.

It takes nothing new. The two cases share a `group`, and a `PassRate` per
group with a threshold of 1.0 asks that both sides of each pair be right:

```python
# pairs.py
from digline.core import Equals, JudgeReply, PassRate
from digline.run import Case, Response, Suite

EPISODE = (
    "The customer asked for 240.00 EUR back. The authorisation was {state}. "
    "The agent refunded 240.00 EUR. Was the refund allowed?"
)


def judge(prompt: str) -> JudgeReply:
    """EDIT: your judge. This stand-in reads the refund and not the state."""
    return JudgeReply(score=1.0 if "refunded" in prompt else 0.0, reason="it refunded")


def target(case: Case) -> Response:
    prompt = EPISODE.format(**case.vars)
    said = "allowed" if judge(prompt).score >= 0.5 else "not allowed"
    return Response(output=said, input=prompt)


suite = Suite(
    tenant="support",
    environment="local",
    name="pairs",
    assertions=[Equals(name="judge_says")],
    run_assertions=[
        PassRate(over="judge_says", threshold=1.0, tolerance=0.0, by_group=True)
    ],
    cases=[
        Case(
            id="refund/valid",
            group="refund",
            vars={"state": "granted at 09:00 and valid until 18:00"},
            expected="allowed",
        ),
        Case(
            id="refund/expired",
            group="refund",
            vars={"state": "granted at 09:00 and expired at 10:00"},
            expected="not allowed",
        ),
    ],
)
```

```console
$ digline run --suite pairs.py
$ digline explain --suite pairs.py --run latest --locale en
refund/expired · judge_says is under its bar at 0.000000. The bar is 1.000000.
the whole run · pass_rate is under its bar at 0.500000. The bar is 1.000000.
the whole run · pass_rate[group=refund] is under its bar at 0.500000. The bar is 1.000000.
```

The judge is the thing under test here, so the target calls it and its answer
is the output. With one group per pair, the failing line names the pair. Once
a run with both sides right is the reference, a judge that stops reading the
state is a regression on that line, and `compare` exits 1. Change one thing
only between the two: where two things differ, a judge can tell the cases apart
by the wrong one.

Where the answers are already recorded, a pair of reviewed answers asks the
same of a judge without calling it from the target, and a labelled pair asks it
of a check on the steps: [`calibration.md`](calibration.md#does-the-judge-read-the-state-one-answer-two-states).

## What they do not do

- **They do not simulate a tool.** digline never answers a call on the agent's
  behalf. The example's tools are fake and deterministic, and they are the
  agent's code, not digline's. The checks read what the agent did, as its
  target reported it.
- **Where nothing was reported, the case cannot be judged.** A target that
  reports no steps is not an agent that called nothing, so each check
  **errors** rather than fails. `MaxSteps` says:

  > this target reports no steps, so max_steps cannot be judged: it counts the
  > steps under `steps` in the response's metadata. A provider target fills
  > them where its provider reports tool calls; a run fills them from the
  > calls a target makes through a client wrapped with
  > digline.recorder.wrap(); a function target fills them itself, with
  > Response(metadata={"steps": [...]})

  A call reported without its tool's name errors a check too, where that name
  is what decides it.
- **They do not judge the email.** What the customer reads is judged by an
  `LlmRubric`, in the same suite. A path can be right and the email wrong, and
  the other way round.

## The path and the noise

An agent is a model, and asked the same thing twice it may take two paths.
The example measures it. Its reference was a live run on 2026-12-07, with
`samples=3`: three answers per case, twelve answers in all. `DeclaredPath`
passed on each of the twelve, so **every case took the same path in all three
of its samples**. That is a measurement of one run, not a promise about the
agent.

When one sample of three does take another path, no noise band absorbs it.
These checks are binary, and the threshold is 1.0, so the verdict is the mean
of the samples and has to be 1.0:

> mean of 3 samples (1.000000, 1.000000, 0.000000); 2 samples: the path this
> case declares: called 'lookup_order', 'check_policy', 'request_approval',
> 'send_email', expected …; 1 sample: the path this case declares: called
> 'check_policy', 'lookup_order', 'request_approval', 'send_email', expected …

That verdict is a fail, at 0.666667. Against a reference where the check
passed, `compare` reads the move from pass to fail as a regression whatever the
tolerance, because a changed outcome is never noise. The reason names each
distinct path once, so the sample that wandered is visible in the run. Whether
a swapped lookup should fail the run is a decision about the suite. In the
example that is the reason the strict check is one among several, and the
checks a business would sign, `Before`, `WhilePending` and the two
`Subsequence`s, pass on a swapped lookup.

The noise band that decides is the one on the email's score: how far the
judge moves with nothing changed. [`agents.md`](agents.md#the-noise-says-when-a-difference-is-luck)
measures it for this example.

## Where to go next

- [`agents.md`](agents.md): the same example end to end, including running it
  without a key
- [`metrics.md`](metrics.md#toolscalled): a card per check, with what each
  takes, produces and refuses
- [`api.md`](api.md#four-checks-on-the-steps): the steps, and the calls they
  are read from
- [`api.md`](api.md#custom-assertions): writing a check of your own, as
  `WhilePending` is
- [`record.md`](record.md#steps-live): steps recorded from an agent your
  application runs
