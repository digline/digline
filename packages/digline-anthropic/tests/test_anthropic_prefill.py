"""No prefill for a model that refuses one, and the 400 of one that does
said as `prefill=None`. (P-1734)

Proposed by a hand-written multi-turn agent in Python, judged on a current
Claude model: every judging call was a 400, *does not support assistant
message prefill*, because the judge put `"{"` in the model's mouth by default.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from typing import Any

import pytest

from digline_anthropic import AnthropicJudge, AnthropicTarget
from digline_anthropic.client import PrefillRefusedError
from digline_anthropic.pricing import ANTHROPIC_PRICING, NO_PREFILL


class FakeBlock:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class FakeReply:
    def __init__(self, text: str) -> None:
        self.content = [FakeBlock(text)]
        self.usage = None
        self.stop_reason = "end_turn"
        self.model = "m"


class FakeMessages:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.raises: Exception | None = None

    def create(self, **kwargs: Any) -> FakeReply:
        self.requests.append(kwargs)
        if self.raises is not None:
            raise self.raises
        # After a brace in its mouth the model writes the rest of the object.
        prefilled = kwargs["messages"][-1]["role"] == "assistant"
        whole = '{"score": 1, "reason": "fine"}'
        return FakeReply(whole[1:] if prefilled else whole)


class FakeClient:
    def __init__(self) -> None:
        self.messages = FakeMessages()


@pytest.fixture(autouse=True)
def sdk_left_as_found() -> Iterator[None]:
    """The SDK is imported here, inside each test that builds its error, and
    taken out of `sys.modules` after: two tests elsewhere hold that loading a
    suite never imports it, and read `sys.modules` to say so."""
    before = set(sys.modules)
    yield
    for name in set(sys.modules) - before:
        if name == "anthropic" or name.startswith("anthropic."):
            del sys.modules[name]


def bad_request(message: str) -> Exception:
    import anthropic
    import httpx2

    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return anthropic.BadRequestError(
        message, response=httpx2.Response(400, request=request), body=None
    )


REFUSED = (
    "Error code: 400 - This model does not support assistant message prefill. "
    "The conversation must end with a user message."
)


def roles(client: FakeClient) -> list[str]:
    return [message["role"] for message in client.messages.requests[-1]["messages"]]


def test_a_judge_on_a_model_that_refuses_sends_no_prefill() -> None:
    client = FakeClient()
    judge = AnthropicJudge(model="claude-opus-5-5", client=client)
    assert judge.prefill is None
    assert judge("p").score == 1.0
    assert roles(client) == ["user"]


def test_a_judge_on_a_model_that_takes_one_keeps_the_brace() -> None:
    client = FakeClient()
    judge = AnthropicJudge(model="claude-haiku-4-5", client=client)
    assert judge.prefill == "{"
    assert judge("p").score == 1.0
    assert roles(client) == ["user", "assistant"]


def test_a_prefill_given_by_hand_is_sent_as_asked() -> None:
    judge = AnthropicJudge(model="claude-opus-5-5", prefill="{", client=FakeClient())
    assert judge.prefill == "{"


def test_the_400_is_said_as_prefill_none() -> None:
    client = FakeClient()
    client.messages.raises = bad_request(REFUSED)
    judge = AnthropicJudge(model="claude-opus-5-5", prefill="{", client=client)
    with pytest.raises(PrefillRefusedError) as raised:
        judge("p")
    assert str(raised.value) == (
        "claude-opus-5-5 does not take an assistant prefill, and this "
        "AnthropicJudge was built with prefill='{': build it with prefill=None"
    )
    assert type(raised.value.__cause__).__name__ == "BadRequestError"


def test_the_target_says_it_too(tmp_path: Any) -> None:
    prompt = tmp_path / "p.txt"
    prompt.write_text("Say {{country}}", encoding="utf-8")
    client = FakeClient()
    client.messages.raises = bad_request(REFUSED)
    target = AnthropicTarget(
        prompt, "claude-sonnet-5-5", 16, prefill="[", client=client
    )
    with pytest.raises(PrefillRefusedError, match=r"AnthropicTarget was built with"):
        target._complete("Say Italy", None)  # pyright: ignore[reportPrivateUsage]


def test_any_other_400_passes_as_it_came() -> None:
    client = FakeClient()
    other = bad_request("Error code: 400 - max_tokens is too large")
    client.messages.raises = other
    judge = AnthropicJudge(model="claude-opus-5-5", prefill="{", client=client)
    with pytest.raises(Exception) as raised:  # noqa: PT011 - the SDK's own class
        judge("p")
    assert raised.value is other


def test_the_table_names_every_priced_model_but_haiku_4_5() -> None:
    """What `NO_PREFILL`'s comment says of the price list, held."""
    priced = set(ANTHROPIC_PRICING.per_model)
    assert priced - NO_PREFILL == {"claude-haiku-4-5", "claude-haiku-4-5-20251001"}
