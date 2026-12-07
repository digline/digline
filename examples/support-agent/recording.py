"""The model's answers, recorded once and replayed after: how CI runs this with
no key.

Two clients with the one method the agent and the judge call,
`messages.create(**request)`:

- `Recording` wraps the real SDK client. Every reply is kept under the request
  that produced it and written to a file as the run goes.
- `Replaying` reads that file and hands each reply back **only for the request
  that produced it**: the same model, system prompt, tools, conversation so far
  and, for the judge, the same question about the same answer. A request that
  was not recorded raises and names what to do.

**What a replay tests, and what it does not.** The model's turns are fixed, so
nothing about the model is under test. Everything around it is: the tools run
for real on every replay and their answers have to be what the recorded model
read, because the next request carries them — change a figure in `tools.py`
and the conversation leaves the recording at that turn. The same holds for the
system prompt, the cases, the tool schemas and the judge's question.
**A replay is a refusal or a reproduction, never an answer to a question
nobody recorded**: that is the line between this and a cache, which hands back
an old answer as though it were new (ADR 0015).

A replay spends nothing, and says so: each reply comes back with its token
counts set to zero, so the run it feeds records a cost of 0 and not the cost
of the run it was recorded from. The run is also written under its own
`environment` (`suite.py`), so the document says it was a replay.

The key is the SHA-256 of the request as canonical JSON, and the same request
asked twice — five samples of one case open on the same first turn — gets its
answers back in the order they were recorded.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from anthropic.types import Message

#: The format of the file. Moves when what is keyed, or how, moves.
FORMAT = 1


def key_of(request: dict[str, Any]) -> str:
    """The request as canonical JSON, digested. Sorted keys and fixed
    separators, so two equal requests are the same bytes."""
    canonical = json.dumps(
        request, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class _Messages:
    def __init__(self, create: Any) -> None:
        self.create = create


class Recording:
    """The real client, keeping every reply. Written after each call, so a run
    stopped half way leaves what it paid for."""

    def __init__(self, client: Any, path: Path) -> None:
        self._client = client
        self._path = path
        self._calls: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.messages = _Messages(self._create)

    def _create(self, **request: Any) -> Message:
        reply: Message = self._client.messages.create(**request)
        self._calls[key_of(request)].append(reply.model_dump(mode="json"))
        self._path.write_text(
            json.dumps(
                {"format": FORMAT, "calls": self._calls}, indent=1, sort_keys=True
            )
            + "\n",
            encoding="utf-8",
        )
        return reply


class NotRecordedError(LookupError):
    """A request the recording holds no answer for."""


class Replaying:
    """The recording, answering exactly what it was asked before."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._left: dict[str, list[dict[str, Any]]] | None = None
        self.messages = _Messages(self._create)

    def _held(self) -> dict[str, list[dict[str, Any]]]:
        """Read on the first call, not when the suite loads: `report`,
        `explain` and `compare` load the suite and call no model."""
        if self._left is None:
            held = json.loads(self._path.read_text(encoding="utf-8"))
            if held.get("format") != FORMAT:
                raise NotRecordedError(
                    f"{self._path.name} is format {held.get('format')!r}, and "
                    f"this reads {FORMAT}: record it again with DIGLINE_LIVE=1"
                )
            self._left = {key: list(replies) for key, replies in held["calls"].items()}
        return self._left

    def _create(self, **request: Any) -> Message:
        key = key_of(request)
        left = self._held().get(key)
        if not left:
            said = "was never recorded" if left is None else "was asked more times"
            raise NotRecordedError(
                f"this request to the model {said} in {self._path.name} "
                f"(key {key[:12]}): the system prompt, a tool's answer, a case, "
                "a tool's description or the judge's question differs from the "
                "run it was recorded in. A replay does not answer a question "
                "nobody recorded; record again with DIGLINE_LIVE=1."
            )
        reply = dict(left.pop(0))
        # Spent nothing, so it says nothing was spent.
        reply["usage"] = {**reply["usage"], "input_tokens": 0, "output_tokens": 0}
        for counted in ("cache_creation_input_tokens", "cache_read_input_tokens"):
            if reply["usage"].get(counted) is not None:
                reply["usage"][counted] = 0
        return Message.model_validate(reply)
