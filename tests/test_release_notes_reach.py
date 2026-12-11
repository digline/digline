"""Where an upgrade finds its notes: in the package, and from the plugin's page.

Two places a reader upgrading from PyPI looks and found nothing. The core's
source distribution did not carry `CHANGELOG.md`, and digline-mcp's
description, its page on PyPI, did not say that its notes are headings in the
core's changelog, written after the core tag beside them.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MCP = ROOT / "packages" / "digline-mcp"


def _pyproject(path: Path) -> dict[str, Any]:
    with (path / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


def test_the_core_sdist_carries_the_changelog() -> None:
    document = _pyproject(ROOT)
    sdist = document["tool"]["hatch"]["build"]["targets"]["sdist"]
    assert "/CHANGELOG.md" in sdist["include"]
    assert (ROOT / "CHANGELOG.md").is_file()


def test_the_mcp_description_names_where_its_notes_are() -> None:
    document = _pyproject(MCP)
    project = document["project"]
    assert project["readme"] == "README.md"
    changelog = project["urls"]["Changelog"]
    version = project["version"]
    readme = " ".join((MCP / "README.md").read_text(encoding="utf-8").split())
    # The page the metadata names, linked from the description itself.
    assert f"]({changelog})" in readme
    # The heading the reader is told to look for is the one the file uses,
    # for the version this package is at.
    assert "headings that begin `digline-mcp`" in readme
    heading = re.compile(rf"^## digline-mcp {re.escape(str(version))} — ", re.M)
    assert heading.search((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    # And not at the core's tag, which can predate the entry.
    assert "not at a tag of the core" in readme
