"""`AnthropicJudge` and `AnthropicClaimJudge`, with the SDK replaced by a stand-in.

The shared half — the parser, the counters, the validation — is tested once in
the core's `tests/test_judge.py`. What is checked here is the half that is
Anthropic's: the request these judges build, and the prefill that has to be
prepended before anything can be parsed at all.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
from dataclasses import dataclass, field
from typing import Any

import pytest

from digline.core import ClaimJudge, EvaluatorInputs, Faithfulness, Judge, LlmRubric
from digline.targets import CLAIM_SYSTEM, RUBRIC_LANGUAGE_LINE, SCORE_SYSTEM
from digline_anthropic import AnthropicClaimJudge, AnthropicJudge

#: What a score judge with no `language` is asked under: the instruction,
#: closed by the rubric's language. (ADR 0068 §1, as amended 2026-12-06)
ASKED = f"{SCORE_SYSTEM}\n\n{RUBRIC_LANGUAGE_LINE}"


@dataclass
class FakeBlock:
    text: str
    type: str = "text"
    #: Every real `tool_use` block carries one.
    name: str = ""


@dataclass
class FakeUsage:
    input_tokens: int = 1_000_000
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    #: Where inference ran, or `None` where the reply does not say. (#392)
    inference_geo: str | None = None


@dataclass
class FakeReply:
    content: list[FakeBlock]
    usage: FakeUsage = field(default_factory=FakeUsage)
    #: Always present on a real reply. `stop_reason` is what turns the judge's
    #: silent-reply sentence from an inference into a reading (ADR 0004 §6).
    stop_reason: str | None = "end_turn"
    model: str = "claude-fake-1-20260101"


class FakeMessages:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.reply = FakeReply(content=[FakeBlock('"score": 1, "reason": "fine"}')])
        self.raises: Exception | None = None

    def create(self, **kwargs: Any) -> FakeReply:
        self.requests.append(kwargs)
        if self.raises is not None:
            raise self.raises
        return self.reply


class FakeClient:
    def __init__(self) -> None:
        self.messages = FakeMessages()


@pytest.fixture
def client() -> FakeClient:
    return FakeClient()


def replying(client: FakeClient, text: str) -> None:
    client.messages.reply = FakeReply(content=[FakeBlock(text)])


def a_judge(client: FakeClient, **kwargs: Any) -> AnthropicJudge:
    return AnthropicJudge(model="claude-haiku-4-5", client=client, **kwargs)


def test_the_judge_declares_the_instrument_it_is(client: FakeClient) -> None:
    """A judge change is a change of measuring instrument, so the run records it
    the way it records the target (ADR 0005 §4)."""
    assert dict(a_judge(client).config) == {
        "provider": "anthropic",
        "model": "claude-haiku-4-5",
        "max_tokens": 1024,
        "score_prompt_digest": hashlib.sha256(ASKED.encode()).hexdigest()[:16],
    }


def test_the_judge_s_cap_leaves_room_to_reason_first(client: FakeClient) -> None:
    """1024 since 2026-11-14 (P-1686), as on Bedrock: at 400 a judge that
    reasoned before its object was cut, and the case stayed unjudged."""
    assert a_judge(client).max_tokens == 1024


def test_each_judge_is_the_protocol_the_core_declares(client: FakeClient) -> None:
    assert isinstance(a_judge(client), Judge)
    assert isinstance(
        AnthropicClaimJudge(model="claude-haiku-4-5", client=client), ClaimJudge
    )


def test_the_two_judges_ask_two_different_questions(client: FakeClient) -> None:
    a_judge(client)("Output to judge:\nRome.")
    assert client.messages.requests[0]["system"] == ASKED

    other = FakeClient()
    replying(other, '"supported": 1, "total": 2, "reason": "half"}')
    AnthropicClaimJudge(model="claude-haiku-4-5", client=other)("Output to judge:\nx")
    assert other.messages.requests[0]["system"] == CLAIM_SYSTEM


def test_the_prefill_is_sent_and_prepended_before_parsing(client: FakeClient) -> None:
    """The reply *is* the prefill plus the completion: a parser handed only the
    tail sees invalid JSON (friction 27). Here the model returns
    `"score": 1, …}` and only the `{` we put in its mouth completes it."""
    reply = a_judge(client)("p")

    messages = client.messages.requests[0]["messages"]
    assert messages[-1] == {"role": "assistant", "content": "{"}
    assert reply.score == 1.0 and reply.reason == "fine"


def test_without_a_prefill_the_reply_stands_on_its_own(client: FakeClient) -> None:
    """Some replies arrive as a whole object anyway, and the parser is lenient
    enough that turning the prefill off is a supported choice rather than a
    broken one."""
    replying(client, 'Sure!\n```json\n{"score": 0.5, "reason": "partly"}\n```')
    reply = a_judge(client, prefill=None)("p")

    roles = [m["role"] for m in client.messages.requests[0]["messages"]]
    assert roles == ["user"]
    assert reply.score == 0.5


def test_an_unset_temperature_is_not_sent(client: FakeClient) -> None:
    a_judge(client)("p")
    assert "temperature" not in client.messages.requests[0]


@pytest.mark.parametrize("judge", [AnthropicJudge, AnthropicClaimJudge])
@pytest.mark.parametrize("temperature", [0.0, 0.2])
def test_a_temperature_is_refused_with_its_reason(
    client: FakeClient,
    judge: type[AnthropicJudge | AnthropicClaimJudge],
    temperature: float,
) -> None:
    """Both judges, for `AnthropicTarget`'s reason: the API version the SDK
    sends refuses `temperature` even at its default, and the SDK has had no
    such argument since 1.0.0. A judge at a lower temperature is advice the
    documentation gives elsewhere; it is not one this provider can take."""
    with pytest.raises(ValueError, match="temperature") as refused:
        judge(model="claude-haiku-4-5", client=client, temperature=temperature)
    assert "1.0.0" in str(refused.value)
    assert "2026-10-21" in str(refused.value)


def test_the_counters_accumulate(client: FakeClient) -> None:
    judge = a_judge(client)
    judge("p")
    judge("p")
    assert judge.calls == 2
    # claude-haiku-4-5 at 1.0 per million input tokens, twice.
    assert judge.spent_usd == pytest.approx(2.0)
    assert judge.latency_ms > 0


def test_a_call_that_raises_is_not_counted(client: FakeClient) -> None:
    client.messages.raises = RuntimeError("the provider is down")
    judge = a_judge(client)
    with pytest.raises(RuntimeError):
        judge("p")
    assert judge.calls == 0 and judge.spent_usd == 0.0


def test_a_cache_write_is_priced_on_a_judging_call_too(client: FakeClient) -> None:
    """The same friction-25 arithmetic as the target: cached writes are not in
    `input_tokens`, and a judge called five times per case writes a lot of
    cache."""
    client.messages.reply = FakeReply(
        content=[FakeBlock('"score": 1, "reason": "fine"}')],
        usage=FakeUsage(
            input_tokens=10, output_tokens=4, cache_creation_input_tokens=9202
        ),
    )
    judge = a_judge(client)
    judge("p")
    # 10 in + 4 out + 9202 written at 1.25/Mtok.
    assert judge.spent_usd == pytest.approx(0.011532, abs=1e-6)


def test_a_us_only_judging_call_is_spent_at_1_1x(client: FakeClient) -> None:
    """The judge prices in the core too, so it is held separately: `spent_usd`
    is what a `CostBudget` on judging reads. (#392)"""
    client.messages.reply = FakeReply(
        content=[FakeBlock('{"score": 1, "reason": "fine"}')],
        usage=FakeUsage(inference_geo="us"),
    )
    judge = AnthropicJudge(model="claude-sonnet-5", client=client)
    judge("p")
    # One million input tokens on Sonnet 5, $2, at 1.1x.
    assert judge.spent_usd == pytest.approx(2.20)
    client.messages.reply = FakeReply(
        content=[FakeBlock('{"score": 1, "reason": "fine"}')],
        usage=FakeUsage(inference_geo="global"),
    )
    judge("p")
    # The second call at the global rate, and not at the first one's.
    assert judge.spent_usd == pytest.approx(4.20)
    assert judge.calls == 2


def test_the_judges_price_list_does_not_keep_the_last_calls_geography(
    client: FakeClient,
) -> None:
    from digline.targets import Usage

    client.messages.reply = FakeReply(
        content=[FakeBlock('{"score": 1, "reason": "fine"}')],
        usage=FakeUsage(inference_geo="us"),
    )
    judge = AnthropicJudge(model="claude-sonnet-5", client=client)
    judge("p")
    asked = judge.pricing.cost("claude-sonnet-5", Usage(1_000_000, 0))
    assert asked == pytest.approx(2.00)


def test_a_judging_call_in_an_unpriced_geography_is_counted_and_not_priced(
    client: FakeClient,
) -> None:
    """It was refused, and the judged check errored over a reply that had
    answered. It is an unpriced call: counted, its tokens on the line, its
    money not, and the reason kept for the person who ran it. (ADR 0004 §8)"""
    client.messages.reply = FakeReply(
        content=[FakeBlock('"score": 1, "reason": "fine"}')],
        usage=FakeUsage(inference_geo="eu"),
    )
    judge = a_judge(client)
    assert judge("p").score == 1.0
    assert (judge.calls, judge.unpriced_calls, judge.spent_usd) == (1, 1, 0.0)
    assert judge.tokens.input_tokens == 1_000_000
    (sentence,) = judge.unpriced_reasons
    assert "inference geography 'eu'" in sentence
    assert "#392" in sentence


def test_an_unpriced_judge_model_is_refused(client: FakeClient) -> None:
    judge = AnthropicJudge(model="claude-from-the-future", client=client)
    with pytest.raises(ValueError, match="has no price"):
        judge.preflight()


def test_a_tool_use_block_is_not_part_of_the_reply(client: FakeClient) -> None:
    client.messages.reply = FakeReply(
        content=[
            FakeBlock('"score": 1, "reason": "fine"}', "text"),
            FakeBlock("", "tool_use", name="lookup"),
        ]
    )
    assert a_judge(client)("p").reason == "fine"


def test_llm_rubric_with_this_judge_produces_a_verdict(client: FakeClient) -> None:
    replying(client, '"score": 0.9, "reason": "one sentence"}')
    rubric = LlmRubric(
        rubric="One sentence.", judge=a_judge(client), threshold=0.8, tolerance=0.05
    )
    verdict = rubric(EvaluatorInputs(output="Rome."))
    assert verdict.status == "pass" and verdict.score.score == pytest.approx(0.9)


def test_faithfulness_with_the_claim_judge_produces_a_verdict(
    client: FakeClient,
) -> None:
    replying(client, '"supported": 1, "total": 2, "reason": "one is new"}')
    faithful = Faithfulness(
        judge=AnthropicClaimJudge(model="claude-haiku-4-5", client=client),
        threshold=0.9,
        tolerance=0.05,
    )
    verdict = faithful(
        EvaluatorInputs(
            output="It opens at 9 and has a rooftop bar.",
            context=("It opens at 9.",),
        )
    )
    assert verdict.status == "fail" and verdict.score.score == pytest.approx(0.5)


def test_the_sdk_is_imported_only_when_a_call_is_made(client: FakeClient) -> None:
    import sys

    assert "anthropic" not in sys.modules
    AnthropicJudge(model="claude-haiku-4-5", client=client).preflight()
    assert "anthropic" not in sys.modules


def sdk_installed() -> bool:
    return importlib.util.find_spec("anthropic") is not None


LIVE = (
    bool(os.environ.get("ANTHROPIC_API_KEY")) and os.environ.get("DIGLINE_LIVE") == "1"
)


@pytest.mark.live
@pytest.mark.skipif(
    not LIVE or not sdk_installed(),
    reason="needs ANTHROPIC_API_KEY, DIGLINE_LIVE=1 and the anthropic SDK",
)
def test_a_real_judge_scores_and_is_priced() -> None:
    """The one judging test that spends money: it proves the system prompt gets
    a parseable reply out of a real model, which is the half no fake can."""
    judge = AnthropicJudge(model="claude-haiku-4-5-20251001")
    reply = judge(
        "Rubric:\nThe answer names a city.\n\nOutput to judge:\nRome, in Italy."
    )
    assert 0.0 <= reply.score <= 1.0 and reply.reason
    assert judge.calls == 1 and judge.spent_usd > 0


@pytest.mark.live
@pytest.mark.skipif(
    not LIVE or not sdk_installed(),
    reason="needs ANTHROPIC_API_KEY, DIGLINE_LIVE=1 and the anthropic SDK",
)
def test_a_real_reply_says_which_model_answered() -> None:
    """How strong the signal is, **measured** rather than assumed.

    ADR 0005 §9 records `resolved_model` because an alias is a promise about a
    family rather than the name of a system — but whether this API resolves the
    alias or echoes it back is its behaviour on the day, not ours to state. The
    same discipline as `CACHE_READS_ARE_INSIDE_INPUT_TOKENS`, which exists
    because the cache convention was measured against the API instead of
    inferred from the field names (friction 25).

    So this asserts only what must be true — a reply names a model, and it is
    the family that was asked for — and **prints what it got**, which is what
    somebody reading a failed run in a year needs. If the API starts echoing the
    alias, `resolved_model` equals `model`, the delta stops firing, and this
    test is where that becomes visible instead of being inferred from a silence.
    """
    alias = "claude-haiku-4-5"
    judge = AnthropicJudge(model=alias)
    judge("Rubric:\nThe answer names a city.\n\nOutput to judge:\nRome, in Italy.")

    resolved = judge.config.get("resolved_model")
    print(f"\nasked for {alias!r}, the reply said {resolved!r}")
    assert isinstance(resolved, str) and resolved.startswith(alias)
    # No fingerprint on this API — that is OpenAI's half, and absent here is the
    # honest record of a provider that names no backend build.
    assert "fingerprint" not in judge.config


@pytest.mark.parametrize(
    ("stop_reason", "said"),
    [
        (
            "max_tokens",
            "the judge's reply stopped at 1024 tokens, its max_tokens of 1024",
        ),
        # The control: the same text, ended by the model, is the parser's fact.
        ("end_turn", "no JSON object"),
    ],
)
def test_a_reply_cut_at_the_cap_says_it_stopped_there(
    client: FakeClient, stop_reason: str, said: str
) -> None:
    """Anthropic's `max_tokens` stop, on both calls: the error names the cap,
    not the parser. (P-1685)"""
    client.messages.reply = FakeReply(
        content=[FakeBlock("Let me reason about the output before I score it")],
        usage=FakeUsage(input_tokens=10, output_tokens=1024),
        stop_reason=stop_reason,
    )
    with pytest.raises(ValueError, match=said):
        a_judge(client)("Output to judge:\nRome.")


@pytest.mark.parametrize("judge", [AnthropicJudge, AnthropicClaimJudge])
def test_a_max_tokens_set_up_reaches_the_call(judge: Any, client: FakeClient) -> None:
    """The cap a `suite.toml` table sets, or a suite.py, is the one the
    request carries, not the default (ADR 0068 §1). The stand-in client
    records the request; nothing is called."""
    # The judge prefills the opening brace, so the reply starts after it.
    replying(client, '"score": 1, "reason": "fine", "supported": 1, "total": 1}')
    judge(model="claude-haiku-4-5", client=client, max_tokens=2048)("p")
    assert client.messages.requests[0]["max_tokens"] == 2048


def test_a_declared_language_reaches_the_instruction_sent_and_the_config(
    client: FakeClient,
) -> None:
    """`language` is passed to `JudgeBase`, which closes the instruction with
    digline's line and records the name beside the digest. A stand-in client:
    nothing is called. (ADR 0068 §1, as amended 2026-12-01)"""
    replying(client, '"score": 1, "reason": "giusto"}')
    judge = a_judge(client, language="Italian")
    judge("Output to judge:\nRome.")
    line = "Write the reason in Italian; the score and the JSON shape are unchanged."
    assert client.messages.requests[0]["system"] == f"{SCORE_SYSTEM}\n\n{line}"
    config = dict(judge.config)
    assert config["language"] == "Italian"
    assert (
        config["score_prompt_digest"]
        == (hashlib.sha256(f"{SCORE_SYSTEM}\n\n{line}".encode()).hexdigest()[:16])
    )
