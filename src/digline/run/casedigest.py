"""The digest that says *these are the same cases*. (ADR 0017 §6.1)

`canonical()` was written to store a document and to name a check: it rounds a
float to six decimals and writes a type it does not know as the type's name.
Both are right there, and wrong here. Two cases a check can grade differently
would have one digest, and a killed run would be resumed over a case somebody
edited, keeping a verdict a new run does not give. (#1281)

So a number is written at every digit it has, and a value JSON has no word for
is written with its type and its exact value. `canonical()` does not move, and
neither does the digest of cases that hold JSON's values with numbers of six
decimals at most.

Private to `digline.run`: what is public is `Suite.cases_digest()`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field, is_dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from ipaddress import (
    IPv4Address,
    IPv4Interface,
    IPv4Network,
    IPv6Address,
    IPv6Interface,
    IPv6Network,
)
from pathlib import (
    PosixPath,
    PurePath,
    PurePosixPath,
    PureWindowsPath,
    WindowsPath,
)
from typing import Protocol, cast
from uuid import UUID
from zoneinfo import ZoneInfo

from digline.core.types import declared_fields

#: The types whose text is their exact value, the same in every process. The
#: type itself and never a subclass, which may hold more than its base writes.
#: A path is its text: what the file holds is not in it.
_ITS_TEXT: frozenset[type] = frozenset(
    {
        Decimal,
        Fraction,
        complex,
        UUID,
        PurePath,
        PurePosixPath,
        PureWindowsPath,
        PosixPath,
        WindowsPath,
        IPv4Address,
        IPv4Interface,
        IPv4Network,
        IPv6Address,
        IPv6Interface,
        IPv6Network,
    }
)


class _Identified(Protocol):
    @property
    def id(self) -> str: ...


@dataclass(frozen=True, slots=True)
class Untellable:
    """A value in a case that nothing can tell from another of its type.

    An object of a class digline does not know: its `repr` may hold a memory
    address, so two processes would write the same value differently, and its
    type's name is the same for all of them. A case that holds one can be run,
    and a result judged on it cannot be reused.
    """

    case_id: str
    at: str
    type_name: str

    def sentence(self) -> str:
        return (
            f"case {self.case_id!r} holds a value of type {self.type_name} at "
            f"{self.at}, and nothing written about it tells it from another "
            f"{self.type_name}, so whether the case is still the one that was "
            "judged cannot be known. Put in its place what the checks read of it: "
            "text, a number, a date, a path, or a dataclass of those"
        )


def cases_digest(cases: Sequence[_Identified]) -> str:
    """Sixteen hex characters over the cases, in the order they are declared."""
    plain: list[object] = []
    aside: list[object] = []
    for index, case in enumerate(cases):
        writer = _Writer()
        plain.append(writer.write(case, ""))
        aside.extend([index, *entry] for entry in writer.aside)
    return hashlib.sha256(_text(plain, aside).encode("utf-8")).hexdigest()[:16]


def exact_digest(value: object) -> str:
    """Sixteen hex characters over one value, by the rule the cases go by."""
    writer = _Writer()
    return hashlib.sha256(
        _text(writer.write(value, ""), writer.aside).encode("utf-8")
    ).hexdigest()[:16]


def untellable(cases: Iterable[_Identified]) -> Untellable | None:
    """The first value `cases_digest` cannot tell apart, or `None`."""
    for case in cases:
        writer = _Writer()
        writer.write(case, "")
        if writer.lost is not None:
            return Untellable(case.id, *writer.lost)
    return None


def _text(plain: object, aside: Sequence[object]) -> str:
    """What JSON can say, and after it what JSON cannot.

    Two parts rather than a tagged value in place, so that no text a suite
    declares can be read as the tag of something else. The second is absent
    where it is empty, which is what keeps the digest most suites had.
    """
    said = json.dumps(plain, sort_keys=True, separators=(",", ":"))
    if not aside:
        return said
    return f"{said}\n{json.dumps(aside, separators=(',', ':'))}"


@dataclass(slots=True)
class _Writer:
    """One case, reduced to what JSON can say and a list of what it cannot."""

    #: `[path, type, exact value]` for each value JSON has no word for.
    aside: list[list[object]] = field(default_factory=list[list[object]])
    #: Path and type name of the first value that cannot be told apart.
    lost: tuple[str, str] | None = None

    def write(self, value: object, at: str) -> object:
        # Before text and numbers, which a `StrEnum` and an `IntEnum` also are:
        # a member is its class, its name and what it stands for.
        if isinstance(value, Enum):
            kind = type(value).__qualname__
            stands_for = self._nested(cast(object, value.value), f"{at}.value")
            return self._beside(at, "enum", [kind, value.name, stands_for])
        if value is None or isinstance(value, bool | int | str):
            return value
        if isinstance(value, float):
            if math.isnan(value) or math.isinf(value):
                return self._beside(at, "float", str(value))
            return value
        if isinstance(value, bytes | bytearray):
            return self._beside(at, type(value).__name__, value.hex())
        if isinstance(value, Mapping):
            return self._mapping(cast(Mapping[object, object], value), at)
        if isinstance(value, AbstractSet):
            within = f"{at}, an element of a set,"
            held = cast(AbstractSet[object], value)
            return self._beside(
                at,
                type(cast(object, value)).__name__,
                # Sorted: a set's order is not stable across processes.
                sorted(self._nested(element, within) for element in held),
            )
        if isinstance(value, Sequence):
            items = cast(Sequence[object], value)
            return [self.write(item, f"{at}[{n}]") for n, item in enumerate(items)]
        if is_dataclass(value) and not isinstance(value, type):
            kind = type(value)
            if kind.__module__.partition(".")[0] != "digline":
                # The suite's own class: two with the same fields are two types.
                self._beside(at, "dataclass", kind.__qualname__)
            return {
                name: self.write(held, f"{at}.{name}" if at else name)
                for name, held in declared_fields(value).items()
            }
        if type(value) is re.Pattern:
            pattern = cast(re.Pattern[str] | re.Pattern[bytes], value)
            said = self._nested(pattern.pattern, at)
            return self._beside(at, "Pattern", [said, pattern.flags])
        exact = _exact(value)
        name = type(value).__name__
        if exact is None and type(value) in (datetime, time):
            # The moment can be written, and its zone is what cannot.
            at = f"{at}, its time zone,"
            name = type(cast(datetime | time, value).tzinfo).__name__
        if exact is None:
            if self.lost is None:
                self.lost = (at, name)
            return f"<{name}>"
        return self._beside(at, name, exact)

    def _beside(self, at: str, kind: str, exact: object) -> None:
        self.aside.append([at, kind, exact])

    def _mapping(self, value: Mapping[object, object], at: str) -> object:
        if all(isinstance(key, str) for key in value):
            return {
                str(key): self.write(held, f"{at}[{json.dumps(key)}]")
                for key, held in value.items()
            }
        # A key that is not text: JSON would write 1 and "1" as one key.
        return self._beside(
            at,
            "mapping",
            sorted(
                [
                    self._nested(key, f"{at}, a key,"),
                    self._nested(held, f"{at}[{key!r}]"),
                ]
                for key, held in value.items()
            ),
        )

    def _nested(self, value: object, at: str) -> str:
        """`value` as a text of its own, for a place that has no fixed path."""
        inner = _Writer()
        text = _text(inner.write(value, ""), inner.aside)
        if self.lost is None and inner.lost is not None:
            self.lost = (at + inner.lost[0], inner.lost[1])
        return text


def _exact(value: object) -> object | None:
    """The exact value of a type digline knows, or `None` for any other.

    The type itself and never a subclass, which may hold more than its base
    writes: a timestamp with nanoseconds is a `datetime` too.
    """
    if type(value) in _ITS_TEXT:
        return str(value)
    if type(value) is date:
        return value.isoformat()
    if type(value) is timedelta:
        return [value.days, value.seconds, value.microseconds]
    if isinstance(value, tzinfo):
        return _zone(value)
    if type(value) is datetime or type(value) is time:
        zone = _zone(value.tzinfo)
        return None if zone is None else [value.isoformat(), value.fold, zone]
    return None


def _zone(zone: tzinfo | None) -> str | None:
    """A time zone's own name, `""` for none, `None` for one with no name that
    holds across processes."""
    if zone is None:
        return ""
    if type(zone) is timezone:
        return repr(zone)
    if type(zone) is ZoneInfo and zone.key:
        return f"ZoneInfo {zone.key}"
    return None
