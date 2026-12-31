"""The core stays pure and isolated.

These are not style checks: they are the two constraints that make
`digline.core` importable from Plumbline as a library, and that stop the
assertion engine from ending up inside a runner, where it can no longer be
invoked — or tested — on its own.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "digline"
PACKAGES = Path(__file__).resolve().parents[1] / "packages"
CORE = SRC / "core"


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_the_core_does_not_import_upper_layers() -> None:
    """Allowed direction: cli -> run/online -> store/providers -> core. Never
    the other way round."""
    forbidden = (
        "digline.store",
        "digline.run",
        "digline.online",
        "digline.cli",
    )
    for source in sorted(CORE.glob("*.py")):
        for module in imported_modules(source):
            assert not module.startswith(forbidden), (
                f"{source.name} imports {module}: the core must not depend on "
                "the layers above it"
            )


def test_the_core_does_no_io() -> None:
    """No I/O, network or clock modules. `Judge` is the only route to the
    outside world, and the caller injects it."""
    forbidden = {
        "os",
        "io",
        "pathlib",
        "socket",
        "subprocess",
        "shutil",
        "tempfile",
        "urllib",
        "urllib.request",
        "http",
        "requests",
        "httpx",
        "datetime",
        "time",
    }
    for source in sorted(CORE.glob("*.py")):
        offenders = imported_modules(source) & forbidden
        assert not offenders, (
            f"{source.name} imports {offenders}: the core must stay pure"
        )


def test_the_driver_does_not_know_about_the_store() -> None:
    """`execute()` returns a `Run` and nothing else: it does not write it, does
    not read the baseline, does not compare and does not promote. The full cycle
    is composition above the driver. A driver that knew about the baseline would
    have two reasons to change — and this is the check that keeps it true when
    someone reaches for the convenient shortcut."""
    driver = Path(__file__).resolve().parents[1] / "src" / "digline" / "run"
    for source in sorted(driver.glob("*.py")):
        for module in imported_modules(source):
            assert not module.startswith("digline.store"), (
                f"{source.name} imports {module}: the driver produces a Run, "
                "it does not persist one"
            )


def test_the_report_does_no_io_and_knows_no_store() -> None:
    """`render_html()` returns a string; the caller writes it. And it must not
    read the clock: the report is itself a committable artifact, so a diff has
    to move only when a fact moves."""
    report = Path(__file__).resolve().parents[1] / "src" / "digline" / "report"
    forbidden = {"datetime", "time", "pathlib", "os", "io", "tempfile"}
    for source in sorted(report.glob("*.py")):
        modules = imported_modules(source)
        assert not (modules & forbidden), f"{source.name} does I/O or reads a clock"
        for module in modules:
            assert not module.startswith(("digline.store", "digline.run")), (
                f"{source.name} imports {module}: the report renders a comparison, "
                "it does not produce or persist one"
            )


def test_nothing_below_a_front_end_imports_the_cli() -> None:
    """A front end is the top of the chain, and front ends do not import each
    other.

    `digline.cli` used to be two layers wearing one name: the host that reads
    the clock, asks git and imports the user's suite, and the terminal that
    parses arguments and prints. Only the second is left in it (ADR 0011 §7), so
    a second front end — `digline-mcp` — has nothing to want from it, and this
    is the check that keeps that true.

    Without it the drift is quiet and specific: a server that imported
    `cli.main._delta_json` would be parsing a private function, and the next
    person to refactor `cmd_compare` would have no way to know a published
    package depended on it. The machine surface lives in `digline.wire` for
    exactly that reason, and this gate is what stops the shortcut back.

    `cli/` importing its own submodules is not the question, so it is skipped.
    Tests are exempt by construction: they drive every layer, the CLI included.
    """
    for tree in (SRC, PACKAGES):
        for source in sorted(tree.rglob("*.py")):
            if SRC / "cli" in source.parents:
                continue
            for module in imported_modules(source):
                assert not module.startswith("digline.cli"), (
                    f"{source} imports {module}: `digline.cli` is a front end, "
                    "and nothing below one may import it. What it needs is "
                    "either in `digline.host` (the clock, git, the suite, the "
                    "declared files) or in `digline.wire` (the machine surface)."
                )


def test_the_host_is_the_only_layer_that_reads_the_clock_or_git() -> None:
    """The rule `CLAUDE.md` has always stated, now checked where it is true.

    A **duration** is not a clock — it cannot say what time it is — so
    `perf_counter` in a target stays allowed, and `time` is not forbidden
    outright here the way it is in the core. What is forbidden is asking what
    time it *is*, and shelling out to git, anywhere but `host/`.

    `store/` used to be an exception here, for a second `utc_now_iso` that
    truncated to the second "for tests and helpers" and "never" filled a field
    of a `Run`. Both halves had stopped being true. The view stamped
    `promoted_at` with it, and `execute()`'s docstring sent library callers to
    it for `created_at`, where two runs in one second share a key and the second
    replaces the first. It is gone, and so is the exception. (#285)
    """
    allowed = {SRC / "host"}
    for source in sorted(SRC.rglob("*.py")):
        if any(parent in allowed for parent in source.parents):
            continue
        text = source.read_text(encoding="utf-8")
        for forbidden in ("datetime.now(", "utcnow(", "subprocess.run"):
            assert forbidden not in text, (
                f"{source.relative_to(SRC)} calls {forbidden}: the clock and "
                "git belong to `digline.host`, and everything below receives "
                "them as values so a run stays reproducible"
            )


def test_the_wire_is_pure() -> None:
    """The machine surface renders facts; it does not go and get them.

    Held to `report/`'s constraints and for the same reason: both are renderings
    of a comparison somebody else produced, and a renderer that could read a
    file or a clock would be a renderer whose output depends on when it ran.
    Two runs of the same comparison must serialize identically. (ADR 0011 §6)
    """
    wire = SRC / "wire"
    forbidden = {"datetime", "time", "pathlib", "os", "io", "tempfile", "subprocess"}
    # `digline.run` and `digline.store` are allowed, and only for their value
    # types: `CallPlan` is arithmetic over a declared suite and `RunRef` is an
    # address. What is forbidden is the verb — a renderer that could run a suite
    # would be a renderer with a reason to have side effects.
    verbs = {
        "execute",
        "write_run",
        "promote_baseline",
        "migrate_paths",
        "migrate_suite",
    }
    for source in sorted(wire.glob("*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        modules = imported_modules(source)
        offenders = modules & forbidden
        assert not offenders, f"{source.name} imports {offenders}: the wire is pure"
        for module in modules:
            assert not module.startswith("digline.host"), (
                f"{source.name} imports {module}: the wire renders what it is "
                "given, it does not go and get it"
            )
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                called = {a.name for a in node.names} & verbs
                assert not called, (
                    f"{source.name} imports {sorted(called)}: the wire renders a "
                    "result, it does not produce or persist one"
                )


def test_the_core_imports_on_its_own() -> None:
    """A clean process importing only `digline.core` must not drag in
    `digline.store`: that is the condition for Plumbline to use it as a
    library without inheriting our storage model."""
    code = "import digline.core, sys; print('digline.store' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "False"


@pytest.mark.parametrize(
    ("code", "absent"),
    [
        ("import digline.core", ("digline.run", "digline.store")),
        ("import digline", ("digline.core", "digline.run", "digline.store")),
        ("from digline import PassRate", ("digline.run", "digline.store")),
    ],
)
def test_the_package_exports_do_not_load_the_driver(
    code: str, absent: tuple[str, ...]
) -> None:
    """`from digline import PassRate, Case` is read lazily, so the package
    exporting the driver's `Case` does not make the core load the driver: a
    clean process importing the core, the package, or the core's name holds
    none of the packages above it. (#829; decision 1)"""
    check = f"{code}; import sys; print([m for m in {absent!r} if m in sys.modules])"
    result = subprocess.run(
        [sys.executable, "-c", check], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "[]"


def test_the_package_exports_are_the_names_they_say() -> None:
    """The control: the lazy names are the classes themselves, and a name the
    package does not export is an `AttributeError`, not a `None`."""
    import digline
    import digline.core
    import digline.run

    assert digline.PassRate is digline.core.PassRate
    assert digline.Case is digline.run.Case
    assert sorted(digline.__all__) == ["Case", "PassRate"]
    with pytest.raises(AttributeError):
        _ = digline.Suite  # pyright: ignore[reportAttributeAccessIssue]


def test_nothing_shipped_with_digline_imports_a_plugin() -> None:
    """The direction that makes plugins worth having.

    `pip install digline` must not pull somebody's HTTP client along with it, so
    no module under `src/` may import one — not the core, not the targets, not
    the CLI. A plugin depends on digline; digline depends on no plugin, ever.
    """
    plugins = {p.name.replace("-", "_") for p in PACKAGES.glob("*") if p.is_dir()}
    assert plugins, "no plugin to check against; this test would prove nothing"
    for source in sorted(SRC.rglob("*.py")):
        for module in imported_modules(source):
            root = module.split(".")[0]
            assert root not in plugins, (
                f"{source.relative_to(SRC)} imports {module}: digline must not "
                "depend on a package that depends on it"
            )


def test_the_targets_do_not_import_an_sdk() -> None:
    """`digline.targets` is the half of a provider target that has no provider
    in it. The moment it imports one, every user of digline installs it."""
    sdks = {"anthropic", "openai", "google", "cohere", "mistralai", "httpx", "requests"}
    for source in sorted((SRC / "targets").glob("*.py")):
        offenders = imported_modules(source) & sdks
        assert not offenders, f"{source.name} imports {offenders}"


def test_the_core_does_not_import_the_targets() -> None:
    """Targets sit above `digline.run`, which sits above the core. A `Response`
    is produced for a `Case`, so the dependency can only run one way."""
    for source in sorted(CORE.glob("*.py")):
        for module in imported_modules(source):
            assert not module.startswith("digline.targets"), (
                f"{source.name} imports {module}: the core is below the targets"
            )
