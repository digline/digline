"""The official image, gated from the repository.

The image itself is built and pushed by `docker-publish.yml`, which is where a
Docker daemon and a registry exist. What can be checked without either is
whether the *files* still agree with each other, and that is the whole of the
drift this pass can produce:

- the versions installed in the image are the versions this workspace declares;
- the tags come from the Dockerfile and are not typed a second time in the
  workflow, or a third time in the image's README;
- nothing reaches the registry before the quickstart has run inside the image
  and returned the exit codes the front page promises.

These run in the `gates` job with everything else. No daemon, no network.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import cast

from release_wiring import jobs

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / ".github"))
from dependency_audit import minimums  # noqa: E402

DOCKERFILE = ROOT / "docker" / "Dockerfile"
IMAGE_README = ROOT / "docker" / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "docker-publish.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
SMOKE = ROOT / "docker" / "smoke.sh"

#: The scope statement, which is the promise the image makes. Compared with the
#: backticks taken out: the words are the contract, the Markdown around them is
#: not.
PROMISE = (
    "The official image runs any suite that depends only on digline and its "
    "plugins — the CI-gate case, HttpTarget against an external app. A suite "
    "with its own dependencies derives the image: "
    "FROM ghcr.io/digline/digline:<version> + install. "
    "No dynamic installs at runtime, ever."
)

#: Which `ARG` in the Dockerfile pins which package of this workspace.
PINS = {
    "DIGLINE_VERSION": "pyproject.toml",
    "DIGLINE_ANTHROPIC_VERSION": "packages/digline-anthropic/pyproject.toml",
    "DIGLINE_OPENAI_VERSION": "packages/digline-openai/pyproject.toml",
    "DIGLINE_BEDROCK_VERSION": "packages/digline-bedrock/pyproject.toml",
}


def dockerfile() -> str:
    return DOCKERFILE.read_text(encoding="utf-8")


def pinned(arg: str) -> str | None:
    """The default value of a build argument, as the Dockerfile writes it."""
    found = re.search(rf"^ARG {arg}=(.+)$", dockerfile(), re.M)
    return found.group(1).strip() if found else None


def declared(pyproject: str) -> str:
    with (ROOT / pyproject).open("rb") as handle:
        version = tomllib.load(handle)["project"]["version"]
    assert isinstance(version, str)
    return version


def workflow() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def ci() -> str:
    return CI.read_text(encoding="utf-8")


def smoke() -> str:
    return SMOKE.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# One version number, in one place
# --------------------------------------------------------------------------- #


def test_the_image_pins_the_versions_this_workspace_declares() -> None:
    """The failure this prevents is an image that lags a release silently.

    Nothing at build time notices: `pip install digline==0.4.0` succeeds
    forever, and the gate keeps running the version before the one whose tag
    is on the image.
    """
    for arg, pyproject in PINS.items():
        assert pinned(arg) == declared(pyproject), (
            f"docker/Dockerfile pins {arg}={pinned(arg)} and {pyproject} "
            f"declares {declared(pyproject)}: the image would carry a version "
            "this repository does not"
        )


def test_the_workflow_writes_no_version_of_its_own() -> None:
    """It reads the Dockerfile instead. A number written twice disagrees."""
    version = declared("pyproject.toml")
    assert version not in workflow(), (
        f"docker-publish.yml names {version} literally; the version belongs in "
        "docker/Dockerfile, which the workflow already reads it out of"
    )
    assert "sed -n 's/^ARG DIGLINE_VERSION=//p' docker/Dockerfile" in workflow()


def test_the_pins_script_covers_every_version_the_image_installs() -> None:
    """`docker_pins.sh` is what both waiting jobs hold the index to, so a pin
    missing from it is a version nothing waits for.

    That is not hypothetical: the wait it replaces asked only about `digline`,
    and on digline-openai-v0.5.0 the build was served `digline-anthropic` only
    up to 0.4.0 while the core was already current.
    """
    text = (ROOT / ".github" / "docker_pins.sh").read_text(encoding="utf-8")
    for arg in PINS:
        assert arg in text, (
            f"docker_pins.sh does not read {arg}, so the version it pins would "
            "be installed by the image and waited for by nothing"
        )


def test_the_pins_script_is_executable() -> None:
    """Both waiting jobs invoke it as a command, not as `bash docker_pins.sh`.

    A lost mode bit is a permission denied inside the step that waits for the
    index — at a tag, in the job guarding a release, which is the worst place
    to debug one. `docker/smoke.sh` is pinned the same way and for the same
    reason.
    """
    script = ROOT / ".github" / "docker_pins.sh"
    assert script.stat().st_mode & 0o111, ".github/docker_pins.sh is not executable"


def test_nothing_is_built_before_the_index_serves_what_the_image_installs() -> None:
    """Both jobs that build the image wait first, and neither retries instead.

    The race is guaranteed by our own ordering — `ci.yml` runs on
    `workflow_run: [publish] completed` and `docker-publish.yml` on the same
    tag push — so the build is structurally early. A retry there could not tell
    a version that is not served *yet* from one that does not exist.
    """
    jobs = {
        "docker-publish.yml": workflow().partition("\n  publish:")[0],
        "ci.yml": ci()
        .partition("\n  image:")[2]
        .partition("\n  examples-from-pypi:")[0],
    }
    for name, job in jobs.items():
        assert "await_index.py" in job, (
            f"{name} builds the image without waiting for the index to serve "
            "the versions it installs"
        )
        assert "docker_pins.sh" in job, (
            f"{name} does not derive the pins from docker/Dockerfile, so its "
            "wait can fall behind what the image actually installs"
        )
        assert job.index("await_index.py") < job.index("build-push-action"), (
            f"{name} waits for the index after building, which is after the "
            "install it was supposed to protect"
        )


def test_the_image_readme_documents_the_version_it_ships() -> None:
    """Every pinned tag on the page is the version in the Dockerfile.

    `<version>` and `latest` are the two placeholders that mean no version.
    """
    version = declared("pyproject.toml")
    tags = set(
        re.findall(
            r"ghcr\.io/digline/digline:([\w.<>-]+)",
            IMAGE_README.read_text(encoding="utf-8"),
        )
    )
    assert tags - {"<version>", "latest"} == {version}, (
        f"docker/README.md documents the tags {sorted(tags)}, and this "
        f"workspace is at {version}"
    )


# --------------------------------------------------------------------------- #
# The promise, and the order the workflow keeps it in
# --------------------------------------------------------------------------- #


def test_the_image_readme_carries_the_promise_verbatim() -> None:
    """The scope statement defines what the image is for, so it is pinned like
    an interface rather than left to a rewrite that softens it."""
    page = IMAGE_README.read_text(encoding="utf-8").replace("`", "")
    assert " ".join(PROMISE.split()) in " ".join(page.split())


def test_nothing_is_pushed_before_the_quickstart_has_run() -> None:
    """A smoke test that runs after the push tests an image people already have.

    `needs:` is what orders them, and `push: true` living in the other job is
    what keeps the smoke job from being the one that publishes.
    """
    text = workflow()
    smoke, _, publish = text.partition("\n  publish:")
    assert publish, "the workflow has no `publish` job"
    assert "smoke" in jobs(text)["publish"].needs, (
        "the publish job does not declare `needs: smoke`, so a broken image "
        "would reach GHCR while the smoke test was still running"
    )
    assert "push: true" not in smoke, "the smoke job pushes; only publish may"
    assert "packages: write" not in smoke


def test_the_smoke_test_asserts_both_exit_codes() -> None:
    """`0` fine and `1` got worse. A smoke test that only asserts the image
    starts would pass on an image that answers every suite the same way."""
    text = smoke()
    assert "digline run --suite suite.py" in text
    assert "digline compare --suite suite.py --run latest" in text
    # The break, and the exit code it has to produce.
    assert 'if [ "$status" -ne 1 ]' in text


def test_the_smoke_test_checks_the_write_path_on_a_mounted_volume() -> None:
    """Decision 2: `.digline/` lives in the user's repository. In the image
    that is a bind mount, written by a non-root user, and it is the one thing
    about this image that cannot be verified by reading it."""
    text = smoke()
    assert '-v "$work:/work"' in text
    assert "$work/.digline/northwind/baselines/support.json" in text
    assert '! -user "$(id -u)"' in text


def test_the_smoke_test_is_a_script_both_workflows_run() -> None:
    """One smoke, two callers. `ci.yml` runs it on every change under
    `docker/`, `docker-publish.yml` runs it before the push — and the second is
    the one guarding a release, so it must not be the copy that fell behind.

    What is checked is that neither workflow *inlines* it: a `docker run` of
    the image spelled out in YAML is the copy starting.
    """
    assert SMOKE.is_file(), "docker/smoke.sh is gone"
    # Each workflow's image job, not the whole file: `ci.yml` also runs the
    # examples against PyPI, and those really do call `digline compare`.
    jobs = {
        "docker-publish.yml": workflow().partition("\n  publish:")[0],
        "ci.yml": ci()
        .partition("\n  image:")[2]
        .partition("\n  examples-from-pypi:")[0],
    }
    for name, job in jobs.items():
        assert job, f"{name} has no image job to read"
        assert "docker/smoke.sh digline:smoke" in job, (
            f"{name} does not run docker/smoke.sh; the smoke test belongs in "
            "one file that both workflows call"
        )
        assert "digline compare --suite" not in job, (
            f"{name} spells the quickstart out inline. That is the second copy "
            "of docker/smoke.sh, and copies drift."
        )


def test_the_smoke_script_is_executable() -> None:
    """Both workflows invoke it as a command, not as `bash smoke.sh`."""
    assert SMOKE.stat().st_mode & 0o111, "docker/smoke.sh is not executable"


# --------------------------------------------------------------------------- #
# The suite the smoke runs, and the page it takes it from
# --------------------------------------------------------------------------- #

SMOKE_SUITE = ROOT / "docker" / "smoke_suite.py"
README = ROOT / "README.md"

#: Two suites in the order the page has had them since its opening was
#: rewritten: the smallest one first, the quickstart after it.
TWO_SUITES = (
    "```python\n"
    'suite = Suite(tenant="acme", name="hello")\n'
    "```\n\n"
    "```python\n"
    'suite = Suite(tenant="northwind", name="support")\n'
    "```\n"
)


def smoke_suite() -> ModuleType:
    """`docker/smoke_suite.py`, loaded from its path: it is a script beside
    `smoke.sh`, run with the runner's `python3`, and no package imports it."""
    spec = importlib.util.spec_from_file_location("smoke_suite", SMOKE_SUITE)
    assert spec is not None and spec.loader is not None, f"{SMOKE_SUITE} is gone"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def quickstart_of(page: str) -> str:
    return cast(Callable[[str], str], smoke_suite().quickstart)(page)


def test_the_smoke_takes_the_quickstart_by_its_name_not_its_place() -> None:
    """The page holds two suites, and the quickstart is the second. The smoke
    finds it by the name its `Suite(...)` declares, so the order on the page
    decides nothing: either way round, the quickstart comes back."""
    hello, support = TWO_SUITES.split("\n\n")
    for page in (TWO_SUITES, f"{support}\n{hello}\n"):
        assert 'name="support"' in quickstart_of(page), page


def test_the_front_page_gives_the_smoke_what_it_needs() -> None:
    """The image job runs only when `docker/` or a workflow moves, so a page
    that stopped carrying what the smoke needs went unseen by every pull
    request after #830. This runs in every gate.

    What the smoke needs: one suite named for the quickstart, its sign-off
    twice so that removing one makes the run worse, and the tenant and name
    whose baseline it looks for on the mounted volume."""
    module = smoke_suite()
    source = quickstart_of(README.read_text(encoding="utf-8"))
    worse = cast(Callable[[str], str], module.worsen)(source)
    sign_off = cast(str, module.SIGN_OFF)
    assert worse.count(sign_off) == source.count(sign_off) - 1
    assert f'tenant="{module.TENANT}"' in source
    assert (
        f"$work/.digline/{module.TENANT}/baselines/{module.QUICKSTART}.json" in smoke()
    )


def test_the_smoke_says_what_holds_the_page() -> None:
    """Its comment said the page held exactly one runnable block, which stopped
    being true with the opening that put a second suite on it. The extraction
    lives in `docker/smoke_suite.py`, and the script names it."""
    text = smoke()
    assert "exactly one runnable block" not in text
    assert "docker/smoke_suite.py" in text
    assert "```python" not in text, "smoke.sh reads the page itself again"


def test_ci_builds_the_image_without_pushing_it() -> None:
    """The gap this closes: the only build was the one that publishes, so the
    first time a broken Dockerfile was noticed, the version it pins was already
    spent on PyPI.

    The job is gated on the paths that decide what the image *is*. The
    Dockerfile installs digline from the index rather than from this tree, so a
    change under `src/` cannot change the image being built here.
    """
    text = ci()
    job = text.partition("\n  image:")[2].partition("\n  examples-from-pypi:")[0]
    assert job, "ci.yml has no `image` job"
    assert "load: true" in job, "the image is never loaded, so it cannot be run"
    assert "push: true" not in job, "ci.yml must not push; that is the release's job"
    assert "packages: write" not in ci(), (
        "ci.yml grants write access to the registry, which it has no use for"
    )
    assert "docker/smoke.sh" in job


def test_the_image_job_is_gated_on_what_the_image_is_made_of() -> None:
    """A skipped job still reports, which a workflow-level `on: paths:` would
    not — that leaves a required check waiting forever."""
    text = ci()
    assert "needs: image-touched" in text
    image = text.partition("\n  image:")[2].partition("\n    runs-on:")[0]
    assert "needs.image-touched.outputs.build == 'true'" in image
    # `image-touched` waits for a job every pull request skips, so the result
    # has to be read explicitly: the implicit `success()` would skip this job.
    assert "needs.image-touched.result == 'success'" in image
    assert "!cancelled()" in image
    gate = text.partition("\n  image-touched:")[2].partition("\n  image:")[0]
    # The pattern the job actually greps with, not the prose around it: a
    # comment naming `docker/` would otherwise satisfy this while the filter
    # matched something else entirely.
    pattern = re.search(r"grep -qE '([^']+)'", gate)
    assert pattern is not None, (
        "the gate no longer decides with a `grep -qE '<pattern>'`; if it "
        "decides some other way, read that instead of deleting this"
    )
    paths = pattern.group(1)
    assert "docker/" in paths, f"the filter {paths!r} does not name docker/"
    assert "docker-publish" in paths, (
        f"the filter {paths!r} does not cover the publishing workflow, so a "
        "change to the job that builds the release image would not build it"
    )
    assert "ci" in paths, (
        f"the filter {paths!r} does not cover ci.yml, so an edit to this very "
        "job would not run it"
    )


# --------------------------------------------------------------------------- #
# The shape of the image itself
# --------------------------------------------------------------------------- #


def test_the_image_runs_as_a_user_that_is_not_root() -> None:
    text = dockerfile()
    assert re.search(r"^USER digline$", text, re.M)
    # After the installs, or it would be a non-root user who cannot install.
    assert text.index("pip install --no-cache-dir") < text.index("USER digline")


IMAGE_SCAN = ROOT / ".github" / "workflows" / "image-scan.yml"


def test_the_image_upgrades_pip_to_a_version_it_pins_before_it_installs() -> None:
    """The base ships the `pip` its Python bundles, and a newer base digest does
    not move it: `python:3.12-slim@sha256:a0f5706…` still carried 25.0.1 on
    2026-10-27, which the weekly scan reported against six advisories. The
    image is something others pull and scan, and a derived image installs with
    this `pip`, so it is upgraded here, to an exact version, before anything is
    installed with it."""
    version = pinned("PIP_VERSION")
    assert version is not None and re.fullmatch(r"\d+(\.\d+)+", version), (
        f"docker/Dockerfile pins PIP_VERSION={version}: the image would carry "
        "whichever pip the index served on the day it was built"
    )
    upgrade = "pip install --no-cache-dir --require-hashes --upgrade -r /tmp/pip.txt"
    text = dockerfile()
    assert upgrade in text, (
        "the image never upgrades pip, so it ships the base's own, which the "
        "image scan reports"
    )
    assert text.index(upgrade) < text.index(install_step()), (
        "pip is upgraded after digline is installed, so the install that "
        "matters runs with the old one"
    )


def test_the_pip_upgrade_is_pinned_to_the_bytes_of_its_version() -> None:
    """An exact version is not an exact file: the index could serve other
    bytes under it. The upgrade installs from a one-line requirements file
    that names the version and the sha256 of its wheel, under
    `--require-hashes`, so any other file is refused. That is also the form
    OpenSSF Scorecard's Pinned-Dependencies counts as pinned. Read from the
    Dockerfile, not the network: the digest's agreement with PyPI is proved by
    the image build, which fails on a digest that does not match."""
    digest = pinned("PIP_SHA256")
    assert digest is not None and re.fullmatch(r"[0-9a-f]{64}", digest), (
        f"docker/Dockerfile pins PIP_SHA256={digest}: not a sha256, so pip's "
        "bytes are whatever the index served"
    )
    text = dockerfile()
    written = (
        'printf \'pip==%s --hash=sha256:%s\\n\' "${PIP_VERSION}" "${PIP_SHA256}"'
        " > /tmp/pip.txt"
    )
    assert written in text, (
        "the requirements file the upgrade reads is not written from the two "
        "pinned arguments"
    )
    assert text.index(written) < text.index(
        "--require-hashes --upgrade -r /tmp/pip.txt"
    )


def test_the_pip_pin_names_the_job_that_keeps_it() -> None:
    """Dependabot does not move an `ARG`, so the pin has one keeper: the weekly
    scan of the published image, which reports `pip` when it ages into an
    advisory. The comment over the pin says so, and the keeper has to exist."""
    text = dockerfile()
    assert "ARG PIP_VERSION=" in text, "docker/Dockerfile does not pin pip"
    above = text[: text.index("ARG PIP_VERSION=")].rpartition("\n\n")[2]
    assert "image-scan.yml" in above, (
        "the comment over ARG PIP_VERSION does not name the job that keeps it"
    )
    assert "schedule:" in IMAGE_SCAN.read_text(encoding="utf-8"), (
        "image-scan.yml no longer runs on a schedule, so the pip pin has no keeper"
    )


def test_the_entrypoint_is_the_cli_in_the_mounted_repository() -> None:
    """`digline` at `/work`: every argument after the image name is the command
    line the reader would have typed locally."""
    text = dockerfile()
    assert 'ENTRYPOINT ["digline"]' in text
    assert re.search(r"^WORKDIR /work$", text, re.M)


def test_the_readme_lists_the_commands_the_image_can_run() -> None:
    """The image's command list, pinned to the parser it describes.

    `docker/README.md` tells a reader that every argument after the image name
    is the command line they would have typed locally, then names them. That
    list was typed by hand and had no relationship to `build_parser()`: `diff`
    shipped in 0.6.0 and the sentence still stopped at six commands, which the
    0.6.0 release audit found by counting rather than by anything failing.

    **`view` is the one exclusion, and it is deliberate.** It serves HTTP on a
    port, and the `docker run` this page documents publishes none — a reader
    who followed the sentence would get a server they cannot reach. Every other
    subcommand reads and writes the mounted repository and nothing else, which
    is exactly what the image is for.
    """
    from digline.cli.main import build_parser

    # Read off the usage line — `{run,compare,diff,...}` — rather than out of
    # `parser._actions`. It is the parser's own public rendering, it is what
    # `digline --help` shows a reader, and it needs no private argparse type.
    usage = build_parser().format_usage()
    choices = re.search(r"\{([a-z,]+)\}", usage)
    assert choices is not None, f"no subcommand list in the usage line: {usage!r}"
    expected = set(choices.group(1).split(",")) - {"view"}

    text = (ROOT / "docker" / "README.md").read_text(encoding="utf-8")
    found = re.search(
        r"the command line you would have typed locally — (.+?)\. The exit code",
        text,
        re.S,
    )
    assert found is not None, (
        "docker/README.md no longer has the sentence this gate reads. If it "
        "moved, move the pattern with it: the list in it is written by hand."
    )
    listed = set(re.findall(r"`([a-z]+)`", found.group(1)))

    assert listed == expected, (
        f"docker/README.md names {sorted(listed)} and the CLI offers "
        f"{sorted(expected)} (every subcommand but `view`, which needs a "
        "published port). Add the missing ones to the sentence, or — if a "
        "command genuinely cannot run in the image — exclude it here with the "
        "reason, the way `view` is excluded."
    )


# --------------------------------------------------------------------------- #
# The wait from inside the build, where `pip` resolves
# --------------------------------------------------------------------------- #

AWAIT = ROOT / ".github" / "await_index.py"
AWAIT_IN_CONTEXT = ROOT / "docker" / "await_index.py"


def install_step() -> str:
    """The one `RUN` that installs digline, from `RUN` to the next instruction."""
    text = dockerfile()
    start = text.index("RUN --mount=type=bind,source=await_index.py")
    following = re.search(
        r"^(?:RUN|ENV|USER|WORKDIR|ENTRYPOINT|CMD|ARG|LABEL)\b", text[start + 3 :], re.M
    )
    assert following is not None
    return text[start : start + 3 + following.start()]


def test_the_copy_in_the_build_context_is_the_script() -> None:
    """The build context is `docker/`, so the script is copied there. Two copies
    of one script drift, and a drifted copy is a wait that answers a different
    question from the one F1 documents — so they are held byte for byte."""
    assert AWAIT_IN_CONTEXT.read_bytes() == AWAIT.read_bytes(), (
        "docker/await_index.py differs from .github/await_index.py. Edit the "
        "one in .github/ and copy it: `cp .github/await_index.py docker/`"
    )


def test_the_build_context_admits_what_the_install_step_mounts() -> None:
    """A bind mount reads from the build context, and `.dockerignore` decides
    what the context is. The first build of the in-build wait failed before
    waiting at all — `"/await_index.py": not found` — because the context was
    the Dockerfile alone. Checked by name so the two cannot drift apart again."""
    rules = (ROOT / "docker" / ".dockerignore").read_text(encoding="utf-8").split()
    assert "!await_index.py" in rules, (
        "docker/.dockerignore excludes await_index.py, which the install step "
        "bind-mounts: the build would fail before it waits"
    )


def test_a_local_build_waits_for_nothing() -> None:
    """The image's public behaviour is unchanged: `docker build docker/` with
    no build argument must not sit waiting on an index."""
    assert pinned("AWAIT_INDEX_TIMEOUT") == "0"
    assert '[ "${AWAIT_INDEX_TIMEOUT}" != "0" ]' in install_step()


def test_the_wait_runs_in_the_install_step_before_pip_for_every_pin() -> None:
    """In the same `RUN`, so a cached install can never be separated from the
    wait that protected it, and from the same container, whose edge is the one
    `pip` reaches. Bind-mounted rather than copied, so no byte of it lands in
    the image."""
    step = install_step()
    assert "COPY" not in dockerfile(), (
        "the image copies a file in; it installs from PyPI"
    )
    assert step.index("await_index.py") < step.index("pip install"), (
        "the install step reaches pip before it waits"
    )
    for arg in PINS:
        assert f"=${{{arg}}}" in step.partition("pip install")[0], (
            f"the in-build wait does not hold the index to {arg}, which the "
            "install that follows it pins"
        )


def test_every_build_of_the_image_passes_a_wait() -> None:
    """Three builds reach the index from inside a container: the release smoke,
    the multi-arch push (arm64 installs there for the first time), and CI's
    `image` job. A build that passes no timeout gets the local default, 0, and
    waits for nothing — which is the race this closes."""
    builds = {
        "docker-publish.yml": workflow(),
        "ci.yml": ci(),
    }
    counted = 0
    for name, text in builds.items():
        for step in text.split("uses: docker/build-push-action@")[1:]:
            block = step.split("\n      - ")[0]
            found = re.search(r"AWAIT_INDEX_TIMEOUT=(\d+)", block)
            assert found is not None, f"a build in {name} passes no AWAIT_INDEX_TIMEOUT"
            assert int(found.group(1)) > 0, f"a build in {name} waits for nothing"
            counted += 1
    assert counted == 3, f"expected the three image builds, found {counted}"


def test_the_install_step_reports_pips_own_request_beside_the_wait() -> None:
    """The other half of the index-divergence capture, and the reason it is here
    rather than in a step of its own: a later step could only make a *third*
    request, to whichever cache server answers next, and what has to be compared
    is these two. The same file, mounted a second time under the name `site`
    imports a customising module by, on `pip`'s `PYTHONPATH` alone."""
    step = install_step()
    assert (
        "--mount=type=bind,source=await_index.py,"
        "target=/tmp/index_capture/sitecustomize.py" in step
    ), "the install step does not mount the capture into pip's path"
    assert "INDEX_CAPTURE=1" in step, "pip's half of the capture is never turned on"
    assert "PYTHONPATH=/tmp/index_capture" in step
    prefix, _, install = step.partition("pip install")
    assert "env ${CAPTURE}" in install or "env ${CAPTURE}" in prefix[-20:], (
        "the capture is not on the pip command itself"
    )


def test_pips_half_is_exported_for_pip_and_not_for_the_wait() -> None:
    """`export` would put the file on the *wait's* own path too, and the wait
    would then report its own request twice — once as `side=wait` and once as
    `side=pip`, from one request. The gate sets a variable and `env` applies it
    to the one command."""
    step = install_step()
    assert "export PYTHONPATH" not in step
    assert "export INDEX_CAPTURE" not in step
    assert step.index("PYTHONPATH=/tmp/index_capture") > step.index("await_index.py"), (
        "the capture is set before the wait runs, so the wait would import it"
    )


def test_a_local_build_reports_nothing_as_well_as_waiting_for_nothing() -> None:
    """Both halves ride the one gate. `CAPTURE` starts empty and is only filled
    inside the `AWAIT_INDEX_TIMEOUT` branch, so `docker build docker/` prints
    exactly what it printed before any of this existed."""
    step = install_step()
    assert "CAPTURE= \\" in step, "CAPTURE has no empty default, so it may leak"
    gate = step.index('[ "${AWAIT_INDEX_TIMEOUT}" != "0" ]')
    closed = step.index("fi")
    assert gate < step.index('CAPTURE="INDEX_CAPTURE=1') < closed, (
        "pip's half of the capture is turned on outside the timeout gate"
    )


def test_no_debian_package_is_asked_for_by_an_exact_version() -> None:
    """An exact version breaks the build when the repository or the base moves
    past it. Where the base is behind, a package is asked for by a minimum, in
    one `apt-get satisfy`: `dependency-audit.yml` reads that one list and asks
    the base whether it still needs it. The Dockerfile may hold no list, and
    holds none since 2026-12-28."""
    code = "\n".join(
        line for line in dockerfile().splitlines() if not line.startswith("#")
    )
    assert code.count("apt-get satisfy") <= 1
    [install] = re.findall(r"apt-get install[^&]*", code)
    assert install.split()[-1] in {"git", "\\"}
    assert "=" not in install
    # Refuses an item that is not `package (>= version)`, and a second list.
    minimums(dockerfile())


def test_no_file_in_the_image_keeps_a_setuid_or_setgid_bit() -> None:
    """The Dockerfile clears every setuid and setgid bit, and the smoke test
    fails on an image where one is left.

    The bits are cleared after the last step that installs anything, so that
    nothing installed later brings one back, and before `USER`, the one point
    that is both after every install and still root. The smoke test is the
    half that reads the image built, because a `find` that matched nothing
    here would be green on a Dockerfile that cleared nothing.
    """
    text = dockerfile()
    clear = "RUN find / -xdev -perm /6000 -type f -exec chmod a-s {} +"
    assert clear in text, "the Dockerfile does not clear setuid and setgid bits"
    at = text.index(clear)
    for install in ("apt-get install", "apt-get satisfy", "pip install", "useradd"):
        assert install in text or install == "apt-get satisfy", install
        assert text.rfind(install) < at, (
            f"`{install}` comes after the bits are cleared, and may bring one back"
        )
    assert at < text.index("\nUSER digline"), (
        "the bits are cleared after `USER digline`, where chmod is not root"
    )
    script = smoke()
    assert "--user 0 --entrypoint find" in script
    assert "-perm /6000 -type f" in script
    assert 'if [ -n "$privileged" ]; then' in script
