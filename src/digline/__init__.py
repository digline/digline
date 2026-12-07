"""digline — a Python-native evaluation engine for LLM output.

The core (`digline.core`) is pure and callable on its own. Upper layers
depend on it, never the other way round.

`from digline import PassRate, Case` reaches the two names a first suite
writes, from the package that defines each. **Read lazily**: importing
`digline` imports neither, so `import digline.core` still loads the core
alone, which is what Plumbline imports it for (decision 1,
`tests/test_layering.py`). Arrives with digline 1.6 (#829).
"""

# A module-level `__getattr__` (PEP 562) is called only for a name the module
# does not hold, so the import of `digline.run` waits until `Case` is asked
# for, and `importlib` is what performs it then.
import importlib

# Aliased so `digline.version` does not become a name the package appears
# to export.
from importlib.metadata import version as _distribution_version
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # For a type checker only: at run time the names arrive through
    # `__getattr__` below, on first use.
    from digline.core import PassRate
    from digline.run import Case

__all__ = ["Case", "PassRate"]

#: Read from the installed distribution's metadata rather than written here.
#: Hand-written it fell a whole minor behind `pyproject.toml` without anything
#: noticing — one number in two places disagrees eventually, and this is the
#: copy nobody looks at. No fallback on `PackageNotFoundError`: a made-up
#: version reaching `digline --version` is the bug this line exists to remove,
#: so an uninstalled package fails loudly instead.
__version__ = _distribution_version("digline")

#: Each name exported here, and the package that defines it. One entry each,
#: and the definition stays where it is: this is a way in, not a second home.
_FROM: dict[str, str] = {"PassRate": "digline.core", "Case": "digline.run"}


def __getattr__(name: str) -> object:
    package = _FROM.get(name)
    if package is None:
        raise AttributeError(f"module 'digline' has no attribute {name!r}")
    value: object = getattr(importlib.import_module(package), name)
    # Kept, so the next lookup finds it without coming back here.
    globals()[name] = value
    return value
