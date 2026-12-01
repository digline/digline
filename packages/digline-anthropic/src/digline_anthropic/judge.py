"""The two judges, on the same SDK as the target.

`AnthropicJudge` satisfies `digline.core.Judge` and `AnthropicClaimJudge`
satisfies `ClaimJudge`. Both protocols, because they answer different questions
and `Faithfulness` needs the second one (ADR 0004 §1).

Everything that is not the provider is in `digline.targets.JudgeBase`: the
system prompt, the timing, the pricing, the lenient parsing and the validated
reply. What is here is `_complete` and a constructor.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

from digline.targets import ClaimCountJudge, Completion, JudgeBase, Pricing, ScoreJudge
from digline_anthropic.client import (
    build_client,
    completion_of,
    create_message,
    geo_multiplier,
    priced_where_served,
    refuse_temperature,
)
from digline_anthropic.pricing import ANTHROPIC_PRICING, accepts_prefill

__all__ = ["AnthropicClaimJudge", "AnthropicJudge"]

#: Enough for the object we ask for, with room for a few words of reasoning
#: before it. 1024 since 2026-11-14 (P-1686), as on Bedrock: at 400, a judge
#: that reasoned before its JSON object was cut, and the case stayed
#: unjudged. **Not enough for a model that thinks before it answers**, which
#: spends its thinking out of the same allowance: the README says so where a
#: judge is configured, and how to raise it. (#599)
DEFAULT_MAX_TOKENS = 1024

#: `"{"` in the assistant's mouth is how you get JSON out of this API — the
#: same trick `AnthropicTarget` exposes as `prefill`, applied here to the one
#: reply shape we control ourselves. The reply *is* the prefill plus the
#: completion, so it is prepended before parsing (friction 27).
JSON_PREFILL = "{"

#: The default `prefill`: the opening brace where the model takes a prefill,
#: and none where it refuses one (`pricing.NO_PREFILL`). A sentinel rather than
#: `JSON_PREFILL`, so a brace passed by hand is sent as asked.
_BY_MODEL = object()


class _AnthropicJudge(JudgeBase):
    """The client half of both judges.

    A mixin over `JudgeBase` rather than a second copy of this constructor:
    `AnthropicJudge` and `AnthropicClaimJudge` differ only in the question they
    ask and the shape they return, both of which already live in the two base
    classes. `super().__init__` here reaches `ScoreJudge`/`ClaimCountJudge` and
    through them `JudgeBase` — cooperative inheritance, which is the Python
    idiom that lets one `__init__` serve two hierarchies without either one
    knowing about the other.
    """

    provider = "anthropic"

    def __init__(
        self,
        model: str,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
        language: str | None = None,
        prefill: str | None | object = _BY_MODEL,
        pricing: Pricing = ANTHROPIC_PRICING,
        client: Any = None,
    ) -> None:
        # Kept in the signature only to be refused with its reason: see
        # `refuse_temperature`.
        refuse_temperature(type(self).__name__, temperature)
        super().__init__(
            model, max_tokens=max_tokens, pricing=pricing, language=language
        )
        #: The brace by default, and nothing on a model that refuses a prefill:
        #: there the request was a 400 on every call. (P-1734)
        self.prefill: str | None = (
            (JSON_PREFILL if accepts_prefill(model) else None)
            if prefill is _BY_MODEL
            else cast(str | None, prefill)
        )
        self._injected = client
        #: Where the call in flight was served, as a price multiplier: set by
        #: `_complete`, taken once by the price list. See `priced_where_served`.
        self._geo = 1.0
        self.pricing = priced_where_served(self.pricing, self._take_geo)

    def _take_geo(self) -> float:
        taken, self._geo = self._geo, 1.0
        return taken

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(model={self.model!r}, calls={self.calls}, "
            f"spent_usd={self.spent_usd:.6f})"
        )

    def _client(self) -> Any:
        if self._injected is None:
            self._injected = build_client()
        return self._injected

    def _complete(self, system: str, prompt: str) -> Completion:
        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        if self.prefill is not None:
            messages.append({"role": "assistant", "content": self.prefill})
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": messages,
        }

        raw = create_message(
            self._client(), request, owner=type(self).__name__, prefill=self.prefill
        )
        # As in `AnthropicTarget._complete`: read first, handed over last,
        # and only for a reply that will be priced. (ADR 0004 §8.8)
        geo = geo_multiplier(raw)
        reply = completion_of(raw)
        if reply.usage is not None and reply.unpriced is None and geo is not None:
            self._geo = geo
        if self.prefill is None:
            return reply
        # The reply *is* the prefill plus the completion, and a parser handed
        # only the tail sees invalid JSON (friction 27). `replace` rather than a
        # mutation because the record is frozen, which is what keeps it a value.
        return replace(reply, text=self.prefill + reply.text)


class AnthropicJudge(_AnthropicJudge, ScoreJudge):
    """`(prompt) -> JudgeReply`. Satisfies `digline.core.Judge`.

        judge = AnthropicJudge(model="claude-haiku-4-5")
        LlmRubric(rubric="...", judge=judge, threshold=0.8, tolerance=0.05)

    `judge.calls`, `judge.spent_usd` and `judge.latency_ms` say what judging has
    cost since the object was built. They are never reset (ADR 0004 §3).
    """


class AnthropicClaimJudge(_AnthropicJudge, ClaimCountJudge):
    """`(prompt) -> ClaimReply`. Satisfies `digline.core.ClaimJudge`.

        Faithfulness(judge=AnthropicClaimJudge(model="claude-haiku-4-5"),
                     threshold=0.9, tolerance=0.05)

    Two counts, not a fraction: the core does the division, so the arithmetic
    is in the one place that can be tested.
    """
