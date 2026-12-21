"""A file written whole, through a temporary file beside it: the one way
digline writes a file it replaces.

**The temporary is created exclusively, under a name nobody can predict, and
never through a link.** It is opened with `O_CREAT | O_EXCL`, which fails on
any name that is already there, a link included, dangling or not, and with
`O_NOFOLLOW` where the platform has it. Its name carries 64 random bits. So
nothing placed beside the file beforehand decides where the bytes go: they
land in a file this call made, and `os.replace` (or `os.link`) puts that file
in place.

Standard library alone, so `digline.recorder`, which imports digline lazily,
can reach it when it writes. `tests/test_one_way_to_replace_a_file.py` finds
every other write under `src/` and holds each to a declared reason.
"""

from __future__ import annotations

import os
import secrets
import stat
from pathlib import Path

__all__ = ["write_whole"]

_FLAGS = (
    os.O_WRONLY
    | os.O_CREAT
    | os.O_EXCL
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_CLOEXEC", 0)
)


def write_whole(
    path: Path,
    data: str | bytes,
    *,
    mode: int = 0o666,
    keep_mode: bool = False,
    durable: bool = False,
    over: bool = True,
) -> None:
    """Write `data` to `path` whole or not at all.

    `mode` is the new file's permission, before the process's umask, as
    `open` would give it; `keep_mode` keeps the mode of the file it replaces
    instead, where there is one. `durable` flushes it to the disk before it
    takes the name. `over=False` never writes over a file that is there: it
    raises `FileExistsError`, and the temporary is removed either way.
    """
    payload = data.encode("utf-8") if isinstance(data, str) else data
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, _FLAGS, mode)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            if durable:
                handle.flush()
                os.fsync(handle.fileno())
        if keep_mode:
            try:
                standing = os.lstat(path)
            except FileNotFoundError:
                pass
            else:
                if stat.S_ISREG(standing.st_mode):
                    os.chmod(temporary, stat.S_IMODE(standing.st_mode))
        if over:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
