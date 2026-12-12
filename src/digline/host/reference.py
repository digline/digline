"""Whether the reference in force still stands for the suite in force, asked
of its document alone.

`runs/` is ignored by git and `baselines/` is committed, so in a fresh clone
or on a CI runner the reference is there and its run never is. `promote
--check` asks of a run whether a promotion would be accepted; this asks of the
reference whether it still stands, reading no run and calling no target, and
says on every reference what it could not ask. (ADR 0086)

The reference is read by the caller, with `read_baseline` (through
`need_baseline`), which the store's protocol already has. Here the touching of
the world is done: the target loaded, never called, for its declared price and
for the files it answers; the declared files read as they are now, for their
digests. The conditions are the store's and the shape is the wire's.
"""

from __future__ import annotations

from pathlib import Path

from digline.core.pins import pins_held
from digline.core.run import Artifact, Run
from digline.host.artifacts import read_artifacts, read_pinned
from digline.host.loader import Loaded
from digline.host.promotion import target_for
from digline.run import price_digest_of
from digline.store.promotion import reference_conditions
from digline.wire.reference import ReferenceCheck, reference_check

__all__ = ["check_reference"]


def check_reference(
    loaded: Loaded,
    reference: Run,
    *,
    target: str | None,
    suite_spec: str,
    base: Path,
    root: Path,
) -> ReferenceCheck:
    """`reference` held against `loaded`'s suite, as `digline reference`
    prints it.

    `target` is the `--target` spec, as `promote` takes it: the configuration
    hash in force is over its declared price. `base` is the suite file's
    directory and `root` the perimeter, as `digline run` reads the declared
    files against them; they are read only where the suite declares a file
    not to change, and refused as a run refuses them. A pin only the
    reference declares needs no file read: it is gone or withdrawn, and
    either alone moves nothing.

    A projection is held without the suite's declaration, whose case ids are
    in clear where the reference's are tokens, and a redacted reference has no
    digest to hold the files against: what neither can be asked, the check
    says it did not ask. (ADR 0086 §3)
    """
    suite = loaded.suite
    chosen = target_for(loaded, target, suite_spec)
    config_hash = suite.config_hash(
        pricing="" if chosen is None else price_digest_of(chosen)
    )
    pins = None
    if not reference.redacted:
        now: dict[str, Artifact] = {}
        pinned: tuple[str, ...] = ()
        if suite.pinned:
            now = read_artifacts(suite, chosen, base, root=root)
            pinned = read_pinned(suite, base, root=root, artifacts=now)
        pins = pins_held(reference.artifacts, reference.pinned, now, pinned)
    asked = reference_conditions(
        reference,
        config_hash,
        declared=None if reference.projected else suite.declared(),
        pins=pins,
    )
    return reference_check(reference, asked)
