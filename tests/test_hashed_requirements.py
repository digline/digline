"""`hashed_requirements.py`: the file every install in `publish.yml` reads, under
`pip install --require-hashes`.

What it must get right, each with the case it must refuse beside the case it
must let through:

- a wheel is pinned to the digest of the file built, and the workspace wheels
  it depends on come with it, from `dist/`;
- a pin is pinned to every digest an index lists for its version, and a
  version no index serves is refused rather than written without a hash;
- a third-party package two packages need is written once, under the union
  of their markers; two pins of one name are refused.

The `uv export` the script asks is replaced by a fake that returns text in its
format, and the end-to-end install, the real `uv export` and pip's own refusal,
was run by hand on 2026-12-05 (P-1787) and is what `publish.yml` runs on every
tag.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github"))
from hashed_requirements import (  # noqa: E402
    Digests,
    blocks,
    from_index,
    index_digests,
    local,
    merged,
    render,
)
from release_bundles import ABSENT, UNREAD, NotJudged, Reading, Refused  # noqa: E402

HASH_A = "a" * 64
HASH_B = "b" * 64
HASH_C = "c" * 64

#: What `uv export --package digline-bedrock` gives, in its shape: the
#: workspace members as `-e`, and each third-party pin with its hashes.
BEDROCK = f"""\
-e .
-e ./packages/digline-anthropic
-e ./packages/digline-bedrock
anthropic==2.14.0 \\
    --hash=sha256:{HASH_A}
typing-extensions==4.16.0 ; python_full_version < '3.13' \\
    --hash=sha256:{HASH_B}
"""

CORE = f"""\
-e .
typing-extensions==4.16.0 \\
    --hash=sha256:{HASH_B}
"""


def exported(package: str) -> str:
    return {"digline-bedrock": BEDROCK, "digline": CORE}[package]


def _dist(tmp_path: Path, *names: str) -> Path:
    dist = tmp_path / "dist"
    dist.mkdir()
    for name in names:
        (dist / name).write_bytes(name.encode())
    return dist


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# local
# --------------------------------------------------------------------------- #


def test_a_wheel_comes_with_the_workspace_wheels_it_needs_each_by_digest(
    tmp_path: Path,
) -> None:
    dist = _dist(
        tmp_path,
        "digline-1.5.1-py3-none-any.whl",
        "digline_anthropic-0.11.0-py3-none-any.whl",
        "digline_bedrock-0.10.0-py3-none-any.whl",
        "digline_openai-0.9.0-py3-none-any.whl",
    )
    bedrock = dist / "digline_bedrock-0.10.0-py3-none-any.whl"
    text = local(bedrock, exported)
    for name in ("digline-1.5.1", "digline_anthropic-0.11.0", "digline_bedrock-0.10.0"):
        wheel = dist / f"{name}-py3-none-any.whl"
        assert f"{wheel.resolve()} \\\n    --hash=sha256:{_digest(wheel)}" in text
    # A wheel the closure does not name stays out: it installs on its own.
    assert "digline_openai" not in text
    assert f"anthropic==2.14.0 \\\n    --hash=sha256:{HASH_A}" in text


def test_a_workspace_wheel_missing_from_dist_is_refused(tmp_path: Path) -> None:
    dist = _dist(
        tmp_path,
        "digline-1.5.1-py3-none-any.whl",
        "digline_bedrock-0.10.0-py3-none-any.whl",
    )
    with pytest.raises(Refused, match="0 wheel"):
        local(dist / "digline_bedrock-0.10.0-py3-none-any.whl", exported)


# --------------------------------------------------------------------------- #
# index
# --------------------------------------------------------------------------- #


def test_a_pin_carries_every_digest_the_indexes_list() -> None:
    served = {("digline", "1.5.2"): [HASH_C, HASH_A, HASH_C]}
    text = from_index(["digline==1.5.2"], lambda n, v: served.get((n, v)), exported)
    assert text.startswith(
        f"digline==1.5.2 \\\n    --hash=sha256:{HASH_A} \\\n"
        f"    --hash=sha256:{HASH_C}\n"
    )
    # The pinned package's own third-party closure follows it.
    assert f"typing-extensions==4.16.0 \\\n    --hash=sha256:{HASH_B}" in text


def test_a_version_no_index_serves_is_refused() -> None:
    with pytest.raises(Refused, match="no index serves digline 1.5.2"):
        from_index(["digline==1.5.2"], lambda n, v: None, exported)


def test_a_pin_without_a_version_is_refused() -> None:
    with pytest.raises(Refused, match="is not name==version"):
        from_index(["digline"], lambda n, v: [HASH_A], exported)


def test_a_line_with_no_hash_is_never_written() -> None:
    with pytest.raises(Refused, match="has no hash"):
        render([("digline==1.5.2", [])], [])


# --------------------------------------------------------------------------- #
# one name, two packages
# --------------------------------------------------------------------------- #


def test_one_name_needed_everywhere_by_one_package_is_needed_everywhere() -> None:
    narrow, wide = blocks(BEDROCK)[-1], blocks(CORE)[-1]
    assert merged(narrow, wide) == (
        "typing-extensions==4.16.0 \\",
        f"--hash=sha256:{HASH_B}",
    )


def test_two_markers_are_joined() -> None:
    one = ("x==1 ; sys_platform == 'linux' \\", f"--hash=sha256:{HASH_A}")
    other = ("x==1 ; python_version < '3.13' \\", f"--hash=sha256:{HASH_A}")
    assert merged(one, other)[0] == (
        "x==1 ; (sys_platform == 'linux') or (python_version < '3.13') \\"
    )


def test_two_pins_of_one_name_are_refused() -> None:
    one = ("x==1 \\", f"--hash=sha256:{HASH_A}")
    other = ("x==2 \\", f"--hash=sha256:{HASH_B}")
    with pytest.raises(Refused, match="two pins"):
        merged(one, other)


def test_one_pin_with_two_sets_of_hashes_is_refused() -> None:
    one = ("x==1 \\", f"--hash=sha256:{HASH_A}")
    other = ("x==1 \\", f"--hash=sha256:{HASH_B}")
    with pytest.raises(Refused, match="two pins"):
        merged(one, other)


# --------------------------------------------------------------------------- #
# Reading the indexes: wait only until one serves
# --------------------------------------------------------------------------- #

TEST = "https://test.pypi.org"
REAL = "https://pypi.org"


class Indexes:
    """Two indexes on a clock that moves only when the reader sleeps. Each url
    answers from its script, one reading per read, and the last reading holds."""

    def __init__(self, scripts: dict[str, list[Reading]]) -> None:
        self.scripts = scripts
        self.reads: dict[str, int] = {url: 0 for url in scripts}
        self.now = 0.0
        self.sleeps = 0

    def get(self, url: str) -> Reading:
        script = self.scripts[url]
        reading = script[min(self.reads[url], len(script) - 1)]
        self.reads[url] += 1
        return reading

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps += 1
        self.now += seconds

    def digests(self, timeout: float = 600.0) -> Digests:
        return index_digests(
            [TEST, REAL],
            timeout=timeout,
            interval=10.0,
            get=self.get,
            clock=self.clock,
            sleep=self.sleep,
        )


def page(*digests: str) -> bytes:
    return json.dumps({"urls": [{"digests": {"sha256": d}} for d in digests]}).encode()


def url(base: str, version: str = "1.5.2") -> str:
    return f"{base}/pypi/digline/{version}/json"


def test_a_version_only_testpypi_serves_ends_the_wait_when_it_does() -> None:
    """v1.5.2's `testpypi` step: the version is on TestPyPI, after a lag, and
    cannot be on PyPI yet. The wait ends in the round TestPyPI serves it; PyPI
    is read once in each round and never waited on alone."""
    fake = Indexes({url(TEST): [ABSENT, ABSENT, page(HASH_A)], url(REAL): [ABSENT]})
    read = fake.digests()
    assert read("digline", "1.5.2") == [HASH_A]
    assert fake.reads == {url(TEST): 3, url(REAL): 3}
    assert fake.sleeps == 2


def test_a_version_both_serve_is_read_in_one_round_with_every_digest() -> None:
    fake = Indexes({url(TEST): [page(HASH_A)], url(REAL): [page(HASH_A, HASH_B)]})
    read = fake.digests()
    found = read("digline", "1.5.2")
    assert found is not None
    assert sorted(found) == [HASH_A, HASH_A, HASH_B]
    assert fake.reads == {url(TEST): 1, url(REAL): 1}
    assert fake.sleeps == 0


def test_a_version_no_index_serves_is_refused_after_the_timeout() -> None:
    fake = Indexes({url(TEST): [ABSENT], url(REAL): [ABSENT]})
    with pytest.raises(Refused, match="no index serves digline 1.5.2"):
        from_index(["digline==1.5.2"], fake.digests(timeout=30.0), exported)
    # 30 seconds at 10 a round: the reads at 0, 10, 20 and 30.
    assert fake.reads == {url(TEST): 4, url(REAL): 4}


def test_no_index_answering_is_not_judged_rather_than_refused() -> None:
    fake = Indexes({url(TEST): [UNREAD], url(REAL): [ABSENT]})
    with pytest.raises(NotJudged, match="did not answer"):
        fake.digests(timeout=10.0)("digline", "1.5.2")
