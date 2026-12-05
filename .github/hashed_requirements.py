"""A requirements file that pins every install in `publish.yml` to its bytes.

`publish.yml` installs what a tag built four times: each wheel on its own and
each plugin beside the core, in `build`; then the whole roster from TestPyPI
and from PyPI, in `testpypi` and `pypi`. Each of those installs used to take its
dependencies from the index as the index served them that minute, and two of
them run in a job that holds `id-token: write`. So **every install now runs
under `pip install --require-hashes`**, from a file this script writes, and pip
refuses any file whose sha256 the file does not name. That is also the only
form OpenSSF Scorecard's Pinned-Dependencies counts as pinned for a `pip
install` that takes dependencies.

Two subcommands, one per kind of install:

    local OUT WHEEL
        WHEEL, the other workspace wheels in its directory that it depends on,
        and the third-party packages it needs, each at the version `uv.lock`
        holds and with the hashes `uv.lock` records. The wheels are named by
        path, with the sha256 of the file this run built.

    index OUT PINS INDEX [INDEX ...]
        Each `name==version` line of PINS (`dist_manifest.py`'s `pins.txt`)
        with every sha256 the indexes list for that version, read from
        `<INDEX>/pypi/<name>/<version>/json`, and the third-party packages those
        packages need, from `uv.lock` as above.

**Which third-party packages** is asked of `uv export --frozen --package`,
once per package installed: that is the closure of that package in the lock,
and nothing wider. An install of one wheel therefore still installs only what
that wheel needs, which is what *every wheel installs on its own* is there to
prove: a dependency the wheel forgets to declare is still missing, and its
import fails as before. What moves is the versions: the lock's, not the
newest the index serves. The newest are what `ci.yml` installs on every pull
request (*Each package this pull request builds, beside the others PyPI
serves*), so that reading is not lost.

**A package the lock does not hold fails the install, and says so.** pip names
it under *Hashes are required in --require-hashes mode*. It is a requirement
declared in a served version and not in the workspace at this tag: read it,
do not loosen the file.

**The index digests are waited for**, as `release_bundles.py` waits: the JSON
page answered 404 behind `/simple/` on v0.22.0 and v0.23.0. They are waited
for only until one index serves the version, and the others are read once in
that round (`first_served` says why). A version no index serves by the last
read is refused (exit 1); with none serving, an index that never answered is
not judged (exit 2), and the remedy is a re-run.

Standard library only, plus `uv` on the PATH: it runs under the runner's bare
`python3` in jobs that set up uv.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Iterable

from release_bundles import (
    ABSENT,
    UNREAD,
    NotJudged,
    Reading,
    Refused,
    _get_once,  # pyright: ignore[reportPrivateUsage]
)

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: One `uv export` block: the requirement line, then its hash lines.
Block = tuple[str, ...]


def blocks(exported: str) -> list[Block]:
    """The requirement blocks of a `uv export` in requirements format: a line
    that starts a requirement, and the indented `--hash` lines under it.
    Comments and blank lines are dropped."""
    found: list[list[str]] = []
    for line in exported.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")):
            if not found:
                raise Refused(
                    f"uv export gave a continuation before any requirement: {line!r}"
                )
            found[-1].append(line.strip())
        else:
            found.append([line.strip()])
    return [tuple(block) for block in found]


def requirement_name(block: Block) -> str:
    """The normalised name a block requires, or the member path after `-e`."""
    first = block[0].removesuffix("\\").strip()
    if first.startswith("-e "):
        return first
    for separator in ("==", ";", " "):
        first = first.split(separator, 1)[0]
    return first.strip().replace("_", "-").lower()


def member_name(editable: str) -> str:
    """The project name of a workspace member `uv export` writes as `-e <path>`."""
    path = ROOT / editable.removeprefix("-e ").strip()
    with (path / "pyproject.toml").open("rb") as handle:
        name = tomllib.load(handle)["project"]["name"]
    assert isinstance(name, str)
    return name.replace("_", "-").lower()


Exporter = Callable[[str], str]


def uv_export(package: str) -> str:
    """The closure of `package` in `uv.lock`, in requirements format, with hashes."""
    done = subprocess.run(
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-header",
            "--no-annotate",
            "--format",
            "requirements-txt",
            "--package",
            package,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise Refused(f"uv export --package {package} failed: {done.stderr.strip()}")
    return done.stdout


def closure(packages: Iterable[str], export: Exporter) -> tuple[list[str], list[Block]]:
    """The workspace members and the third-party blocks the packages need.

    The union over the packages, each third-party name once. Two packages
    that needed one name at two different pins would be a lock that is not one
    lock, and is refused rather than resolved here."""
    members: list[str] = []
    third: dict[str, Block] = {}
    for package in packages:
        for block in blocks(export(package)):
            name = requirement_name(block)
            if name.startswith("-e "):
                member = member_name(name)
                if member not in members:
                    members.append(member)
                continue
            third[name] = block if name not in third else merged(third[name], block)
    return members, [third[name] for name in sorted(third)]


def _split(block: Block) -> tuple[str, str | None]:
    """A block's pin and its environment marker, if it has one."""
    first = block[0].removesuffix("\\").strip()
    pin, _, marker = first.partition(";")
    return pin.strip(), marker.strip() or None


def merged(one: Block, other: Block) -> Block:
    """One name needed by two packages, as one block.

    The same pin and the same hashes, under markers that may differ: one
    package needs `typing-extensions` on every Python and another only below
    3.13, and the install needs it wherever either does. No marker on either
    side means everywhere. A different pin or different hashes would be two
    locks, not one, and is refused rather than chosen between."""
    (pin, marker), (other_pin, other_marker) = _split(one), _split(other)
    if pin != other_pin or one[1:] != other[1:]:
        raise Refused(
            f"uv.lock gave two pins for one install: {one[0]!r} and {other[0]!r}"
        )
    if marker is None or other_marker is None:
        together = None
    elif marker == other_marker:
        together = marker
    else:
        together = f"({marker}) or ({other_marker})"
    head = pin if together is None else f"{pin} ; {together}"
    return (f"{head} \\" if len(one) > 1 else head, *one[1:])


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wheel_of(dist: pathlib.Path, project: str) -> pathlib.Path:
    """The one wheel of `project` in `dist`, by the name wheels normalise to."""
    stem = project.replace("-", "_")
    found = [
        p for p in dist.glob(f"{stem}-*.whl") if p.name.split("-")[0].lower() == stem
    ]
    if len(found) != 1:
        raise Refused(
            f"{dist} holds {len(found)} wheel(s) of {project}, not 1: "
            + (", ".join(p.name for p in found) or "none")
        )
    return found[0]


def render(pinned: list[tuple[str, list[str]]], third: list[Block]) -> str:
    """The file pip reads: the pinned lines first, each with its hashes."""
    lines: list[str] = []
    for requirement, hashes in pinned:
        if not hashes:
            raise Refused(f"{requirement} has no hash, and pip would refuse the file")
        unique = sorted(set(hashes))
        lines.append(f"{requirement} \\")
        lines.extend(
            f"    --hash=sha256:{digest}" + (" \\" if i < len(unique) - 1 else "")
            for i, digest in enumerate(unique)
        )
    for block in third:
        lines.extend([block[0], *(f"    {line}" for line in block[1:])])
    return "\n".join(lines) + "\n"


def local(wheel: pathlib.Path, export: Exporter = uv_export) -> str:
    """The file for an install of `wheel` on its own."""
    project = wheel.name.split("-")[0].replace("_", "-").lower()
    members, third = closure([project], export)
    if project not in members:
        raise Refused(f"uv export --package {project} does not list {project} itself")
    pinned = [
        (str(found.resolve()), [sha256(found)])
        for found in (wheel_of(wheel.parent, member) for member in members)
    ]
    return render(pinned, third)


Digests = Callable[[str, str], list[str] | None]


def first_served(
    urls: list[str],
    *,
    timeout: float,
    interval: float,
    get: Callable[[str], Reading] = _get_once,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Reading]:
    """Each url read once a round, until a round in which one of them serves a
    page, or until `timeout`; the last reading of each.

    **It waits only for a version no index serves yet**, and only until one
    does. The indexes a step names are not equal: in `testpypi`, the version
    the tag built is on TestPyPI and cannot be on PyPI until the `pypi` job,
    which comes after it. Waiting on each index in turn waited out PyPI's
    whole `TIMEOUT` for a version only TestPyPI could serve, ten minutes on
    v1.5.2 (`publish` run 47514834329). So the round in which one index serves
    the version ends the wait, and every other index has been read once in that
    round, which is the one read it gets. A version both indexes already serve,
    a plugin this tag did not move, is read in one round."""
    deadline = clock() + timeout
    count = 0
    while True:
        got = {url: get(url) for url in urls}
        count += 1
        if any(isinstance(reading, bytes) for reading in got.values()):
            if count > 1:
                print(f"served   {' | '.join(urls)}  (read {count})")
            return got
        if clock() >= deadline:
            return got
        said = ", ".join(
            "404" if reading == ABSENT else "no answer" for reading in got.values()
        )
        print(f"waiting  {' | '.join(urls)}  — {said}, read {count}")
        sleep(interval)


def index_digests(
    indexes: list[str],
    *,
    timeout: float,
    interval: float,
    get: Callable[[str], Reading] = _get_once,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> Digests:
    """Every sha256 the indexes serving one version list for it, or `None` if
    no index serves it by the last read. An index that never answered, with
    none serving, is not judged: nothing was learned about the version."""

    def read(name: str, version: str) -> list[str] | None:
        urls = [f"{base.rstrip('/')}/pypi/{name}/{version}/json" for base in indexes]
        got = first_served(
            urls, timeout=timeout, interval=interval, get=get, clock=clock, sleep=sleep
        )
        pages = [reading for reading in got.values() if isinstance(reading, bytes)]
        if not pages:
            if any(reading == UNREAD for reading in got.values()):
                raise NotJudged(
                    f"{name} {version}: no index served it, and "
                    f"{', '.join(u for u, r in got.items() if r == UNREAD)} did not "
                    f"answer in {timeout:.0f}s. Nothing is refused: re-run the job"
                )
            return None
        return [
            f["digests"]["sha256"] for page in pages for f in json.loads(page)["urls"]
        ]

    return read


def from_index(pins: list[str], digests: Digests, export: Exporter = uv_export) -> str:
    """The file for an install of the pinned roster from an index."""
    pinned: list[tuple[str, list[str]]] = []
    names: list[str] = []
    for pin in pins:
        name, _, version = pin.partition("==")
        if not version:
            raise Refused(f"{pin!r} is not name==version")
        name = name.strip().replace("_", "-").lower()
        found = digests(name, version.strip())
        if found is None:
            raise Refused(
                f"no index serves {name} {version}: read until the last try, and "
                "the pins are what this tag built"
            )
        pinned.append((f"{name}=={version.strip()}", found))
        names.append(name)
    _, third = closure(names, export)
    return render(pinned, third)


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "local":
        text = local(pathlib.Path(argv[2]))
    elif len(argv) >= 4 and argv[0] == "index":
        pins = [
            line.strip()
            for line in pathlib.Path(argv[2]).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not pins:
            raise Refused(
                f"{argv[2]} holds no pin, so this would pass by installing nothing"
            )
        digests = index_digests(
            argv[3:],
            timeout=float(os.environ.get("TIMEOUT", "600")),
            interval=float(os.environ.get("INTERVAL", "10")),
        )
        text = from_index(pins, digests)
    else:
        print(__doc__, file=sys.stderr)
        return 64
    pathlib.Path(argv[1]).write_text(text, encoding="utf-8")
    print(f"wrote {argv[1]}: {text.count('--hash=')} hashes")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Refused as exc:
        print(f"::error title=Hashed requirements refused::{exc}", file=sys.stderr)
        sys.exit(1)
    except NotJudged as exc:
        print(f"::error title=Hashed requirements not judged::{exc}", file=sys.stderr)
        sys.exit(2)
