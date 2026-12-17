"""The client half: the Converse call, shared by the target and the two judges.

Two things here are not like the other two plugins, and both are deliberate.

**The region is resolved at construction, and the client is built on first
use.** The price list follows from the region, so the region cannot wait: it is
read from the argument, or from the configuration boto3's session reads less
the shared credentials file, or from a client handed in, and a missing one
fails in the constructor. The client
waits for the first call, or for `preflight`, which builds it so that a client
that cannot be built fails before the first paid call, where it is asked for.
A command that loads the suite and calls nothing, a read-only tool of
`digline-mcp` or `digline run --check`, builds none. (#1176)

**Building a client resolves the credentials.** Measured at botocore 1.44.19,
the version in this repository's lock: `Session.create_client` calls
`get_credentials()` (`botocore/session.py`, line 986), which walks the chain
until a link answers. Whether that reaches the network depends on which link
answers: the environment and the files under `~/.aws` do not, a container's or
an instance's metadata endpoint does. *Corrected 2026-12-11:* this paragraph
said that building a client touches no network because botocore resolves
credentials on the first call and not on the constructor. That was false at the
version measured, and the client was built in every constructor.

**Nothing here reads the environment.** No `os.environ`, no `getenv`, and no
credential parameter of any kind, and no `os`: `configured_region` gives
botocore the empty path for the credentials file, which is not a file, so that
loading a suite opens none (#1176) — the chain (env, profile, IAM role, IMDS) is
boto3's job, and a key a suite could set is a key that ends up in a repository.

**An AWS error is scrubbed before it escapes.** `scrub` exists because of where
a target's exception ends up: the driver quotes it into the `reason` of every
verdict of the case, and a `reason` lands in a committed run artifact. A
botocore `ClientError` routinely carries `arn:aws:sts::<account>:assumed-role/…`
— not a credential, but the customer's account, and it has no business in a file
that goes through code review on someone else's laptop.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, cast

from digline.core import Finish, canonical
from digline.targets import (
    Completion,
    Pricing,
    ToolCall,
    UnknownModelError,
    Usage,
    finish_of,
)

__all__ = [
    "ACCOUNT_RE",
    "ARN_RE",
    "CACHE_READS_ARE_INSIDE_INPUT_TOKENS",
    "FINISH",
    "NO_REGION",
    "BedrockCallFailed",
    "BedrockChat",
    "build_client",
    "completion_of",
    "configured_region",
    "resolve_region",
    "scrub",
    "text_of",
    "tool_calls_of",
    "tools_of",
    "unpriced_of",
    "usage_of",
]

#: Converse's `stopReason` in the vocabulary every plugin translates into (ADR
#: 0004 §6). Read off botocore's own service model for `bedrock-runtime`, not
#: recalled — the enum there is the contract.
#:
#: AWS adopted Anthropic's words and added four of its own, so this table is the
#: Anthropic one plus the guardrail and malformed-output endings. A
#: `malformed_tool_use` is **not** `tool_use`: the model tried to call a tool and
#: did not produce a usable call, which is not the same event as calling one.
#:
#: A word this table does not know maps to `other`, never to `stop`. See
#: `finish_of`.
FINISH: dict[str, Finish] = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "max_tokens": "length",
    "model_context_window_exceeded": "length",
    "tool_use": "tool_use",
    "guardrail_intervened": "filtered",
    "content_filtered": "filtered",
    "malformed_model_output": "other",
    "malformed_tool_use": "other",
}

#: Which convention Converse follows for cached input tokens. **Measured, not
#: assumed** — against the API on 2026-08-28, in eu-south-1:
#:
#:     inputTokens=10  outputTokens=4  totalTokens=12016
#:     cacheReadInputTokens=12002  cacheWriteInputTokens=0
#:
#: `total == input + output + cacheRead`, so the cached reads are **outside**
#: `inputTokens`: the Anthropic convention, and they are added rather than
#: subtracted. The two providers already in this workspace disagree on exactly
#: this — OpenAI counts them *inside* `prompt_tokens` — and the difference is
#: money in the direction of good news, which is why this was measured instead
#: of inferred from the field names (friction 25).
#:
#: The live test in `test_bedrock_judge.py` re-measures it and fails loudly if
#: this constant ever stops matching the API.
CACHE_READS_ARE_INSIDE_INPUT_TOKENS = False

#: Any ARN, in any partition. Deliberately greedy to the first whitespace or
#: quote: an ARN's own separators are all inside it.
ARN_RE = re.compile(r"arn:aws[a-z0-9-]*:[^\s\"']+")

#: A bare account id, for the messages that name one without an ARN around it.
#: Twelve digits is a shape nothing else in an AWS error has — a token count is
#: never twelve digits, and a model id has none.
ACCOUNT_RE = re.compile(r"\b\d{12}\b")


class BedrockCallFailed(RuntimeError):
    """A Converse call that failed, with the account scrubbed out of the message.

    The original exception is kept as `__cause__` — in-process, for a debugger —
    while what travels into a `Verdict.reason` is the scrubbed text.
    """


def scrub(text: str) -> str:
    """ARNs and account ids out of a message that is about to be recorded."""
    return ACCOUNT_RE.sub("<account>", ARN_RE.sub("<arn>", text))


#: The sentence for a region nobody configured: the argument, the variable
#: and the client that each fix it.
NO_REGION = (
    "no AWS region: the environment and the profile gave none. Pass `region=` "
    "to the target, set AWS_DEFAULT_REGION, or pass a `client=` that already "
    "has one — the region is not a detail here, it is what the price list is "
    "chosen by. A region written in the shared credentials file is not read: "
    "write it in the config file"
)


#: The path `configured_region` gives botocore for the shared credentials
#: file: empty, so no file is found there and none is opened. (#1176)
NO_CREDENTIALS_FILE = ""


def configured_region(region: str | None) -> str:
    """The region a client built now would have, read without building one and
    without opening the shared credentials file.

    `region` where it is given. Otherwise botocore's own chain for the region,
    on a session of its own: what a suite set on boto3's default session with
    `boto3.setup_default_session`, then `AWS_DEFAULT_REGION`, then the
    profile's `region` in the config file (`botocore/configprovider.py`, the
    `region` row). Where nothing gives one, the sentence names what fixes it.

    **The credentials file is pointed at nothing.** Measured at botocore
    1.44.23: reading the profile's `region` builds the session's whole
    configuration, `Session.full_config`, which opens the shared credentials
    file, `~/.aws/credentials`, and parses it for its profile names. So loading
    a suite opened that file, and with it every key in it, for a command that
    calls nothing. Here `credentials_file` is set to `NO_CREDENTIALS_FILE`, the
    empty path, which botocore does not find as a file (`raw_config_parse`
    asks `os.path.isfile` first), so it opens none. A `region`
    written in the credentials file and nowhere else is then not read: write it
    in the config file, or in `AWS_DEFAULT_REGION`, or pass `region=`. The
    config file is still opened where no variable names the region, because
    that is where the profile's region is. (#1176)

    **And so a profile written only in the credentials file is not found.**
    botocore raises `ProfileNotFound` for it, and here it is a region nobody
    gave, refused with the same sentence. Where a variable names the region,
    the profile is never looked up.
    """
    if region is not None:
        return region
    import boto3  # pyright: ignore[reportMissingTypeStubs]
    from botocore.exceptions import (  # pyright: ignore[reportMissingTypeStubs]
        ProfileNotFound,
    )
    from botocore.session import (  # pyright: ignore[reportMissingTypeStubs]
        Session,
    )

    session: Any = cast("Any", Session)()
    # What a suite set on boto3's default session — a profile, a region, a
    # config file — is carried over, so the region is the one `boto3.client`
    # would be built in, with the credentials file left out.
    default: Any = boto3.DEFAULT_SESSION
    if default is not None:
        carried = cast("dict[str, object]", default._session.instance_variables())
        for name, value in carried.items():
            session.set_config_variable(name, value)
    session.set_config_variable("credentials_file", NO_CREDENTIALS_FILE)
    try:
        found: object = session.get_config_variable("region")
    except ProfileNotFound as exc:
        raise ValueError(NO_REGION) from exc
    if not isinstance(found, str) or not found:
        raise ValueError(NO_REGION)
    return found


def build_client(region: str | None) -> Any:
    """A `bedrock-runtime` client, region from the argument or from the chain.

    `region_name=None` lets botocore resolve it from `AWS_DEFAULT_REGION`, then
    the profile, as `configured_region` reads it. When it cannot, botocore
    raises at construction, and that is turned into a sentence naming the
    argument that fixes it. `BedrockChat` passes the region it resolved, so the
    client is built in the region the price list was chosen by.
    """
    # boto3 ships no type information — the same upstream limitation the
    # jsonschema call site in the core carries, and the same remedy: name it
    # here rather than loosen the checker for the whole package.
    import boto3  # pyright: ignore[reportMissingTypeStubs]
    from botocore.exceptions import (  # pyright: ignore[reportMissingTypeStubs]
        NoRegionError,
    )

    try:
        # `cast` rather than an annotation: an untyped SDK yields `Unknown`, and
        # `Any | Unknown` is still partially unknown under strict.
        return cast(
            "Any",
            boto3.client(  # pyright: ignore[reportUnknownMemberType]
                "bedrock-runtime", region_name=region
            ),
        )
    except NoRegionError as exc:
        raise ValueError(NO_REGION) from exc


def resolve_region(client: Any) -> str:
    """The region the client actually has, which is the one that will be billed.

    Read from the client rather than defaulted, because a default would price a
    call at a region nobody made it in. **What was priced is what was called.**
    """
    region = getattr(getattr(client, "meta", None), "region_name", None)
    if not region:
        raise ValueError(
            "the client carries no region (`client.meta.region_name` is empty), "
            "so there is no price list to choose and no way to say where the "
            "call went. Pass `region=`, or a client built with one"
        )
    return str(region)


def _blocks(reply: Mapping[str, Any]) -> Sequence[Any]:
    """The assistant message's content blocks, or a refusal to guess.

    Shared by `text_of` and `tools_of` so that a reply this plugin cannot read
    fails once, with one sentence, rather than differently depending on which
    half asked.
    """
    output = reply.get("output")
    if not isinstance(output, Mapping):
        raise ValueError("the reply carries no `output`: there is nothing to judge")
    # `isinstance` against a bare `Mapping` narrows to `Mapping[Unknown, Unknown]`:
    # the check is real, the parameters are what the cast puts back.
    message = cast("Mapping[str, Any]", output).get("message")
    if not isinstance(message, Mapping):
        raise ValueError("the reply carries no `output.message`")
    return cast("Mapping[str, Any]", message).get("content") or ()


def text_of(reply: Mapping[str, Any]) -> str:
    """Only the text blocks of the assistant message.

    A Converse content block may be `toolUse` or `reasoningContent`, neither of
    which has a `text` key. Joining them in would put a repr — or the model's
    private reasoning — into the output the assertions read. Since ADR 0004 §6
    the `toolUse` blocks are not lost by being skipped here: `tools_of` reads
    their names into the record, which is what makes a trajectory assertable.
    """
    return "".join(
        str(cast("Mapping[str, Any]", block)["text"])
        for block in _blocks(reply)
        if isinstance(block, Mapping) and "text" in block
    )


def tools_of(reply: Mapping[str, Any]) -> tuple[str | None, ...]:
    """The tools the model asked for, in the order it asked.

    Never `None`: Converse always reports the assistant message's blocks, so an
    empty tuple here is the model calling nothing rather than nobody reporting.
    A call Converse did not name is `None` at its position, by `_name_of`.
    """
    return tuple(
        _name_of(cast("Mapping[str, Any]", block["toolUse"]))
        for block in _blocks(reply)
        if isinstance(block, Mapping) and "toolUse" in block
    )


def _name_of(use: Mapping[str, Any]) -> str | None:
    """The tool a `toolUse` names, or `None` where it names none.

    The service model lists `name` as required, and botocore does not validate
    an output: a server that leaves it out, or sends `null` — which the parser
    drops — reaches here with no key at all. `""` is not a name either. That
    call used to build `ToolCall(tool="")`, which raised and errored the whole
    case, the named calls beside it included; it is now recorded as a call the
    provider did not name. (ADR 0018 §1, amended 2026-09-17)
    """
    name = use.get("name")
    return name if isinstance(name, str) and name else None


def tool_calls_of(reply: Mapping[str, Any]) -> tuple[ToolCall, ...]:
    """The calls with their arguments, and what Converse reports about each.

    **A `toolUse` block** is a tool the application runs after the reply: its
    status and result are both `not_reported`, never an invented `success`.

    **A `toolUse` of type `server_tool_use`** may have its `toolResult` in the
    same output, joined by `toolUseId`. Read from botocore's service model and
    not yet from a real reply:

    - `status: "error"` — recorded with the **error text** as the result. It is
      the only diagnostic the call produces; Converse carries content where the
      other two providers carry a code, and without it a failure would read as
      an unexplained one. It rides under `MAX_RECORDED_CHARS` like everything
      else in the entry.
    - `status: "success"` — `result_absence="not_recorded"`: the payload is
      bulk, and bulk is the criterion, not category.
    - no `status` — AWS documents it for Nova and Claude 3 and 4 only, so the
      status is `not_reported`, and the content, which cannot be told apart
      from a payload, is `not_recorded`.

    A server call with no result in the output reports neither. (ADR 0018 §1,
    amended 2026-09-15)
    """
    blocks = _blocks(reply)
    outcomes: dict[str, Mapping[str, Any]] = {}
    for block in blocks:
        if isinstance(block, Mapping):
            found = cast("Mapping[str, Any]", block).get("toolResult")
            if isinstance(found, Mapping):
                result = cast("Mapping[str, Any]", found)
                outcomes[str(result.get("toolUseId", ""))] = result
    calls: list[ToolCall] = []
    for block in blocks:
        if not isinstance(block, Mapping) or "toolUse" not in block:
            continue
        use = cast("Mapping[str, Any]", cast("Mapping[str, Any]", block)["toolUse"])
        name = _name_of(use)
        arguments = _arguments(use.get("input"))
        outcome = (
            outcomes.get(str(use.get("toolUseId", "")))
            if use.get("type") == "server_tool_use"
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
        elif outcome.get("status") == "error":
            text = _error_text(outcome)
            calls.append(
                ToolCall(
                    tool=name,
                    arguments=arguments,
                    status="error",
                    result=text,
                    result_absence="not_reported" if text is None else None,
                )
            )
        else:
            calls.append(
                ToolCall(
                    tool=name,
                    arguments=arguments,
                    status=(
                        "success"
                        if outcome.get("status") == "success"
                        else "not_reported"
                    ),
                    result_absence="not_recorded",
                )
            )
    return tuple(calls)


def _arguments(value: object) -> Mapping[str, object] | str | None:
    """A Converse `Document` is any JSON value; an object passes through, and
    anything else is written as canonical JSON rather than dropped."""
    if value is None:
        return None
    if isinstance(value, Mapping):
        return cast("Mapping[str, object]", value)
    return json.dumps(
        canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def _error_text(outcome: Mapping[str, Any]) -> str | None:
    """The error's own words: the `text` blocks, and `json` ones as canonical
    JSON, in order. `None` where the provider said it failed and said nothing
    more."""
    parts: list[str] = []
    for item in cast("Sequence[object]", outcome.get("content") or ()):
        if not isinstance(item, Mapping):
            continue
        entry = cast("Mapping[str, Any]", item)
        if isinstance(entry.get("text"), str):
            parts.append(str(entry["text"]))
        elif "json" in entry:
            parts.append(
                json.dumps(
                    canonical(entry["json"]),
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                )
            )
    return "\n".join(parts) or None


def completion_of(reply: Mapping[str, Any], model: str, pricing: Pricing) -> Completion:
    """One Converse reply, as the record `_complete` returns (ADR 0004 §6).

    **No `model`, and none invented.** Converse answers with `output`,
    `stopReason`, `usage`, `metrics`, `additionalModelResponseFields`, `trace`,
    `performanceConfig` and `serviceTier` — there is no model id anywhere in it,
    resolved or otherwise, and no fingerprint either. So on the one provider
    where an *inference profile* makes the gap widest, the record degrades to
    nothing stated.

    Copying the requested `modelId` in here would manufacture the single fact
    ADR 0005 §9 exists to obtain, and would manufacture it identically whether
    or not the profile had moved underneath. Absent is the honest answer and it
    is the answer this returns.
    """
    finish, raw = finish_of(str(reply.get("stopReason") or "") or None, FINISH)
    usage = usage_of(reply, model, pricing)
    return Completion(
        text=text_of(reply),
        usage=usage,
        finish=finish,
        finish_raw=raw,
        tools=tools_of(reply),
        tool_calls=tool_calls_of(reply),
        # Counts not read already say the cost is not known, and the core
        # refuses the two together. (#629)
        unpriced=None if usage is None else unpriced_of(reply, model),
    )


def unpriced_of(reply: Mapping[str, Any], model: str) -> str | None:
    """Why this reply's cost cannot be computed, though its counts were read,
    or `None` where it can: a cache write at a TTL this list cannot price.

    It was a refusal (#368), resting on there being no way to say *this
    cannot be priced*. There is one now, `Completion.unpriced`, and the call is
    counted with its tokens and without a cost (ADR 0004 §8.4). **Scrubbed
    here**, like every refusal this plugin raises: the model is quoted, and an
    application inference profile is an ARN carrying the customer's account.
    The sentence reaches the person who ran the command, and a `CostBudget`'s
    reason in the run file.
    """
    raw_usage = reply.get("usage")
    if not isinstance(raw_usage, Mapping):
        return None
    sentence = _unpriced_writes(cast("Mapping[str, Any]", raw_usage), model)
    return None if sentence is None else scrub(sentence)


def usage_of(reply: Mapping[str, Any], model: str, pricing: Pricing) -> Usage | None:
    """Tokens out of a Converse reply.

    Cached reads are reported **outside** `inputTokens` — measured against the
    API on 2026-08-28, where a call answering from a warm cache reported
    `inputTokens=10` beside `cacheReadInputTokens=12002` and a `totalTokens` of
    12016, which is the sum of the three. So they are added, not subtracted:
    the Anthropic convention, and the opposite of OpenAI's.

    `CACHE_READS_ARE_INSIDE_INPUT_TOKENS` keeps that answer in one place, so a
    provider that changes its mind is a one-line change and not an archaeology
    exercise.

    **`None` where a count it needs was not reported** (#629): the call is on
    the line, and its tokens and cost are not. A reply with no usage block used
    to be refused, and its case errored over a call that answered; it is now
    judged. `inputTokens` and `outputTokens` are required in the service
    model's `TokenUsage`, so either one absent is a rename or a reply that does
    not follow it, and reading it as `0` would price the call at nothing. The
    core cannot hold one count apart, so the counts that were read go with it.
    The cache members are optional, and one the reply omits is `0`: there was
    nothing to count.

    **A model declared `free()` reads a missing usage block as zero.** `free()`
    is your declaration that the model is billed by the hour rather than by the
    token, so it is the rule's second half: a count omitted by declaration
    means there was nothing to count.

    **A 1-hour cache write is counted, and not priced.** `cacheDetails`
    splits the writes by TTL, and AWS bills the 1-hour write at 1.6x the
    5-minute one. `Usage` has one write count with one rate behind it, so
    pricing those tokens at the 5-minute rate would report a run as cheaper
    than it was. The counts are read as they are, and `unpriced_of` says the
    reply cannot be priced, as it does for a TTL this plugin has never seen. A
    reply with no `cacheDetails` is read as before. (#368; ADR 0004 §8.4)
    """
    raw_usage = reply.get("usage")
    if not isinstance(raw_usage, Mapping):
        if _is_free(model, pricing):
            return Usage(input_tokens=0, output_tokens=0)
        return None
    usage = cast("Mapping[str, Any]", raw_usage)
    # Read for its shape: a malformed `cacheDetails` is still refused.
    _unpriced_writes(usage, model)
    reported_input = _required(usage, "inputTokens")
    output_tokens = _required(usage, "outputTokens")
    if reported_input is None or output_tokens is None:
        return None
    cache_read = _count(usage, "cacheReadInputTokens")
    cache_write = _count(usage, "cacheWriteInputTokens")
    input_tokens = (
        max(reported_input - cache_read, 0)
        if CACHE_READS_ARE_INSIDE_INPUT_TOKENS
        else reported_input
    )
    return Usage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
    )


def _unpriced_writes(usage: Mapping[str, Any], model: str) -> str | None:
    """The sentence for writes `cacheDetails` reports at a TTL this list cannot
    price, or `None`; a `cacheDetails` of the wrong shape is refused."""
    details: object = usage.get("cacheDetails") or []
    if not isinstance(details, list):
        raise ValueError("usage.cacheDetails is not a list of cache writes")
    for detail in cast("list[Any]", details):
        if not isinstance(detail, Mapping):
            raise ValueError("usage.cacheDetails holds an entry that is not a record")
        entry = cast("Mapping[str, Any]", detail)
        tokens = _count(entry, "inputTokens")
        if not tokens or entry.get("ttl") == "5m":
            continue
        ttl = "1h" if entry.get("ttl") == "1h" else "an unknown TTL"
        return (
            f"model {model!r} wrote {tokens} tokens to the cache at {ttl}, and "
            "this price list has one cache-write rate, the 5-minute one. Use "
            "the 5-minute cache: a 1-hour write has no rate in digline yet (#368)"
        )
    return None


def _required(usage: Mapping[str, Any], key: str) -> int | None:
    """A count the service model declares required, or `None` where the reply
    lacks it: absent and `null` are the same answer, a `0` read is a
    measurement, and a value that is not a count is refused, as `_count`
    refuses it."""
    if usage.get(key) is None:
        return None
    return _count(usage, key)


def _count(usage: Mapping[str, Any], key: str) -> int:
    value = usage.get(key, 0) or 0
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"usage.{key} is {value!r}, which is not a token count")
    return int(value)


def _is_free(model: str, pricing: Pricing) -> bool:
    price = pricing.per_model.get(model)
    return price is not None and not any(
        (
            price.input_per_mtok,
            price.output_per_mtok,
            price.cache_read_per_mtok,
            price.cache_write_per_mtok,
        )
    )


class BedrockChat:
    """A `bedrock-runtime` client with its region resolved, and one Converse call.

    Held by the target and by both judges, so the region, the price list and the
    scrubbing are decided once for the whole package rather than three times.

    The region is resolved at construction and the client is built on first
    use, by `client` or by `build`, in that region. A client handed in is used
    as it is, and its region is read off it. (#1176)
    """

    def __init__(self, *, region: str | None = None, client: Any = None) -> None:
        self._client: Any = client
        #: Resolved **now**, at construction. Read-only on purpose: what was
        #: priced is what was called, and a region that could be reassigned
        #: after the price list was chosen would break that sentence quietly.
        self._region = (
            configured_region(region) if client is None else resolve_region(client)
        )
        if region is not None and region != self._region:
            raise ValueError(
                f"the client is in {self._region!r} but `region={region!r}` was "
                "asked for: two answers to where the call goes is one too many"
            )

    @property
    def region(self) -> str:
        return self._region

    @property
    def client(self) -> Any:
        """The client, built here the first time it is asked for, in the
        region resolved at construction."""
        if self._client is None:
            self._client = build_client(self._region)
        return self._client

    def build(self) -> None:
        """Build the client now, if it is not built: what `preflight` asks, so
        a client that cannot be built fails before the first paid call."""
        _ = self.client

    def __repr__(self) -> str:
        """Region only. No session, no credentials, no client repr."""
        return f"{type(self).__name__}(region={self._region!r})"

    def complete(
        self,
        *,
        model: str,
        prompt: str,
        system: str | None,
        max_tokens: int,
        pricing: Pricing,
        temperature: float | None = None,
        additional_request_fields: Mapping[str, Any] | None = None,
    ) -> Completion:
        """One Converse call, as the record `_complete` returns (ADR 0004 §6)."""
        inference: dict[str, Any] = {"maxTokens": max_tokens}
        if temperature is not None:
            inference["temperature"] = temperature
        request: dict[str, Any] = {
            "modelId": model,
            "messages": [{"role": "user", "content": [{"text": prompt}]}],
            "inferenceConfig": inference,
        }
        if system is not None:
            request["system"] = [{"text": system}]
        if additional_request_fields:
            request["additionalModelRequestFields"] = dict(additional_request_fields)

        try:
            reply = self.client.converse(**request)
        except Exception as exc:
            # Broad on purpose, and it is the scrub that justifies it: every
            # botocore failure — `ClientError`, `EndpointConnectionError`, a
            # throttle — carries a message that the driver will quote into a
            # committed artifact, and they do not share a base class worth
            # naming. The original stays on `__cause__` for a debugger.
            raise BedrockCallFailed(f"{type(exc).__name__}: {scrub(str(exc))}") from exc

        try:
            return completion_of(reply, model, pricing)
        except (UnknownModelError, ValueError) as exc:
            # The same scrub, for the same reason, and outside the `try` above
            # only because reading a reply is not calling the API. The model is
            # quoted in these refusals, and an application inference profile is
            # an ARN carrying the customer's account: before this scrub it reached
            # every verdict's reason and the run file in clear. The class is
            # kept, so a refusal is still classified as the one it is.
            # (SECURITY.md, *Defects in a released package, declared*)
            raise type(exc)(scrub(str(exc))) from exc
