"""The files a suite declares not to change, held against what a reference
recorded of them, without a run.

`compare` answers this question between two runs, from the artifacts each one
recorded (ADR 0029). A reference read without its run has one side only: the
other is the files as they are now, which the host reads and hands in as
digests. The reading is `compare`'s, kept here rule for rule so the two cannot
answer differently about the same files:

- a path the suite pins now, recorded by the reference with another digest,
  **moved**;
- a path the suite pins now and the reference never recorded has **no
  reference**, and moves nothing on its own;
- a path the reference pinned that the suite neither pins nor holds now is
  **gone**, and moves nothing on its own either;
- a path gone beside a path with no reference is a pin **lost**: nothing says
  whether one became the other (ADR 0051 §3).

A digest withheld on either side is not compared, and that is the caller's to
say: a redacted reference, a projection among them, has no digest to give.
(ADR 0086 §2)
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from digline.core.run import Artifact

__all__ = ["PinsHeld", "pins_held"]


@dataclass(frozen=True, slots=True)
class PinsHeld:
    """What a reference's record of the pinned files says of the files now.

    The paths are sorted. `compared` are the paths pinned now that the
    reference recorded with a digest, `moved` the ones among them whose digest
    differs; `unreferenced` and `gone` as the module docstring says.
    `declared` is whether either side declares a file not to change at all,
    compared or not.
    """

    compared: tuple[str, ...] = ()
    moved: tuple[str, ...] = ()
    unreferenced: tuple[str, ...] = ()
    gone: tuple[str, ...] = ()
    declared: bool = False

    @property
    def lost(self) -> bool:
        """A path gone beside a path with no reference, as `compare` reads
        `pinned_lost`."""
        return bool(self.gone) and bool(self.unreferenced)

    @property
    def holds(self) -> bool:
        """Nothing moved and nothing was lost: the two facts that make a
        comparison exit 2, and so the two a reference does not stand under."""
        return not self.moved and not self.lost

    @property
    def implicated(self) -> tuple[str, ...]:
        """The paths a promotion would have to accept by name, sorted: the
        moved ones, and both halves of a lost pin."""
        lost = (*self.gone, *self.unreferenced) if self.lost else ()
        return tuple(sorted({*self.moved, *lost}))


def pins_held(
    recorded: Mapping[str, Artifact],
    recorded_pinned: Collection[str],
    now: Mapping[str, Artifact],
    pinned: Collection[str],
) -> PinsHeld:
    """`recorded` and `recorded_pinned` are the reference's artifacts and
    pins; `now` and `pinned` the files the suite declares, as read now, and
    the ones it pins. A path withheld on either side is left out of every
    field: it was not compared."""
    compared: list[str] = []
    moved: list[str] = []
    unreferenced: list[str] = []
    for path in sorted(set(pinned)):
        then = recorded.get(path)
        current = now.get(path)
        if then is None:
            unreferenced.append(path)
            continue
        if then.withheld or current is None or current.withheld:
            continue
        compared.append(path)
        if then.sha != current.sha:
            moved.append(path)
    gone = sorted(
        path for path in set(recorded_pinned) if path not in pinned and path not in now
    )
    return PinsHeld(
        compared=tuple(compared),
        moved=tuple(moved),
        unreferenced=tuple(unreferenced),
        gone=tuple(gone),
        declared=bool(recorded_pinned) or bool(pinned),
    )
