"""The client half: building the SDK client, and reading a reply.

Shared by the target and the two judges, so how a reply is read is decided once
per provider rather than once per class.

**No key in the code.** The SDK reads `ANTHROPIC_API_KEY` from the environment,
and this file never names it: a key that a suite could set is a key that ends up
in a repository. The client is built on first use, which is what lets the tests
run with no SDK installed and no network at all.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, cast

from digline.core import Finish
from digline.targets import (
    Completion,
    Pricing,
    ToolCall,
    Usage,
    finish_of,
)

__all__ = [
    "FINISH",
    "GEO_MULTIPLIERS",
    "completion_of",
    "build_client",
    "create_message",
    "geo_multiplier",
    "priced_where_served",
    "refuse_temperature",
    "text_of",
    "tool_calls_of",
    "tools_of",
    "unpriced_of",
    "usage_of",
]

#: Anthropic's `stop_reason` in the vocabulary every plugin translates into
#: (ADR 0004 §6). Read off `anthropic.types.StopReason`, not recalled.
#:
#: Two of the mappings are lossy and deliberately so. `max_tokens` and
#: `model_context_window_exceeded` both become `length` — your cap and the
#: model's window, two different things to go and fix — and `refusal` becomes
#: `filtered`. The provider's own word survives beside it as `finish_raw`,
#: which is what an operator searches the provider's docs for.
#:
#: `pause_turn` is listed rather than left to fall through: it maps to `other`
#: either way, and listing it says it was considered. A word this table does not
#: know maps to `other` too, and never to `stop` — see `finish_of`.
FINISH: dict[str, Finish] = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "max_tokens": "length",
    "model_context_window_exceeded": "length",
    "tool_use": "tool_use",
    "refusal": "filtered",
    "pause_turn": "other",
}


#: What a reply's `usage.inference_geo` multiplies every token category by.
#: Read on 2026-10-03 from Anthropic's pricing page, *Data residency
#: pricing*: "For Claude 4.6 and later models, specifying US-only inference
#: through the `inference_geo` parameter incurs a 1.1x multiplier on all token
#: pricing categories, including input tokens, output tokens, cache writes, and
#: cache reads. Global routing (the default) uses standard pricing." No model
#: condition is needed here: the same page says a request with the parameter
#: on an earlier model returns a 400, so a reply that reports `"us"` came from
#: a model it applies to. `None` is a reply that did not say, which is every
#: reply from an SDK or a model without the field. (#392)
#:
#: `"not_available"` is a model that does not take the parameter. Anthropic's
#: data-residency page, read 2026-11-03, says `inference_geo` is supported on
#: Claude 4.6 and later, that a request with it on Claude Haiku 4.5 or an
#: earlier model returns a 400, and of those older models: "Standard pricing
#: applies." So it is priced at 1.0. The string is not on that page, and the
#: SDK does not name it: anthropic 2.3.0 types `usage.inference_geo` as
#: `Optional[str]` (`anthropic/types/usage.py:21`). It was observed by the
#: brief project on 2026-11-03, in replies from claude-haiku-4-5-20251001.
GEO_MULTIPLIERS: Mapping[str | None, float] = {
    None: 1.0,
    "global": 1.0,
    "us": 1.1,
    "not_available": 1.0,
}


def geo_multiplier(reply: Any) -> float | None:
    """The multiplier for where this reply's inference ran, or `None` where
    the geography has no rate.

    **It reaches the target's own requests**, though the target never sends
    `inference_geo`: a workspace's `default_inference_geo` decides when the
    request does not, and every workspace migrated from the legacy US opt-out
    defaults to `"us"` (Anthropic's data-residency page, read 2026-10-03). So
    the price follows what the reply reports, not what was asked.

    **A geography with no rate is not priced**, the way a 1-hour cache write
    is not (#368). Anthropic documents two, `"us"` and `"global"`, and
    `"not_available"` is a model without the parameter, at the standard rate
    (`GEO_MULTIPLIERS`). Any other would have a rate nobody here has read.
    Until ADR 0004 §8 it was refused,
    and the case errored over a reply that had answered; it is now an
    unpriced call, whose sentence `unpriced_of` writes. (#569)
    """
    geo = getattr(getattr(reply, "usage", None), "inference_geo", None)
    return GEO_MULTIPLIERS.get(geo)


def unpriced_of(reply: Any) -> str | None:
    """Why this reply's cost cannot be computed, though its counts were read,
    or `None` where it can: the sentence the person who ran the command reads.

    Two things this plugin cannot price: a geography with no rate (#392), and
    a write to the 1-hour cache (#368). Each was a refusal, and the refusal
    rested on there being no way to say *this cannot be priced*. There is one
    now, `Completion.unpriced`, and the call is counted with its tokens and
    without a cost. (ADR 0004 §8.4)
    """
    model = str(getattr(reply, "model", "") or "?")
    if geo_multiplier(reply) is None:
        geo = getattr(getattr(reply, "usage", None), "inference_geo", None)
        return (
            f"model {model!r} ran in inference geography {geo!r}, and this "
            'price list has a rate for "global" and for "us", and for '
            '"not_available" at the standard rate, only. Pin the '
            "request or the workspace to one of the two: this geography has no "
            "rate in digline yet (#392)"
        )
    one_hour = _one_hour_writes(getattr(reply, "usage", None))
    if one_hour:
        return (
            f"model {model!r} wrote {one_hour} tokens to the 1-hour cache, which "
            "costs 2x the input rate, and this price list has one cache-write "
            "rate, the 5-minute one. Use the 5-minute cache: the 1-hour write "
            "has no rate in digline yet (#368)"
        )
    return None


@dataclass(frozen=True, slots=True)
class _WhereServed(Pricing):
    """A price list that prices each call where it was served. (#392)

    The core prices a call with `pricing.cost(model, usage)`, and neither
    argument says where inference ran. This view keeps the list's fields, so
    the declared price, `preflight` and `config_hash` read exactly what they
    read before, and multiplies the cost by the factor `take` hands over for
    the call being priced.

    **The hand-off is correct because calls are sequential.** `_complete` sets
    the factor after reading a reply, and the core prices that reply next, in
    the same call. Nothing in digline calls one target or judge from two
    threads. `take` returns the factor and resets it, so a cost is never
    priced at another call's geography.

    **That guarantee rested on every reply being priced**, and an unpriced
    reply calls no `cost` (ADR 0004 §8.8). So the factor is consumed on each
    of the two ways a reply goes unpriced: `_complete` sets none for a reply
    the plugin declares unpriced, and `why_unpriced` takes the one it set
    where the price list cannot price the reply.
    """

    take: Callable[[], float] = field(default=lambda: 1.0, compare=False, repr=False)

    def why_unpriced(self, model: str, usage: Usage) -> str | None:
        # Overridden because `cost` is: whoever overrides `cost` overrides
        # this too (ADR 0004 §8.4). The answer is the list's own; the work of
        # its own is the factor, which no `cost` will take for this reply.
        sentence = Pricing.why_unpriced(self, model, usage)
        if sentence is not None:
            self.take()
        return sentence

    def cost(self, model: str, usage: Usage) -> float:
        # `Pricing.cost(self, ...)` and not `super()`: the zero-argument form
        # does not work in a dataclass built with `slots=True`, because the
        # decorator replaces the class that `super()` was compiled against.
        return Pricing.cost(self, model, usage) * self.take()


def priced_where_served(pricing: Pricing, take: Callable[[], float]) -> Pricing:
    """`pricing`, with each call's cost multiplied by what `take` returns."""
    return _WhereServed(
        per_model=pricing.per_model, declared=pricing.declared, take=take
    )


def refuse_temperature(owner: str, temperature: float | None) -> None:
    """Refuse a `temperature`, by name and with the reason.

    Anthropic's API version 2026-10-21, which the SDK sends from 2.0.0, answers
    a request carrying `temperature`, `top_p` or `top_k` with a 400 on every
    model, even at the default ("Migrating to API version 2026-10-21", read
    2026-10-26). The SDK went first: `Messages.create` has had no such argument
    since 1.0.0, so passing it on raised `TypeError` from inside the SDK at the
    first call. Dropping it instead would be a setting the user wrote that
    reaches nothing, which is worse than either. So it is refused where it is
    written, and `None`, the default, sends nothing as before.
    """
    if temperature is None:
        return
    raise ValueError(
        f"{owner} does not take `temperature` (got {temperature!r}): "
        "Anthropic's API version 2026-10-21 refuses it with a 400 on every "
        "model, even at its default, and the `anthropic` SDK has not accepted "
        "it since 1.0.0, so it would reach no model. Leave it out: the "
        "request samples at the API's default"
    )


def build_client() -> Any:
    """Imported here rather than at module scope.

    A suite that only wants to be *loaded* — `digline list`, a preflight, a
    test — should not need the SDK present, and importing it lazily is what
    makes that true.
    """
    import anthropic

    return anthropic.Anthropic()


#: What the API says when a model refuses an assistant prefill, read off the
#: 400's message.
PREFILL_REFUSED = "does not support assistant message prefill"


class PrefillRefusedError(ValueError):
    """A model refused the assistant prefill this target or judge sent.

    A `ValueError`, as the configuration error it is: the request was built
    with a prefill the model does not take, and nothing about the call will
    change on a retry."""


def _refused_prefill(error: BaseException) -> bool:
    """Whether `error` is the SDK's 400 for a refused prefill. Read through
    `sys.modules`, so a call through a client built without the SDK never
    imports it: an error the SDK did not raise is not its 400."""
    sdk = sys.modules.get("anthropic")
    return (
        sdk is not None
        and isinstance(error, sdk.BadRequestError)
        and PREFILL_REFUSED in str(error)
    )


def create_message(
    client: Any, request: dict[str, Any], *, owner: str, prefill: str | None
) -> Any:
    """`client.messages.create(**request)`, with the 400 a model gives for an
    assistant prefill it does not take said in the terms of the constructor
    that sent it: which class, which model, and `prefill=None`. Every other
    error passes as it came."""
    try:
        return client.messages.create(**request)
    except Exception as error:
        if prefill is None or not _refused_prefill(error):
            raise
        raise PrefillRefusedError(
            f"{request.get('model')} does not take an assistant prefill, and "
            f"this {owner} was built with prefill={prefill!r}: build it with "
            "prefill=None"
        ) from error


def text_of(reply: Any) -> str:
    """Only the text blocks.

    A tool-use or a thinking block has no `.text` at all, and joining one in
    would put a repr in the output the assertions read.
    """
    return "".join(
        block.text for block in reply.content if getattr(block, "type", "") == "text"
    )


def usage_of(reply: Any) -> Usage | None:
    """Tokens out of a message.

    `cache_creation_input_tokens` is **not** part of `input_tokens`. Measured
    against the API on 2026-08-27: a call that wrote a 9202-token cache
    reported `input_tokens=10`. Reading only `input_tokens` there prices the
    call at a thousandth of what it cost. (friction 25)

    **A 1-hour cache write is counted, and not priced.** Anthropic bills it at
    2x the input rate, against 1.25x for the 5-minute write, and `Usage` has
    one write count with one rate behind it. Pricing it at the 5-minute rate
    under-counts those tokens by 37.5%, which a `CostBudget` reads as good
    news. So the counts are read as they are, and `unpriced_of` says the reply
    cannot be priced: *this cannot be priced* is true, and a number would not
    be. (#368; ADR 0004 §8.4)

    **What this cannot see.** The split lives in `usage.cache_creation`, which
    the SDK the workspace pins carries. A reply without it — an older
    SDK, or an API that did not send one — is read as before, every write at
    the 5-minute rate.

    **`None` where a count it needs was not reported** (#629). `input_tokens`
    and `output_tokens` are required in the SDK's `Usage`, so either one absent
    is a rename or an SDK older than the field, and reading it as `0` would
    price the call at nothing. The core cannot hold one count apart, so the
    whole call is *not recorded*, the counts that were read included. A reply
    with no `usage` at all is the same, and its case is judged. The two cache
    counts are optional in the SDK, and one it omits is `0`: there was nothing
    to count. `thinking_tokens` stays per field, `None` for *not reported*.
    """
    usage = getattr(reply, "usage", None)
    if usage is None:
        return None
    input_tokens = _required(usage, "input_tokens")
    output_tokens = _required(usage, "output_tokens")
    if input_tokens is None or output_tokens is None:
        return None
    return Usage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=int(getattr(usage, "cache_read_input_tokens", 0) or 0),
        cache_write_tokens=int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
        thinking_tokens=_thinking(usage),
    )


def _required(usage: Any, name: str) -> int | None:
    """A count the SDK types as required, or `None` where the reply lacks it:
    absent and `None` are the same answer, and a `0` read is a measurement."""
    found = getattr(usage, name, None)
    return None if found is None else int(found)


def _one_hour_writes(usage: Any) -> int:
    """The tokens written to the 1-hour cache, or 0 when the reply has no split."""
    split = getattr(usage, "cache_creation", None)
    if split is None:
        return 0
    return int(getattr(split, "ephemeral_1h_input_tokens", 0) or 0)


def _thinking(usage: Any) -> int | None:
    """The output tokens the model spent thinking, or `None` for *not reported*.

    Read through `output_tokens_details`, which the SDK types as optional — so
    a reply without it gives `None`, and so does an `anthropic` too old to
    carry the field at all. **The second case is this package's own floor, and
    it was measured**: installed and read on 2026-09-20, `anthropic` 0.40.0 —
    the version `anthropic>=0.40` admits — has a `Usage` with exactly two
    fields, `input_tokens` and `output_tokens`, and no container to read. The
    workspace pins 1.5.0, where the container exists and is `None` when the
    reply reports no split.

    `None` is the honest answer in each case: a plugin that wrote `0` would be
    reporting the absence of a field as the absence of thinking, and `Usage`
    keeps the two apart on purpose. (ADR 0026 §1)

    **Anthropic documents the count as re-tokenised, and therefore
    approximate**: it is derived after the fact rather than counted as the
    model emitted, so it may not reconcile to the digit with `output_tokens` or
    with anything else. Nothing downstream derives anything from it — and in
    particular it is **not added to the cost**, because these tokens are output
    tokens and are already inside `output_tokens`. That is the opposite of
    `cache_creation_input_tokens` two lines up, which sits outside
    `input_tokens` and must be added; reaching for friction 25's lesson here
    would bill every thinking call twice. (ADR 0026 §2, §4)

    A count larger than `output_tokens` is refused by `Usage` rather than
    clamped here: the reply is malformed, and somebody has to be told.
    """
    details = getattr(usage, "output_tokens_details", None)
    if details is None:
        return None
    found = getattr(details, "thinking_tokens", None)
    return None if found is None else int(found)


def tools_of(reply: Any) -> tuple[str | None, ...]:
    """The tools the model called, in the order it called them.

    Both kinds count. A `tool_use` block is a tool the suite is asked to run; a
    `server_tool_use` block is one Anthropic ran on the model's behalf, and from
    where a trajectory assertion stands — *did it look the answer up or make it
    up* — the distinction is the provider's, not the question's.

    Never `None`: this API always says what the assistant turn contained, so an
    empty tuple here is the model calling nothing rather than nobody reporting.

    Read off `tool_calls_of`, so the two cannot disagree: a block that names no
    tool is `None` at its position in both.
    """
    return tuple(call.tool for call in tool_calls_of(reply))


def tool_calls_of(reply: Any) -> tuple[ToolCall, ...]:
    """The calls with their arguments, and what this API reports about each.

    **A `tool_use` block** is a tool the application runs after the reply, so
    the reply carries neither its result nor its status: both are
    `not_reported`, never an invented `success`.

    **A `server_tool_use` block** is one Anthropic ran, and its outcome arrives
    in the same reply as a `*_tool_result` block joined by `tool_use_id`. Its
    content is either a typed `*_error`, recorded as `status="error"` with the
    provider's own `error_code` as the result, or the payload, recorded as
    `status="success"` with `result_absence="not_recorded"`. Bulk is the
    criterion: search pages and encrypted code output would push the entry over
    `MAX_RECORDED_CHARS` and drop the model's own answer; an error code is the
    signal and is short. A server call with no result in the reply — a turn
    paused mid-search — reports neither. (ADR 0018 §1, amended 2026-09-15)

    Never `None`, for `tools_of`'s reason; the names are `tools_of`'s, in the
    same order.
    """
    outcomes = {
        str(getattr(block, "tool_use_id", "")): block
        for block in reply.content
        if str(getattr(block, "type", "")).endswith("_tool_result")
    }
    calls: list[ToolCall] = []
    for block in reply.content:
        kind = getattr(block, "type", "")
        if kind not in ("tool_use", "server_tool_use"):
            continue
        name = _name_of(block)
        raw_input: object = getattr(block, "input", None)
        arguments = (
            cast("Mapping[str, object]", raw_input)
            if isinstance(raw_input, Mapping)
            else None
        )
        outcome = (
            outcomes.get(str(getattr(block, "id", "")))
            if kind == "server_tool_use"
            else None
        )
        if outcome is None:
            calls.append(
                ToolCall(
                    tool=name,
                    arguments=arguments,
                    status="not_reported",
                    result_absence="not_reported",
                )
            )
            continue
        code = _error_code(outcome)
        if code is None:
            calls.append(
                ToolCall(
                    tool=name,
                    arguments=arguments,
                    status="success",
                    result_absence="not_recorded",
                )
            )
        else:
            calls.append(
                ToolCall(tool=name, arguments=arguments, status="error", result=code)
            )
    return tuple(calls)


def _name_of(block: Any) -> str | None:
    """The tool a block names, or `None` where it names none.

    The SDK declares `name: str` and does not validate a reply, so a server that
    does not honour the contract hands over `None`, whether it left the name out
    or sent `null`. `str()` of that was once a tool named `"None"`: a silent
    misread in `tools` and `tool_calls` alike. The next release errored the
    case instead;
    the document now records the call as one the provider did not name, and the
    named calls beside it are judged. `""` is not a name either. (ADR 0018 §1,
    amended 2026-09-17)
    """
    name: object = getattr(block, "name", None)
    return name if isinstance(name, str) and name else None


def _error_code(outcome: Any) -> str | None:
    """The provider's own code, where the result block's content is an error.

    Every error content in the SDK is typed `*_tool_result_error` (or
    `*_tool_result_error_block`) and carries `error_code`; a successful one is a
    result or a list of them. Read by the type word the SDK discriminates on.
    """
    content: Any = getattr(outcome, "content", None)
    word = getattr(content, "type", None)
    if not isinstance(word, str) or "_error" not in word:
        return None
    return str(getattr(content, "error_code", "") or word)


def completion_of(reply: Any) -> Completion:
    """One reply, as the record `_complete` returns (ADR 0004 §6).

    `model` is what the API said answered, which is the point of recording it:
    the target sent an alias, and an alias is a promise about a family rather
    than the name of a system. There is no fingerprint on this API — that is
    OpenAI's half — so the field stays absent, which is the honest reading of a
    provider that does not name a backend build.
    """
    finish, raw = finish_of(getattr(reply, "stop_reason", None), FINISH)
    usage = usage_of(reply)
    return Completion(
        text=text_of(reply),
        usage=usage,
        finish=finish,
        finish_raw=raw,
        tools=tools_of(reply),
        tool_calls=tool_calls_of(reply),
        model=str(reply.model) if getattr(reply, "model", None) else None,
        # Counts not read already say the cost is not known, and the core
        # refuses the two together. (#629)
        unpriced=None if usage is None else unpriced_of(reply),
    )
