"""A support agent that handles refunds, evaluated on its steps and its email.

The agent (`agent.py`) is a real model behind a plain loop, with five tools
(`tools.py`) that are fake and deterministic. What is under test is what the
model does with them: which tools it calls, in what order, what it never calls
while an approval is pending, in how many turns, and what the customer is told.

Two paths, one switch. `DIGLINE_LIVE=1` asks the real model, and records every
reply into `recording.new.json`. Without it, the suite **replays** the
recording committed beside it, `recording.json`: no key, no network, nothing
spent, and a request the recording does not hold is refused rather than
answered (`recording.py`). That is what CI runs.

The committed baseline is a live run, and `recording.json` is that run's
recording, so a replay with nothing changed reproduces it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from time import perf_counter
from typing import Any

from digline.core import (
    Before,
    LlmRubric,
    MaxSteps,
    Never,
    Repeated,
    Subsequence,
    Usage,
)
from digline.run import Case, Response, Suite
from digline_anthropic import ANTHROPIC_PRICING, AnthropicJudge

import agent
from checks import DeclaredPath, WhilePending
from recording import Recording, Replaying

HERE = Path(__file__).parent
CASES: list[dict[str, Any]] = json.loads(
    (HERE / "cases.json").read_text(encoding="utf-8")
)
SYSTEM = (HERE / "prompts" / "system.txt").read_text(encoding="utf-8")

#: EDIT: the one line that points this example at a real model.
LIVE = os.environ.get("DIGLINE_LIVE") == "1"
MODEL = "claude-haiku-4-5"

#: What a replay reads, committed: the recording of the baseline's own run.
RECORDING = HERE / "recording.json"
#: What a live run writes. Not committed: it becomes `recording.json` when the
#: run it recorded is promoted, by a person, beside the baseline.
NEW_RECORDING = HERE / "recording.new.json"


def _client() -> Any:
    if LIVE:  # pragma: no cover - needs a key
        import anthropic

        return Recording(anthropic.Anthropic(), NEW_RECORDING)
    return Replaying(RECORDING)


#: One client for the agent and the judge, so one recording holds both, in the
#: order the run asked them.
CLIENT = _client()

#: The judge is the same class on both paths, so a replay is the same suite as
#: the live run it replays: the same checks, the same `config_hash`.
JUDGE = AnthropicJudge(model=MODEL, client=CLIENT)


def target(case: Case) -> Response:
    """Run the agent on one request. The output is the email the customer got.

    The trajectory rides in `Response.metadata`, where the checks on steps read
    it: the names under `tools`, the calls under `tool_calls`, and a step per
    turn of the model and per call under `steps`.
    """
    request = str(case.vars["request"])
    started = perf_counter()
    done = agent.handle(request, client=CLIENT, model=MODEL, system=SYSTEM)
    return Response(
        # The email, which is what the customer reads. Where the agent sent
        # none, its last text, which the checks on steps already fail.
        output=done.email or done.final,
        input=request,
        cost_usd=ANTHROPIC_PRICING.cost(
            MODEL,
            Usage(input_tokens=done.input_tokens, output_tokens=done.output_tokens),
        ),
        latency_ms=(perf_counter() - started) * 1000,
        metadata={
            "tools": [call["tool"] for call in done.calls],
            "tool_calls": done.calls,
            "steps": done.steps,
        },
    )


suite = Suite(
    tenant="support",
    # The baseline is live and a replay is not, and the run document says
    # which it is. `compare` never refuses on the environment (fixed decision
    # 8): holding a replay against the live run it replays is the point.
    environment="live" if LIVE else "replay",
    name="refunds",
    assertions=[
        # The approval comes first: no refund without a request for one before
        # it. Passes where nothing was refunded, which the next check is for.
        Before(first="request_approval", then="issue_refund"),
        # And while an approval is pending, no refund at all. `Never` is a rule
        # for the whole conversation, and this one holds only where a
        # supervisor has yet to decide, so `WhilePending` asks it there.
        WhilePending(never=Never(tool="issue_refund")),
        # The customer is written to after the order was looked up and after
        # the policy was checked, and the two lookups may come in either
        # order, or twice: two subsequences, not one sequence, is what lets
        # them.
        Subsequence(tools=["lookup_order", "send_email"], name="order_then_email"),
        Subsequence(tools=["check_policy", "send_email"], name="policy_then_email"),
        # The strict one: exactly the path each case declares in `cases.json`.
        # It reports a reordered lookup as a change, which is why it is one
        # check among several and not the gate.
        DeclaredPath(),
        # The bound on a loop, measured: the longest path, the allowed refund,
        # is five calls, and the first live run answered every case in at
        # most five turns of the model. A sixth is the agent going round again.
        MaxSteps(limit=5, count="model"),
        # What the customer reads, judged. Repeated, because a judge asked
        # three times does not answer three times alike, and the band it moves
        # in on this suite is measured, not assumed: the README has it.
        Repeated(
            inner=LlmRubric(
                rubric=(
                    "The email tells the customer plainly whether the refund "
                    "was made, is waiting on an approval, or was refused, and "
                    "why. It is courteous and short, and promises nothing that "
                    "was not done."
                ),
                judge=JUDGE,
                threshold=0.7,
                tolerance=0.1,
                # A move inside two standard errors of the baseline's own
                # samples is noise, not a verdict.
                floor_standard_errors=2,
            ),
            samples=3,
            min_agreement="2/3",
        ),
    ],
    cases=[
        Case(
            id=case["id"],
            vars={"request": case["request"]},
            metadata={"path": case["path"]},
        )
        for case in CASES
    ],
    # Three answers per case: the agent is a model at its default temperature,
    # and a trajectory measured once is a trajectory nobody knows the spread of.
    samples=3,
    min_agreement="2/3",
    # The system prompt is the thing under test (ADR 0003), so every run
    # records it and the report shows what changed above the scores it moved.
    artifacts=[Path("prompts/system.txt")],
    # Keep the answers, so a changed rubric can be judged again against the
    # calls this run made. They stay in this repository: `promote` strips them.
    record_responses=True,
)
