# The official digline image: the CLI, the three provider plugins, and nothing
# else. What it promises and what it deliberately does not is in README.md
# beside this file.
#
# The build context is *this directory*, not the repository root — nothing is
# copied in, every byte of the image comes from PyPI, and a small context keeps
# the daemon from being handed a checkout with a virtualenv in it:
#
#     docker build docker/ -t digline:local
#
# `await_index.py` beside this file is read during the build through a bind
# mount and never lands in a layer. It is a byte-for-byte copy of
# `.github/await_index.py`, and `tests/test_docker.py` holds the two identical.
# Pinned by digest, not by tag: `python:3.12-slim` is a moving target, and an
# image that cannot say which base it was built on cannot answer the one
# question an advisory asks. The digest is the multi-arch index, so the amd64
# and arm64 builds both resolve from it. Dependabot opens the bump — the tag in
# the comment is what a human reads, the digest is what the build obeys.
# Moved by hand on 2026-11-30, before Dependabot opened it, for Trivy's code
# scanning alerts of 2026-11-23 against the image the last release published:
# the index read from Docker Hub that day, created 2026-11-24. On linux/amd64
# and linux/arm64 it carries the glibc and zlib1g those alerts name as fixed,
# which the base before it did not. The krb5 libraries and libnghttp2-14 are
# not in the base: they come with `git`, below, and the same step run on this
# base installed the versions the alerts name as fixed. The versions read are
# in the pull request that moved it.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

# The versions are written here and nowhere else. `tests/test_docker.py` holds
# them to the versions this workspace declares, and the publishing workflow
# reads the tags back out of this file rather than repeating them — so an image
# that lags a release fails in the repository, before anything reaches a
# registry.
ARG DIGLINE_VERSION=1.10.0
ARG DIGLINE_ANTHROPIC_VERSION=0.11.1
ARG DIGLINE_OPENAI_VERSION=0.9.0
ARG DIGLINE_BEDROCK_VERSION=0.12.0

# Passed by the workflow, empty on a local build. Empty is the honest value: a
# revision label that names a commit the image was not built from is worse than
# one that is absent.
ARG VCS_REF=""

LABEL org.opencontainers.image.title="digline"
LABEL org.opencontainers.image.description="Regression testing for LLM output, against a baseline committed in your own repo."
LABEL org.opencontainers.image.source="https://github.com/digline/digline"
LABEL org.opencontainers.image.version="${DIGLINE_VERSION}"
LABEL org.opencontainers.image.revision="${VCS_REF}"
LABEL org.opencontainers.image.licenses="Apache-2.0"

# A run records the commit it was produced from, and that field is half of what
# a report shows a reader: "tested under which commit". Without git in the
# image it is silently `null` on every run — the CLI treats being outside a
# repository as normal, which is right, and here it would be wrong.
#
# `safe.directory '*'` because the repository arrives as a bind mount owned by
# whoever owns it on the host, which is not the container's user. git refuses a
# tree it considers someone else's, `git_commit()` reads that refusal as "no
# commit", and the run loses the field with nothing said. The scope of the
# blanket is one container that already has the whole tree mounted into it.
#
# *Added 2026-12-06, for digline 1.5.3; remove these pins when the base
# carries these versions.* The four packages pinned beside `git` come from
# Debian 13's security repository (`trixie-security`), which the base's
# sources already list. Trivy's code scanning alerts open on 2026-12-06
# against the image 1.5.2 published, first raised on 2026-11-30 and
# 2026-12-04, name them on linux/arm64, forty alerts in all: libssl3t64, openssl and openssl-provider-legacy, of
# the one `openssl` source, at 3.5.9-1~deb13u1, fixed in 3.5.10-1~deb13u1,
# and libzstd1 at 1.5.7+dfsg-1, fixed in 1.5.7+dfsg-1+deb13u1. The base
# digest above still carries the versions the alerts name, read on
# 2026-12-06 on both platforms, and the repository served the fixed ones.
# An exact version is installed and no other: when the repository stops
# serving it the build fails, which says the time has come to move the
# base digest and drop these pins.
#
# *Added 2026-12-11, the same way and for the same reason.* libc6 and
# libc-bin, of the one `glibc` source, at 2.41-12+deb13u5, fixed in
# 2.41-12+deb13u6 by DSA-6693-1, which Trivy's code scanning alerts of
# 2026-12-11 against the image 1.7.0 published name on both platforms:
# eight CVEs, one of them high, a privilege escalation in AT_SECURE
# programs, and the image carries setuid binaries (`su`, `passwd`). Neither
# `python:3.12-slim` nor `debian:trixie-slim` carried the fixed version that
# day: the tag still resolved to the digest above.
#
# *Added 2026-12-18: two package updates of the base, by a minimum and not a
# pin.* `python:3.12-slim` still resolved to the digest above that day, so
# there was no newer base to move to. `apt-get satisfy` asks for at least a
# version. It fails the build where the repository cannot give it, takes a
# newer one where the repository has moved on, and does nothing on a base that
# already carries it. An exact pin fails in the last two cases: the version is
# no longer served, or the install would be a downgrade. So this line needs no
# removal for a build to pass; drop it when the base carries these versions.
RUN apt-get update \
 && apt-get install --yes --no-install-recommends git \
      libc6=2.41-12+deb13u6 \
      libc-bin=2.41-12+deb13u6 \
      libssl3t64=3.5.10-1~deb13u1 \
      openssl=3.5.10-1~deb13u1 \
      openssl-provider-legacy=3.5.10-1~deb13u1 \
      libzstd1=1.5.7+dfsg-1+deb13u1 \
 && apt-get satisfy --yes --no-install-recommends \
      "login.defs (>= 1:4.17.5-0+deb13u1), passwd (>= 1:4.17.5-0+deb13u1)" \
 && rm -rf /var/lib/apt/lists/* \
 && git config --system --add safe.directory '*'

# The base ships the `pip` its Python bundles, and a newer base digest does not
# move it: on 2026-10-27 the newest `python:3.12-slim` still carried 25.0.1,
# which the image scan reported against six advisories. This image is pulled
# and scanned by people who cannot read our reasons for leaving one in, and a
# derived image installs its suite's dependencies with this `pip`, so it is
# upgraded, to an exact version, before anything is installed with it.
#
# **Dependabot does not move this**: it reads the `FROM` line, not an `ARG`.
# Its keeper is `.github/workflows/image-scan.yml`, the weekly scan of the
# published image: if this version ages into an advisory with a fix, trivy
# reports it there; if it ages without one, it does not matter. Moving it is
# by hand, and `tests/test_docker.py` holds it to an exact version.
#
# **And to the bytes of that version**: `PIP_SHA256` is the sha256 of the
# `py3-none-any` wheel PyPI serves for it, read from
# `https://pypi.org/pypi/pip/<version>/json`, and `--require-hashes` refuses any
# other file. Moving the version means moving the digest in the same commit; a
# version moved alone fails the build on the hash, which is the point.
ARG PIP_VERSION=26.2.2
ARG PIP_SHA256=fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70
RUN printf 'pip==%s --hash=sha256:%s\n' "${PIP_VERSION}" "${PIP_SHA256}" > /tmp/pip.txt \
 && pip install --no-cache-dir --require-hashes --upgrade -r /tmp/pip.txt \
 && rm /tmp/pip.txt

# How long to wait, from inside this build, for the index to serve the four
# pins below. **0 — the default — waits for nothing**, so a local
# `docker build` behaves exactly as it always did. The release and CI builds
# pass a timeout.
#
# Why here and not only on the runner: the runner-side wait in both workflows
# ran and passed, and `pip` then failed 16–20s later inside the build, served
# the previous version as the newest — on two releases in a row. The build
# resolves from its own network namespace, which can reach a different PyPI edge
# from the runner's, so a wait that polls one edge does not protect a consumer
# that polls another. The wait therefore runs in the same step as the install,
# from the same container, and fails by naming the exact version this consumer
# was not served.
ARG AWAIT_INDEX_TIMEOUT=0

# Into the system site-packages rather than a virtualenv: a suite with its own
# dependencies derives this image and installs them with `pip install`, and
# they have to land where digline already is.
#
# One `RUN` for the wait and the install, so a cached install can never be
# separated from the wait that protected it.
#
# **The second mount is the other half of the index-divergence capture**, and it
# is the same file twice: `await_index.py` mounted under `sitecustomize.py`, the
# name `site` imports a customising module by, on the `PYTHONPATH` of the `pip`
# command and of nothing else. When
# `INDEX_CAPTURE` is set it reports every `/simple/` page `pip` resolves — the
# server, the cache state, the object, the time — in the same `index-capture`
# line shape the wait prints, so the two requests can be compared field by
# field. Why here and not in a step of its own: a later step could only make a
# *third* request, to whichever server answers next, and the failure is a
# disagreement between these two.
#
# Both are inside the same `AWAIT_INDEX_TIMEOUT` gate, so a local
# `docker build docker/` waits for nothing and reports nothing, exactly as
# before. `PYTHONPATH` prefixes the `pip` command alone: exported, the wait's own
# process would import the file a second time and report its own request twice.
RUN --mount=type=bind,source=await_index.py,target=/tmp/await_index.py \
    --mount=type=bind,source=await_index.py,target=/tmp/index_capture/sitecustomize.py \
    CAPTURE= \
 && if [ "${AWAIT_INDEX_TIMEOUT}" != "0" ]; then \
      TIMEOUT="${AWAIT_INDEX_TIMEOUT}" INTERVAL=15 python3 /tmp/await_index.py \
        "digline==${DIGLINE_VERSION}" \
        "digline-anthropic==${DIGLINE_ANTHROPIC_VERSION}" \
        "digline-openai==${DIGLINE_OPENAI_VERSION}" \
        "digline-bedrock==${DIGLINE_BEDROCK_VERSION}"; \
      CAPTURE="INDEX_CAPTURE=1 PYTHONPATH=/tmp/index_capture"; \
    fi \
 && env ${CAPTURE} pip install --no-cache-dir \
      "digline==${DIGLINE_VERSION}" \
      "digline-anthropic==${DIGLINE_ANTHROPIC_VERSION}" \
      "digline-openai==${DIGLINE_OPENAI_VERSION}" \
      "digline-bedrock==${DIGLINE_BEDROCK_VERSION}" \
 && digline --help > /dev/null

# The suite is imported from the mounted repository, so the bytecode Python
# would write for it lands in the *user's* tree, under whatever uid the
# container runs as. A cache directory nobody asked for and half of them cannot
# delete is not a thing to leave behind.
ENV PYTHONDONTWRITEBYTECODE=1

# Non-root. `--user "$(id -u)"` overrides this where the mounted repository is
# owned by another uid; README.md beside this file says when and why.
RUN groupadd --gid 1000 digline \
 && useradd --uid 1000 --gid 1000 --create-home digline \
 && mkdir -p /work \
 && chown digline:digline /work

# No file in the image keeps a setuid or setgid bit. The base and `git` bring
# eleven: `su`, `passwd`, `chsh`, `chfn`, `gpasswd`, `newgrp`, `mount` and
# `umount` setuid root, and `chage`, `expiry` and `unix_chkpwd` setgid
# `shadow` (read in the image 1.7.0 published, on 2026-12-11). digline runs
# as the user it is started as and never gains a privilege, so a bit that
# lets a process gain one is attack surface and nothing else: on 2026-12-11
# a glibc CVE escalated through exactly those programs. A derived image that
# needs root says `USER root`, as README.md beside this file shows, which
# needs none of them. Last, so that nothing installed above brings one back,
# and `-xdev` keeps the walk to the image's own filesystem.
# `docker/smoke.sh` fails on an image where any is left.
RUN find / -xdev -perm /6000 -type f -exec chmod a-s {} +
USER digline

# `.digline/` belongs to the repository, never to the image: the repository is
# mounted here, and everything the run writes is written into it.
WORKDIR /work

ENTRYPOINT ["digline"]
# So that a bare `docker run ghcr.io/digline/digline` says what it is
# instead of an argparse usage line and exit 2.
CMD ["--help"]
