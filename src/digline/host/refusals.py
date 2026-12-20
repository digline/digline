"""Every exception digline defines, sorted into refusals and everything else.

**A refusal** is raised on purpose and carries a sentence written for a reader:
a crossed perimeter, a moved configuration, a document that is not a run. A
front end shows it and exits on it. **Anything else** that reaches a front end
is a bug, and travels as one.

The list exists because a front end catches refusals by naming them, and a
name nobody added is a refusal that reaches the user as a traceback. 0.19.2
added two, `SuiteMismatchError` to the store and `DocumentRefusedError` to the
core, and the tuple `digline view` catches on its one route that writes never
learned either: a promotion there was written and then answered with a closed
connection. So the list is not the guard. `tests/test_refusals.py` is:
it walks every module under `digline` and fails on any exception class that is
in neither table below, which is what turns *a type somebody added* into *a type
somebody classified*.

Here in `host` because it is the lowest layer that can import every type it
lists — `targets` raises two of them, and nothing below `host` may import
`targets`. Both front ends already import `host`.
"""

from __future__ import annotations

from collections.abc import Mapping

from digline.core.asked import UnpairableRunError
from digline.core.assertions import AssertionShapeError
from digline.core.compare import DifferentRegimesError, DifferentTenantsError
from digline.core.diff import DifferentJudgesError, DifferentSuitesError
from digline.core.projection import ProjectionRefusedError
from digline.core.recording import RecordingRefusedError
from digline.core.refused import RefusedError
from digline.core.resolution import (
    DuplicateNameError,
    IncoherentRowsError,
    NothingResolvedError,
    NotProjectedError,
    UnresolvedConfigError,
    WrongKindError,
    WrongRowError,
)
from digline.core.run import CrossingRefusedError, DocumentRefusedError
from digline.core.types import UnidentifiedVerdictError
from digline.host.errors import UsageError
from digline.host.layout import ManyRootsError
from digline.recorder import RecorderStartError
from digline.run.driver import CostCeilingReached, TargetShapeError
from digline.run.replay import ReplayError
from digline.store.migrate import NonAdditiveError
from digline.store.protocol import (
    AcceptanceRefusedError,
    BaselineMovedError,
    CasesChangedError,
    ConfigMismatchError,
    ContradictedRunError,
    DirectoryUnreadableError,
    ErroredRunError,
    ExclusionRefusedError,
    JournalBusyError,
    JournalRefusedError,
    KeylessRunError,
    MisfiledRunError,
    NotAReferenceError,
    NothingJudgedError,
    PartialMeasurementError,
    PathRefusedError,
    PromotedRunError,
    RegisterRefusedError,
    ReplayedRunError,
    RunNotFoundError,
    SuiteMismatchError,
    TenantMismatchError,
    UnacceptedPinsError,
    UncalibratedRunError,
)
from digline.targets.pricing import UnknownModelError
from digline.targets.registry import ProviderNotFound

__all__ = ["NOT_REFUSALS", "REFUSALS", "SAID_ALONE"]

#: Every refusal digline raises deliberately, by layer. A subclass is listed
#: beside its parent rather than left to be caught through it: the rule is that
#: every class is *classified*, and a class covered by accident is not.
REFUSALS: tuple[type[Exception], ...] = (
    # core
    RefusedError,
    CrossingRefusedError,
    AssertionShapeError,
    DifferentSuitesError,
    DifferentJudgesError,
    DifferentRegimesError,
    DifferentTenantsError,
    UnpairableRunError,
    DocumentRefusedError,
    RecordingRefusedError,
    RecorderStartError,
    ProjectionRefusedError,
    NotProjectedError,
    NothingResolvedError,
    DuplicateNameError,
    IncoherentRowsError,
    WrongKindError,
    WrongRowError,
    UnresolvedConfigError,
    UnidentifiedVerdictError,
    # store
    ConfigMismatchError,
    ErroredRunError,
    PartialMeasurementError,
    ReplayedRunError,
    UncalibratedRunError,
    ContradictedRunError,
    CasesChangedError,
    ExclusionRefusedError,
    AcceptanceRefusedError,
    NothingJudgedError,
    TenantMismatchError,
    SuiteMismatchError,
    MisfiledRunError,
    KeylessRunError,
    NotAReferenceError,
    BaselineMovedError,
    UnacceptedPinsError,
    PromotedRunError,
    PathRefusedError,
    RunNotFoundError,
    DirectoryUnreadableError,
    RegisterRefusedError,
    JournalRefusedError,
    JournalBusyError,
    NonAdditiveError,
    # run
    ReplayError,
    TargetShapeError,
    CostCeilingReached,
    # targets
    UnknownModelError,
    ProviderNotFound,
    # host
    UsageError,
    ManyRootsError,
)

#: The refusals a front end says as their sentence alone, without the class's
#: name in front: the sentence is written for the person who ran the command,
#: and a Python class name is not a word of theirs. Every other refusal still
#: carries its name, which `docs/` quotes. (P-1588)
SAID_ALONE: tuple[type[Exception], ...] = (ContradictedRunError, UnpairableRunError)

#: The exception classes that are not refusals, by qualified name, each with the
#: reason it never reaches a front end. By name rather than by type because one
#: of them is private to its module, and importing it here to classify it would
#: be the one reason anybody outside that module ever named it.
NOT_REFUSALS: Mapping[str, str] = {
    "digline.core.protocols.JudgeAbstained": (
        "a judge's declared abstention: the assertion catches it and records the "
        "judge's sentence as the verdict's reason (ADR 0004 §7.4)"
    ),
    "digline.core.protocols.JudgePriceRaised": (
        "a judge that answered and whose price raised: the assertion catches it "
        "and records what failed as the verdict's reason (ADR 0004 §8.6)"
    ),
    "digline.store.file_store._MalformedLine": (
        "private to the register reader, which re-raises it as "
        "RegisterRefusedError naming the line"
    ),
    "digline.host.proxy._StreamError": (
        "private to the proxy, raised and caught inside the handler of one "
        "call, which counts it `stream error`: the application already has "
        "the provider's own error, in the stream it was passed"
    ),
}
