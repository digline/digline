"""`AnthropicTarget`, with the SDK replaced by a stand-in.

No `anthropic` import and no socket: the client is injected, so what is checked
is the one method the plugin actually writes — the request it builds and the
tokens it reads back. The live test at the bottom is the only one that spends
money, and it does not run unless a key is in the environment.
"""

from __future__ import annotations

import importlib.util
import os
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import pytest

from digline.run import Case
from digline.targets import ModelPrice, Pricing, Usage
from digline_anthropic import ANTHROPIC_PRICING, PRICES_READ_ON, AnthropicTarget
from digline_anthropic.client import GEO_MULTIPLIERS, tool_calls_of, tools_of
from digline_anthropic.client import usage_of as read_usage


@dataclass
class FakeBlock:
    text: str
    type: str = "text"
    #: Every real `tool_use` block carries one. Here so the fake keeps the
    #: shape the code reads rather than the subset an older test needed.
    name: str | None = ""
    #: A `tool_use` or `server_tool_use` block's own id, and what the model sent.
    id: str = ""
    input: dict[str, object] | None = None
    #: A `*_tool_result` block's link back to the call, and its content: a
    #: typed error, or the payload.
    tool_use_id: str = ""
    content: object = None


@dataclass
class FakeUsage:
    """Shaped from the real reply, checked against it on 2026-08-27.

    `cache_creation_input_tokens` is here because the live probe found it and
    found that it is *not* part of `input_tokens`: a call that wrote a
    9202-token cache reported `input_tokens=10`. The fake had been missing it,
    and so had the code. (friction 25)
    """

    input_tokens: int = 1200
    output_tokens: int = 300
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    #: `None` is the shape an SDK too old to carry the container gives, and the
    #: shape a reply without the split gives. The fake keeps them the same on
    #: purpose: the plugin cannot tell them apart and must not pretend to.
    output_tokens_details: object | None = None
    #: `anthropic.types.CacheCreation`, the split of the writes by duration.
    #: `None` is a reply without it, which is what an older SDK gives.
    cache_creation: object | None = None
    #: Where inference ran: `"global"` or `"us"`, or `None` where the reply does
    #: not say. `anthropic.types.Usage` types it `Optional[str]` (1.8.0). (#392)
    inference_geo: str | None = None


@dataclass
class FakeCacheCreation:
    """`anthropic.types.CacheCreation`, read off the SDK the workspace pins."""

    ephemeral_5m_input_tokens: int = 0
    ephemeral_1h_input_tokens: int = 0


@dataclass
class FakeThinking:
    """`anthropic.types.OutputTokensDetails`, which has exactly this one field."""

    thinking_tokens: int


@dataclass
class FakeReply:
    content: list[FakeBlock]
    usage: FakeUsage = field(default_factory=FakeUsage)
    #: What the API says ended the turn, and what it says answered. Both are
    #: always present on a real reply, and the second is the point of ADR 0005
    #: §9: the request carried an alias, the reply carries what it resolved to.
    stop_reason: str | None = "end_turn"
    model: str = "claude-fake-1-20260101"


class FakeMessages:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.reply = FakeReply(content=[FakeBlock("Rome.")])

    def create(self, **kwargs: Any) -> FakeReply:
        self.requests.append(kwargs)
        return self.reply


class FakeClient:
    def __init__(self) -> None:
        self.messages = FakeMessages()


@pytest.fixture
def prompt(tmp_path: Path) -> Path:
    path = tmp_path / "answer.md"
    path.write_text("What is the capital of {country}?\n", encoding="utf-8")
    return path


def usage_of(reply: Any) -> Usage:
    """`usage_of` on a reply whose counts are all there, where `None` would be
    the test's own mistake."""
    usage = read_usage(reply)
    assert usage is not None, "the counts this test reads were not read"
    return usage


def a_target(prompt: Path, **kwargs: Any) -> tuple[AnthropicTarget, FakeClient]:
    client = FakeClient()
    target = AnthropicTarget(prompt, "claude-sonnet-5", 1024, client=client, **kwargs)
    return target, client


def test_the_request_carries_what_was_declared_and_nothing_else(prompt: Path) -> None:
    target, client = a_target(prompt)
    target(Case(id="it", vars={"country": "Italy"}))

    (request,) = client.messages.requests
    assert request["model"] == "claude-sonnet-5"
    assert request["max_tokens"] == 1024
    assert request["messages"] == [
        {"role": "user", "content": "What is the capital of Italy?\n"}
    ]
    # Absent rather than None: an unset option is not an option set to nothing.
    assert "system" not in request


def test_an_unset_temperature_is_not_sent(prompt: Path) -> None:
    target, client = a_target(prompt)
    target(Case(id="it", vars={"country": "Italy"}))
    assert "temperature" not in client.messages.requests[0]


@pytest.mark.parametrize("temperature", [0.0, 0.2, 1.0])
def test_a_temperature_is_refused_with_its_reason(
    prompt: Path, temperature: float
) -> None:
    """Anthropic's API version 2026-10-21 answers a request carrying
    `temperature` with a 400, even at its default, and the SDK has had no such
    argument since 1.0.0. Passed on, it raised `TypeError` from inside the SDK
    at the first call; dropped, it would be a setting the user wrote that
    reaches nothing. So it is refused where it is written, with the reason."""
    with pytest.raises(ValueError, match="temperature") as refused:
        a_target(prompt, temperature=temperature)
    assert "1.0.0" in str(refused.value)
    assert "2026-10-21" in str(refused.value)


def test_the_config_is_what_was_sent_and_nothing_else(prompt: Path) -> None:
    """What the run records about the system that answered (ADR 0005 §1).

    No `top_p`, no `top_k`, no `seed`, no `base_url`: this target sends none of
    them, and a configuration naming a parameter nobody passed would be a record
    of a run that did not happen.
    """
    target, _client = a_target(prompt)
    assert dict(target.config) == {
        "provider": "anthropic",
        "model": "claude-sonnet-5",
        "max_tokens": 1024,
    }


def test_an_unset_temperature_is_absent_from_the_config_too(prompt: Path) -> None:
    """Absent rather than `None`, exactly as in the request above: the record
    says what was sent, so the day a suite starts pinning a temperature the
    comparison reports it as `new` instead of as a value that was always there."""
    target, _client = a_target(prompt)
    assert "temperature" not in target.config


def test_a_system_file_is_rendered_sent_and_recorded(
    tmp_path: Path, prompt: Path
) -> None:
    system = tmp_path / "system.md"
    system.write_text("Answer for {country} in one line.", encoding="utf-8")
    target, client = a_target(prompt, system_file=system)

    target(Case(id="it", vars={"country": "Italy"}))
    assert client.messages.requests[0]["system"] == "Answer for Italy in one line."
    # And it is under test, so it is in the run: the system prompt is the part
    # that moves most.
    assert set(target.artifacts()) == {prompt, system}


def test_the_reply_becomes_a_priced_response(prompt: Path) -> None:
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("Rome"), FakeBlock(", in Italy.")],
        usage=FakeUsage(input_tokens=1_000_000, output_tokens=0),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))

    assert response.output == "Rome, in Italy."
    assert response.cost_usd == pytest.approx(2.0)  # Sonnet 5, $2 per MTok in
    assert response.metadata["model"] == "claude-sonnet-5"


def test_blocks_that_are_not_text_are_skipped(prompt: Path) -> None:
    """A tool-use block has no `.text`, and joining it in would put a repr in
    the output the assertions read."""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("said", "text"), FakeBlock("", "tool_use", name="lookup")]
    )
    assert target(Case(id="it", vars={"country": "Italy"})).output == "said"


def test_cached_reads_are_counted_and_priced(prompt: Path) -> None:
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=0, output_tokens=0, cache_read_input_tokens=1_000_000
        ),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.cost_usd == pytest.approx(0.20)  # Sonnet 5, $0.20 per MTok read
    assert response.metadata["cache_read_tokens"] == 1_000_000


def test_a_five_minute_write_is_priced_at_the_five_minute_rate(prompt: Path) -> None:
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=0,
            output_tokens=0,
            cache_creation_input_tokens=1_000_000,
            cache_creation=FakeCacheCreation(ephemeral_5m_input_tokens=1_000_000),
        ),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.cost_usd == pytest.approx(2.50)  # Sonnet 5, $2.50 per MTok


def test_a_one_hour_write_is_counted_and_not_priced_low(prompt: Path) -> None:
    """Before #368 these tokens were priced at the 5-minute rate, 1.25x the
    input, when Anthropic bills them at 2x: 37.5% under on every one of them,
    which a `CostBudget` reads as good news. #368 refused the reply; it is now
    an unpriced call, its counts read and its cost not. (ADR 0004 §8.4)"""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=10,
            output_tokens=10,
            cache_creation_input_tokens=1500,
            cache_creation=FakeCacheCreation(
                ephemeral_5m_input_tokens=500, ephemeral_1h_input_tokens=1000
            ),
        ),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.cost_usd is None
    assert response.usage is not None
    assert response.usage.cache_write_tokens == 1500
    message = response.unpriced
    assert message is not None
    assert "wrote 1000 tokens to the 1-hour cache" in message
    assert "claude-fake-1-20260101" in message
    assert "#368" in message


# --------------------------------------------------------------------------- #
# Where inference ran (#392)
# --------------------------------------------------------------------------- #

#: One million of each category on Sonnet 5: $2 in, $10 out, $0.20 read, $2.50
#: written, so $14.70 at the global rate.
EVERY_CATEGORY = {
    "input_tokens": 1_000_000,
    "output_tokens": 1_000_000,
    "cache_read_input_tokens": 1_000_000,
    "cache_creation_input_tokens": 1_000_000,
}


@pytest.mark.parametrize(
    ("geo", "cost"),
    [
        pytest.param(None, 14.70, id="not-reported"),
        pytest.param("global", 14.70, id="global"),
        pytest.param("us", 16.17, id="us"),
    ],
)
def test_a_us_only_reply_costs_1_1x_on_every_category(
    prompt: Path, geo: str | None, cost: float
) -> None:
    """Before #392 a US-only reply was priced at the global rate, 10% under on
    every token, which a `CostBudget` reads as good news. Every category moves,
    as the pricing page says: input, output, cache reads and cache writes."""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(**EVERY_CATEGORY, inference_geo=geo),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.cost_usd == pytest.approx(cost)


def test_the_tokens_are_not_multiplied_only_the_cost(prompt: Path) -> None:
    """The counts are what the provider reported, and stay so: the multiplier is
    a price, not a token count."""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(input_tokens=1000, output_tokens=10, inference_geo="us"),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.usage is not None
    assert (response.usage.input_tokens, response.usage.output_tokens) == (1000, 10)


def test_a_call_never_inherits_the_last_calls_geography(prompt: Path) -> None:
    """The multiplier is handed from `_complete` to `__call__` on the instance,
    which is correct only if it never outlives its call."""
    target, client = a_target(prompt)
    case = Case(id="it", vars={"country": "Italy"})
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(input_tokens=1_000_000, output_tokens=0, inference_geo="us"),
    )
    assert target(case).cost_usd == pytest.approx(2.20)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(input_tokens=1_000_000, output_tokens=0),
    )
    assert target(case).cost_usd == pytest.approx(2.00)


def test_a_geography_with_no_rate_is_counted_and_not_priced(
    prompt: Path,
) -> None:
    """Anthropic documents two geographies. A third has a rate nobody here has
    read, and the global one could be under it: not priced, in the shape of
    the 1-hour write. It was refused until ADR 0004 §8. (#569)"""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")], usage=FakeUsage(inference_geo="eu")
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.cost_usd is None
    assert response.usage is not None
    assert response.usage.input_tokens == 1200
    message = response.unpriced
    assert message is not None
    assert "inference geography 'eu'" in message
    assert "claude-fake-1-20260101" in message
    assert "#392" in message


def test_the_price_view_declares_exactly_what_the_suite_declared(
    prompt: Path,
) -> None:
    """The cost is multiplied through a view of the price list. The view must
    leave the declared price alone, because that is what enters `config_hash`:
    a plugin release that moved it would unpromote every baseline. (ADR 0022)"""
    from digline.targets.pricing import ModelPrice

    declared = ANTHROPIC_PRICING.override(
        "claude-sonnet-5", ModelPrice(input_per_mtok=3.0, output_per_mtok=15.0)
    )
    target, _client = a_target(prompt, pricing=declared)
    assert target.pricing.per_model == declared.per_model
    assert target.pricing.declared == declared.declared
    assert target.pricing.declared_price("claude-sonnet-5") == declared.declared_price(
        "claude-sonnet-5"
    )


def test_the_price_list_does_not_keep_the_last_calls_geography(
    prompt: Path,
) -> None:
    """`target.pricing` is public. Asked for a cost after a US-only call, it
    must answer at the listed rate: the factor belonged to that call, and was
    used up when that call was priced."""
    from digline.targets import Usage

    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(input_tokens=1_000_000, output_tokens=0, inference_geo="us"),
    )
    target(Case(id="it", vars={"country": "Italy"}))
    asked = target.pricing.cost("claude-sonnet-5", Usage(1_000_000, 0))
    assert asked == pytest.approx(2.00)


def test_the_multiplier_is_the_published_one() -> None:
    """Read on 2026-10-03 from Anthropic's pricing page, *Data residency
    pricing*. Here so that changing it is a change somebody reads.

    `"not_available"` joined on 2026-11-03: a model without the parameter, at
    the standard rate the data-residency page gives older models."""
    assert GEO_MULTIPLIERS == {
        None: 1.0,
        "global": 1.0,
        "us": 1.1,
        "not_available": 1.0,
    }


def test_a_reply_without_the_split_is_priced_as_before() -> None:
    """**The limit, pinned.** With no `cache_creation` the plugin cannot tell a
    1-hour write from a 5-minute one, and reads them as before. The pinned SDK
    carries the split; an older one does not."""
    reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(input_tokens=0, output_tokens=0, cache_creation_input_tokens=7),
    )
    assert usage_of(reply).cache_write_tokens == 7


def test_preflight_refuses_a_model_the_list_does_not_carry(prompt: Path) -> None:
    target = AnthropicTarget(prompt, "claude-from-the-future", 512, client=FakeClient())
    with pytest.raises(ValueError, match="has no price"):
        target.preflight([Case(id="it", vars={"country": "Italy"})])


def test_a_price_the_list_got_wrong_is_corrected_in_the_suite(prompt: Path) -> None:
    """The reason the list is a value and not a constant: it is a fact about a
    day, and the day passes."""
    corrected = ANTHROPIC_PRICING.override(
        "claude-sonnet-5", ModelPrice(1.0, 5.0, 0.10)
    )
    target, client = a_target(prompt)
    target = AnthropicTarget(
        prompt, "claude-sonnet-5", 1024, pricing=corrected, client=client
    )
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")], usage=FakeUsage(1_000_000, 0)
    )
    assert target(Case(id="it", vars={"country": "Italy"})).cost_usd == pytest.approx(
        1.0
    )


def test_max_tokens_below_one_is_refused(prompt: Path) -> None:
    with pytest.raises(ValueError, match="max_tokens"):
        AnthropicTarget(prompt, "claude-sonnet-5", 0, client=FakeClient())


def test_the_price_list_says_when_it_was_read() -> None:
    """A copy of a price list can only honestly carry the day it was copied."""
    assert PRICES_READ_ON.count("-") == 2
    assert ANTHROPIC_PRICING.knows("claude-sonnet-5")
    assert isinstance(ANTHROPIC_PRICING, Pricing)


#: The published rates, as (input, output, cache read, 5-minute cache write) per
#: million tokens. Read from platform.claude.com/docs/en/about-claude/pricing
#: and claude.com/pricing on 2026-10-02, which agreed on every figure. A
#: change here is a change to that page, read again on the day it is made.
PUBLISHED = {
    "claude-fable-5-1": (10.0, 50.0, 0.25, 12.50),
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
    # Sonnet 5.5's cache read was read again on 2026-11-19 from the first page
    # alone: 0.05x the input rate.
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.50),
    "claude-fable-5": (10.0, 50.0, 1.0, 12.50),
    "claude-opus-5": (5.0, 25.0, 0.50, 6.25),
    "claude-sonnet-5": (2.0, 10.0, 0.20, 2.50),
    # Sonnet 4.6, read on 2026-12-15 from the first page alone.
    "claude-sonnet-4-6": (3.0, 15.0, 0.30, 3.75),
    "claude-haiku-4-5": (1.0, 5.0, 0.10, 1.25),
    "claude-haiku-4-5-20251001": (1.0, 5.0, 0.10, 1.25),
}


@pytest.mark.parametrize("model", sorted(PUBLISHED))
def test_each_model_is_priced_as_published(model: str) -> None:
    """Fable 5 was priced at $3/$15 against a published $10/$50: a budget on it
    passed on spend that exceeded it. Opus 5 and Sonnet 5 were priced above
    their rates. (#293)"""
    price = ANTHROPIC_PRICING.per_model[model]
    assert (
        price.input_per_mtok,
        price.output_per_mtok,
        price.cache_read_per_mtok,
        price.cache_write_per_mtok,
    ) == PUBLISHED[model]


def test_the_list_prices_exactly_the_published_models() -> None:
    """A current model missing from the list fails `preflight` for every suite
    that names it, which blocks rather than misprices."""
    assert set(ANTHROPIC_PRICING.per_model) == set(PUBLISHED)


def test_no_key_is_read_or_passed_by_this_package() -> None:
    """A key a suite could set is a key that ends up in a repository.

    The SDK reads the environment on its own. This package must neither read it
    nor accept one, so there is no argument anybody can hardcode. Naming the
    variable in a docstring is fine and is the point of the docstring.
    """
    source = Path(__file__).resolve().parents[1] / "src" / "digline_anthropic"
    for path in source.glob("*.py"):
        code = "\n".join(
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")
        )
        assert "os.environ" not in code and "getenv" not in code, path.name
        assert "api_key" not in code, path.name


def test_the_sdk_is_imported_only_when_a_call_is_made(prompt: Path) -> None:
    """`digline list`, a preflight and this whole file must work without it."""
    import sys

    assert "anthropic" not in sys.modules
    target = AnthropicTarget(prompt, "claude-sonnet-5", 16, client=FakeClient())
    target.preflight([Case(id="it", vars={"country": "Italy"})])
    assert "anthropic" not in sys.modules


def sdk_installed() -> bool:
    return importlib.util.find_spec("anthropic") is not None


#: Two gates, not one. A key is present on any machine that has ever talked to
#: the provider, including CI and including a laptop where somebody is running
#: the suite for an unrelated reason — so the key alone would make `pytest`
#: spend money by surprise. `DIGLINE_LIVE=1` is the deliberate half.
LIVE = (
    bool(os.environ.get("ANTHROPIC_API_KEY")) and os.environ.get("DIGLINE_LIVE") == "1"
)


@pytest.mark.live
@pytest.mark.skipif(
    not LIVE or not sdk_installed(),
    reason="needs ANTHROPIC_API_KEY, DIGLINE_LIVE=1 and the anthropic SDK",
)
def test_a_real_call_answers_and_is_priced(prompt: Path) -> None:
    """The one test that spends money. Everything above proves the shape; this
    proves the shape is the one the SDK actually has."""
    target = AnthropicTarget(prompt, "claude-haiku-4-5-20251001", 64)
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert "Rome" in str(response.output)
    assert response.cost_usd is not None and response.cost_usd > 0
    assert response.latency_ms is not None and response.latency_ms > 0


def test_cache_writes_are_counted_and_priced(prompt: Path) -> None:
    """The bug the live probe found, in the shape the API actually returns.

    A cached call reports the cached tokens under `cache_creation_input_tokens`
    and leaves `input_tokens` tiny. Reading only `input_tokens` priced that call
    at a three-hundredth of what it cost — the direction that reads as good
    news, which is the one that survives review.
    """
    target = AnthropicTarget(
        prompt, "claude-haiku-4-5-20251001", 8, client=(client := FakeClient())
    )
    client.messages.reply = FakeReply(
        content=[FakeBlock("Rome")],
        usage=FakeUsage(
            input_tokens=10,
            output_tokens=4,
            cache_creation_input_tokens=9202,
        ),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.metadata["cache_write_tokens"] == 9202
    # 10 in + 4 out + 9202 written at 1.25/Mtok, not 10 in + 4 out.
    assert response.cost_usd == pytest.approx(0.011532, abs=1e-6)


def test_a_prefill_is_sent_and_prepended_to_the_reply(prompt: Path) -> None:
    """`"{"` in the assistant's mouth is how you get JSON out of a model, and
    the reply *is* the prefill plus the completion: a parser handed only the
    tail sees invalid JSON. (friction 27)"""
    target = AnthropicTarget(
        prompt,
        "claude-sonnet-5",
        64,
        prefill="{",
        client=(client := FakeClient()),
    )
    client.messages.reply = FakeReply(content=[FakeBlock('"score": 4}')])
    response = target(Case(id="it", vars={"country": "Italy"}))

    assert client.messages.requests[0]["messages"][-1] == {
        "role": "assistant",
        "content": "{",
    }
    assert response.output == '{"score": 4}'


def test_without_a_prefill_no_assistant_turn_is_sent(prompt: Path) -> None:
    target, client = a_target(prompt)
    target(Case(id="it", vars={"country": "Italy"}))
    roles = [m["role"] for m in client.messages.requests[0]["messages"]]
    assert roles == ["user"]


def test_the_alias_and_the_dated_id_are_both_priced() -> None:
    """A suite is written with whichever id its author had in front of them, and
    an alias missing from the list fails `preflight` for a reason that has
    nothing to do with the suite. (friction 28)"""
    assert ANTHROPIC_PRICING.knows("claude-haiku-4-5")
    assert ANTHROPIC_PRICING.knows("claude-haiku-4-5-20251001")
    assert ANTHROPIC_PRICING.cost(
        "claude-haiku-4-5", Usage(1_000_000, 0)
    ) == ANTHROPIC_PRICING.cost("claude-haiku-4-5-20251001", Usage(1_000_000, 0))


# -- the trajectory (ADR 0018 §1, amended 2026-09-15) ----------------------------- #


@dataclass
class FakeToolError:
    """A `*_tool_result_error` content: the provider's own closed code."""

    error_code: str
    type: str = "web_search_tool_result_error"


def calls_in(prompt: Path, *blocks: FakeBlock) -> object:
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(content=list(blocks), stop_reason="tool_use")
    return target(Case(id="it", vars={"country": "Italy"})).metadata["tool_calls"]


def test_a_client_tool_call_names_what_this_api_does_not_report(prompt: Path) -> None:
    """The model asked for `lookup` and the reply ends there: the tool runs in the
    application, after. So the status is `not_reported` — never `success` — and
    the arguments, which this API does report, are kept."""
    assert calls_in(
        prompt,
        FakeBlock("", "tool_use", name="lookup", id="toolu_1", input={"id": "4711"}),
    ) == [
        {
            "tool": "lookup",
            "arguments": {"id": "4711"},
            "result": None,
            "status": "not_reported",
            "result_absence": "not_reported",
        }
    ]


def test_a_server_tool_that_succeeded_keeps_its_status_and_not_its_payload(
    prompt: Path,
) -> None:
    """Anthropic ran it and said so in the same reply. The status is reported;
    the search pages are bulk, and bulk would drop the model's own answer."""
    (call,) = cast(
        "list[dict[str, object]]",
        calls_in(
            prompt,
            FakeBlock("", "server_tool_use", name="web_search", id="srv_1", input={}),
            FakeBlock(
                "",
                "web_search_tool_result",
                tool_use_id="srv_1",
                content=[{"type": "web_search_result", "url": "https://x"}],
            ),
            FakeBlock("Rome."),
        ),
    )
    assert call["status"] == "success"
    assert call["result"] is None and call["result_absence"] == "not_recorded"


def test_a_server_tool_that_failed_records_the_providers_error_code(
    prompt: Path,
) -> None:
    (call,) = cast(
        "list[dict[str, object]]",
        calls_in(
            prompt,
            FakeBlock("", "server_tool_use", name="web_search", id="srv_1", input={}),
            FakeBlock(
                "",
                "web_search_tool_result",
                tool_use_id="srv_1",
                content=FakeToolError("max_uses_exceeded"),
            ),
        ),
    )
    assert call["status"] == "error"
    assert call["result"] == "max_uses_exceeded" and call["result_absence"] is None


def test_a_server_tool_with_no_result_in_the_reply_reports_neither(
    prompt: Path,
) -> None:
    """A turn paused mid-search: the call is there and its outcome is not."""
    (call,) = cast(
        "list[dict[str, object]]",
        calls_in(
            prompt,
            FakeBlock("", "server_tool_use", name="web_search", id="srv_1", input={}),
        ),
    )
    assert call["status"] == "not_reported"
    assert call["result_absence"] == "not_reported"


@pytest.mark.parametrize("name", [None, ""], ids=["null-or-absent", "empty"])
@pytest.mark.parametrize("kind", ["tool_use", "server_tool_use"])
def test_a_call_that_names_no_tool_is_recorded_as_one_nobody_named(
    prompt: Path, kind: str, name: str | None
) -> None:
    """The SDK declares `name: str` and does not validate a reply, so a server
    that breaks the contract hands over `None` — for a name left out and for
    `"name": null` alike. 0.5.0 recorded that as a tool named `"None"`; 0.5.1
    errored the case, the named call beside it included. Now the call is `None`
    at its position, in `tools` and `tool_calls` alike, and the named call is
    kept. (ADR 0018 §1, amended 2026-09-17)"""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[
            FakeBlock("", kind, name=name, id="toolu_1", input={"id": "4711"}),
            FakeBlock("", "tool_use", name="lookup", id="toolu_2", input={}),
        ],
        stop_reason="tool_use",
    )
    reported = target(Case(id="it", vars={"country": "Italy"})).metadata
    assert reported["tools"] == [None, "lookup"]
    calls = cast("list[dict[str, object]]", reported["tool_calls"])
    assert [call["tool"] for call in calls] == [None, "lookup"]
    assert calls[0]["arguments"] == {"id": "4711"}


def test_tools_of_and_tool_calls_of_agree_on_a_call_nobody_named() -> None:
    """`tools_of` is public, and it used to `str()` the name on its own path."""
    reply = FakeReply(content=[FakeBlock("", "tool_use", name=None, id="toolu_1")])
    assert tools_of(reply) == (None,)
    assert tuple(call.tool for call in tool_calls_of(reply)) == (None,)


def test_a_reply_that_called_nothing_reports_an_empty_trajectory(prompt: Path) -> None:
    """`[]` and not absent: this API always says what the turn contained."""
    target, _client = a_target(prompt)
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.metadata["tools"] == [] and response.metadata["tool_calls"] == []


# --------------------------------------------------------------------------- #
# The thinking a model charged for (ADR 0026)
# --------------------------------------------------------------------------- #


def test_the_thinking_split_is_recorded_where_the_provider_reports_it() -> None:
    """`output_tokens_details.thinking_tokens`, read through the optional
    container the SDK types."""
    reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=10, output_tokens=300, output_tokens_details=FakeThinking(240)
        ),
    )

    assert usage_of(reply).thinking_tokens == 240


def test_a_reply_without_the_container_reports_nothing_rather_than_zero() -> None:
    """The SDK floor, and the case that makes the third state real.

    An `anthropic` too old to carry `output_tokens_details` gives `None` here,
    and so does a reply that simply has no split. A plugin writing `0` would be
    reporting the absence of a field as the absence of thinking — and a reader
    cannot tell a model that thought nothing from a provider that said nothing.
    (ADR 0026 §1)

    **The old SDK is this package's own floor, measured rather than imagined**:
    installed and read on 2026-09-20, `anthropic` 0.40.0 — the oldest version
    `anthropic>=0.40` admits — has a `Usage` of exactly two fields,
    `input_tokens` and `output_tokens`. There is no container to read on a
    supported install, which is why this fake has none either.
    """
    reply = FakeReply(content=[FakeBlock("x")], usage=FakeUsage(10, 300))

    assert usage_of(reply).thinking_tokens is None


def test_a_reported_zero_is_a_measurement_and_is_kept() -> None:
    """The other side of the same distinction: a provider that reported a split
    and a reply that did no thinking is a `0`, not an absence."""
    reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(10, 300, output_tokens_details=FakeThinking(0)),
    )

    assert usage_of(reply).thinking_tokens == 0


def test_more_thinking_than_output_is_refused_by_name() -> None:
    """Refused rather than clamped: the reply is malformed, and the two things
    a clamp hides — a provider whose accounting drifted, and a plugin reading
    the wrong field into the right one — both need somebody told. (ADR 0026 §3)
    """
    reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(10, 300, output_tokens_details=FakeThinking(301)),
    )

    with pytest.raises(ValueError, match="more thinking than output"):
        usage_of(reply)


def test_the_thinking_is_not_added_to_the_cost() -> None:
    """The inverse of friction 25, asserted so nobody reaches for the wrong
    analogy: these tokens are already inside `output_tokens`, so a call that
    reports a split costs exactly what the same call without one costs.
    (ADR 0026 §2)
    """
    from digline.targets.pricing import ModelPrice, Pricing

    pricing = Pricing(
        per_model={"m": ModelPrice(input_per_mtok=1.0, output_per_mtok=2.0)}
    )
    plain = usage_of(FakeReply(content=[FakeBlock("x")], usage=FakeUsage(10, 300)))
    split = usage_of(
        FakeReply(
            content=[FakeBlock("x")],
            usage=FakeUsage(10, 300, output_tokens_details=FakeThinking(240)),
        )
    )

    assert pricing.cost("m", plain) == pricing.cost("m", split)


# --------------------------------------------------------------------------- #
# The geography of the next call, when this one went unpriced (ADR 0004 §8.8)
# --------------------------------------------------------------------------- #

#: Sonnet 5 at its listed input and output rates, and no cache rates: the
#: price list, not the plugin, is what cannot price a cached read.
NO_CACHE_RATES = ANTHROPIC_PRICING.override(
    "claude-sonnet-5", ModelPrice(input_per_mtok=2.0, output_per_mtok=10.0)
)


def test_an_unpriced_reply_leaves_no_geography_for_the_price_list(
    prompt: Path,
) -> None:
    """The price list cannot price this US-only reply's cached reads, so no
    `cost` takes the factor `_complete` set. Asked afterwards, the list answers
    at the listed rate: the factor was this call's."""
    target, client = a_target(prompt, pricing=NO_CACHE_RATES)
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=1_000_000,
            output_tokens=0,
            cache_read_input_tokens=10,
            inference_geo="us",
        ),
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.cost_usd is None
    assert response.unpriced is not None
    assert "declares no cached-read rate" in response.unpriced
    asked = target.pricing.cost("claude-sonnet-5", Usage(1_000_000, 0))
    assert asked == pytest.approx(2.00)


def test_the_next_call_is_priced_at_its_own_geography(prompt: Path) -> None:
    """Two calls in sequence: the first unpriced and served in the US, the
    second served globally, and priced at the global rate."""
    target, client = a_target(prompt, pricing=NO_CACHE_RATES)
    case = Case(id="it", vars={"country": "Italy"})
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=1_000_000,
            output_tokens=0,
            cache_read_input_tokens=10,
            inference_geo="us",
        ),
    )
    assert target(case).cost_usd is None
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")],
        usage=FakeUsage(
            input_tokens=1_000_000, output_tokens=0, inference_geo="global"
        ),
    )
    assert target(case).cost_usd == pytest.approx(2.00)


def test_a_reply_with_no_usage_is_judged(prompt: Path) -> None:
    """It raised `AttributeError`, and its case errored over a call that
    answered. Its counts are now *not recorded*: no tokens, no cost, and the
    output is there to judge (#629)."""
    target, client = a_target(prompt)
    client.messages.reply = FakeReply(
        content=[FakeBlock("Rome.")], usage=cast("FakeUsage", None)
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.output == "Rome."
    assert response.usage is None
    assert response.cost_usd is None


@pytest.mark.parametrize(
    "usage",
    [
        types.SimpleNamespace(output_tokens=5),
        types.SimpleNamespace(input_tokens=10),
        types.SimpleNamespace(input_tokens=None, output_tokens=5),
        types.SimpleNamespace(input_tokens=10, output_tokens=None),
    ],
    ids=["input absent", "output absent", "input None", "output None"],
)
def test_a_required_count_absent_records_no_counts(usage: object) -> None:
    """`input_tokens` and `output_tokens` are required in the SDK's `Usage`, so
    one missing is not a zero, and the counts that were read go with it: the
    core cannot hold one count apart (#629)."""
    reply = FakeReply(content=[FakeBlock("x")], usage=cast("FakeUsage", usage))
    assert read_usage(reply) is None


def test_a_required_count_of_zero_is_a_measurement() -> None:
    """The other side of the line: a `0` the reply carries was counted."""
    reply = FakeReply(content=[FakeBlock("x")], usage=FakeUsage(0, 0))
    assert usage_of(reply) == Usage(0, 0)


def test_an_optional_count_omitted_is_zero() -> None:
    """The cache counts are optional in the SDK's `Usage`: omitted, there was
    nothing to count."""
    usage = types.SimpleNamespace(input_tokens=10, output_tokens=5)
    reply = FakeReply(content=[FakeBlock("x")], usage=cast("FakeUsage", usage))
    assert usage_of(reply) == Usage(10, 5)


def test_counts_not_read_leave_no_geography_for_the_price_list(
    prompt: Path,
) -> None:
    """A US-only reply whose `output_tokens` is missing: no `cost` is asked
    for, so the factor must not be handed over, or the next reading of the
    list would take it. And no `unpriced` sentence rides a `usage=None`,
    which the core refuses (#629)."""
    target, client = a_target(prompt, pricing=NO_CACHE_RATES)
    usage = types.SimpleNamespace(
        input_tokens=1_000_000, inference_geo="us", cache_read_input_tokens=10
    )
    client.messages.reply = FakeReply(
        content=[FakeBlock("x")], usage=cast("FakeUsage", usage)
    )
    response = target(Case(id="it", vars={"country": "Italy"}))
    assert response.usage is None
    assert response.unpriced is None
    asked = target.pricing.cost("claude-sonnet-5", Usage(1_000_000, 0))
    assert asked == pytest.approx(2.00)


def test_counts_not_read_carry_no_unpriced_sentence() -> None:
    """A geography with no rate beside a missing count: the core refuses
    `unpriced` with `usage=None`, so the plugin hands over neither (#629)."""
    from digline_anthropic.client import completion_of

    usage = types.SimpleNamespace(input_tokens=10, inference_geo="eu")
    reply = FakeReply(content=[FakeBlock("x")], usage=cast("FakeUsage", usage))
    completion = completion_of(reply)
    assert completion.usage is None
    assert completion.unpriced is None
