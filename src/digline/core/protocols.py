"""Core abstractions. Protocols only: the core does not implement anything that
touches the outside world, it receives it injected.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from typing import Protocol, runtime_checkable

from digline.core.types import (
    ClaimReply,
    ConfigValue,
    EvaluatorInputs,
    JudgeReply,
    OutputKind,
    Verdict,
)

__all__ = [
    "AroundTarget",
    "Assertion",
    "AsyncJudge",
    "ClaimJudge",
    "DeclaresPrice",
    "HasConfig",
    "LearnsConfig",
    "Judge",
    "JudgeAbstained",
]


class AroundTarget[R](Protocol):
    """What `execute()` enters around each call of the target, and only that
    call. (ADR 0060 §3)

    Called once per call, it gives a context manager; entering it gives
    `settle`, which the driver applies to the response the target returned,
    before the assertions read it. The manager is left before they run, so
    nothing an assertion's judge calls is inside it.

    A protocol and not a function the driver knows, because what settles a
    response lives above the driver: `digline.host` passes
    `digline.recorder.collecting`, which reads the calls a wrapped client made
    with the plugins' code, and the driver imports nothing from up there.
    """

    def __call__(self) -> AbstractContextManager[Callable[[R], R]]: ...


@runtime_checkable
class DeclaresPrice(Protocol):
    """A target whose price for its own model can enter the suite's identity.

    Asked for, never required, like `HasConfig`: a plain function or an
    `HttpTarget` declares no price and contributes nothing to `config_hash`.
    `price_digest` is empty unless the price was **declared** by the suite —
    a plugin's shipped list is the plugin's, and a plugin release must not
    unpromote a baseline. (ADR 0022 §3, §4)
    """

    @property
    def price_digest(self) -> str:
        """The digest of the declared price, or `""` when none was declared."""
        ...


@runtime_checkable
class HasConfig(Protocol):
    """Something that can say what it was configured to do.

    Asked for, never required — the same family as `Preflight` and
    `HasArtifacts` on the driver side. A `Target` is any callable and a `Judge`
    may be a two-line function in a test; making this a member of either
    protocol would stop both from being what they are. What declares nothing
    records nothing, and absent is not a change (ADR 0005 §6).

    `provider` and `model` are present whenever anything is: a configuration
    that cannot say who answered is not one.
    """

    @property
    def config(self) -> Mapping[str, ConfigValue]:
        """Flat, scalar, and only what was actually sent.

        A parameter left unset is **absent** rather than `None`: "we did not
        send it, the provider's default applied" and "we sent nothing for it"
        are different facts, and only absence states the first one honestly.
        """
        ...


@runtime_checkable
class LearnsConfig(Protocol):
    """A target whose `config` arrives in the answer, from the application it
    measures, and is not declared by the target itself. (ADR 0005 §8)

    Asked for, never required, like `HasConfig`. What it changes is what the run
    says of the configuration: that the measured party reported it, and which of
    its keys the suite had declared. Without it a configuration is recorded as
    one the target declared. (ADR 0084 §3.1, §4)
    """

    @property
    def config_reviewed(self) -> Sequence[str] | None:
        """The keys the suite declared, which the reported configuration had to
        agree with: empty where it declared none, so nobody reviewed it. `None`
        where this target reads no configuration from an answer."""
        ...


class JudgeAbstained(Exception):
    """Raised by a judge that has read the output and cannot score it.

    **An answer, not a failure.** A judge that raises anything else has broken;
    a judge that raises this has *declined*, deliberately and with a sentence
    saying why — which is the difference between *my thermometer broke* and
    *this cannot be measured*. The assertion catches it before the handler that
    reports a raise, and records the judge's own sentence as the reason.

    It is an exception rather than a wider reply for two reasons stated in
    ADR 0004 §7.4: a `score: float | None` would make the score optional for
    every consumer in order to express a rare state, and the first consumer to
    forget the `None` would read a declining as a zero; and a union return type
    would change the `Judge` protocol's signature, so every hand-written judge
    would stop satisfying it until its annotation was edited. An exception is
    invisible to a judge that never raises it.

    It lives here rather than in `digline.targets` because the **assertion**
    catches it and the core may not import the layer above it. A plugin, or a
    judge somebody wrote by hand, imports it from `digline.core`.

    The message is the judge's reason, so `str(exc)` is what a reader sees.
    (ADR 0004 §7)
    """


class JudgePriceRaised(Exception):
    """Raised by a judge that answered, when pricing its reply raised.

    **Not *the judge raised*.** The call answered and its counts are on the
    judge's line; what failed is the price list, which nobody declared unable
    to price this reply. So the check is `error` and says what failed, and the
    line says the call's cost is not known instead of reading as complete
    (ADR 0004 §8.6, measured on 2026-10-27).

    It lives here for `JudgeAbstained`'s reason: the assertion catches it, and
    the core may not import the layer above it. The message names the price's
    exception and quotes it, and the original stays on `__cause__`.
    """


@runtime_checkable
class Judge(Protocol):
    """The only I/O an assertion can reach, and the core does not supply it.

    The judge is injected: the core composes the judging prompt and validates
    the reply, but does not know who produces it. That is what keeps an
    assertion a pure function and the core free of I/O (fixed decision 1).

    In tests a fake judge is injected and `llm_rubric` becomes deterministic.
    """

    def __call__(self, prompt: str) -> JudgeReply: ...


@runtime_checkable
class ClaimJudge(Protocol):
    """A judge asked to decompose rather than to score.

    Separate from `Judge` because the two answer different questions and return
    different shapes. A `Judge` returns a score it decided; a `ClaimJudge`
    returns *what it found* — how many claims the output makes and how many of
    them the context supports — and the core does the division. That keeps the
    one piece of arithmetic in the one place that can be tested.
    """

    def __call__(self, prompt: str) -> ClaimReply: ...


@runtime_checkable
class AsyncJudge(Protocol):
    """Async variant, declared but not yet used.

    The online driver cannot score a stream of production responses with a
    blocking judge. Whether that becomes a parallel protocol or a single `async`
    protocol with a sync adapter is deferred to the ADR that introduces
    `digline.online`. What is recorded here is only that the core must not
    rule it out, and that no assertion assumes judging is instantaneous.
    """

    async def __call__(self, prompt: str) -> JudgeReply: ...


class Assertion(Protocol):
    """A pure function from `EvaluatorInputs` to `Verdict`. No I/O beyond an
    injected dependency; callable without any runner.

    Members are declared as read-only properties rather than attributes: that is
    the form a `frozen=True` dataclass field satisfies structurally. Declaring
    them as mutable attributes would force implementations to give up
    immutability.
    """

    @property
    def name(self) -> str:
        """Human-facing label in the verdict, the baseline and the comparison.
        It must be stable: renaming it shows up in the diff as a `new` plus a
        `missing`. It is *not* what `compare()` pairs on — see `identity`."""
        ...

    @property
    def identity(self) -> str:
        """Fingerprint of this assertion's full configuration, used by
        `compare()` to pair a verdict with its counterpart in the baseline.

        It exists because pairing by position is wrong and wrong silently: with
        two `contains` on the same case, swapping their order would produce a
        fabricated `regressed` plus a fabricated `improved`, and removing the
        first of three would report the third as `missing` while comparing the
        second against the first's baseline. Identity has to come from what the
        assertion *is*, not from where it sits in a list.
        """
        ...

    @property
    def threshold(self) -> float: ...

    @property
    def tolerance(self) -> float | None:
        """The margin below which a difference from the baseline is noise rather
        than a regression. `None` where the check declares none, which every
        reading takes as `0`, and which `uncertain` alone tells from a `0`
        declared; explicit and mandatory for an LLM judgement, which is not
        reproducible. (#1062, ADR 0080 §2)"""
        ...

    @property
    def accepts(self) -> frozenset[OutputKind]:
        """The `Output` branches this assertion can judge. A branch it does not
        accept yields `status="error"`, never a silent conversion."""
        ...

    def __call__(self, inputs: EvaluatorInputs) -> Verdict: ...
