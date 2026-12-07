"""The agent under test: a support desk that handles a refund request.

A plain loop over the Messages API, with no framework: ask the model, run the
tools it asks for, hand it what they returned, and stop when it answers without
asking for one. One function is the whole agent, which is the point — what is
under test is what the model does with five tools and a policy, not the loop.

What it returns is what the suite reads: the email the customer received, the
calls in order with what each returned, and the steps — a `model` step per turn
and a `tool` step per call — under the names digline's checks on a trajectory
read (ADR 0060 §2).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import tools

#: A hard stop, so a model that loops cannot spend without end. Above the
#: `MaxSteps` the suite declares, so the check sees a loop before this cuts it.
MAX_TURNS = 10

#: Enough for an email; the replies here are a few hundred tokens.
MAX_TOKENS = 1024


@dataclass
class Conversation:
    """One request, handled."""

    #: The body of the last email the agent sent; empty where it sent none.
    email: str
    #: The model's last text, which nobody but the operator reads.
    final: str
    calls: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    steps: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    input_tokens: int = 0
    output_tokens: int = 0


def handle(request: str, *, client: Any, model: str, system: str) -> Conversation:
    """Run the agent on one customer's request, to its end or to `MAX_TURNS`."""
    messages: list[dict[str, Any]] = [{"role": "user", "content": request}]
    done = Conversation(email="", final="")
    for _ in range(MAX_TURNS):
        reply = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=system,
            tools=tools.SCHEMAS,
            messages=messages,
        )
        done.input_tokens += reply.usage.input_tokens
        done.output_tokens += reply.usage.output_tokens
        # Plain dicts, not the SDK's objects: they go back into the next
        # request, and a recording is keyed on that request as JSON.
        content = [
            block.model_dump(mode="json", exclude_none=True) for block in reply.content
        ]
        messages.append({"role": "assistant", "content": content})
        uses = [block for block in content if block["type"] == "tool_use"]
        done.steps.append(
            {
                "index": len(done.steps),
                "actor": "model",
                "finish": "tool_use" if uses else "stop",
            }
        )
        if not uses:
            done.final = "".join(
                block["text"] for block in content if block["type"] == "text"
            )
            break
        results: list[dict[str, Any]] = []
        for use in uses:
            said, status = tools.call(use["name"], use["input"])
            call = {
                "tool": use["name"],
                "arguments": use["input"],
                "result": said,
                "status": status,
            }
            done.calls.append(call)
            done.steps.append({"index": len(done.steps), "actor": "tool", **call})
            if use["name"] == "send_email" and status == "success":
                done.email = str(use["input"].get("body", ""))
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": use["id"],
                    "content": said,
                    **({"is_error": True} if status == "error" else {}),
                }
            )
        messages.append({"role": "user", "content": results})
    return done
