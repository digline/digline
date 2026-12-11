#!/usr/bin/env bash
# The front page's quickstart, run inside the image.
#
#     docker/smoke.sh [image]        # default: digline:smoke
#
# The one test that exercises what the image actually *is* — the entrypoint,
# the working directory, the uid, and a repository arriving as a bind mount.
# Nothing here reads the source tree except `README.md`, on purpose: the image
# installs digline from PyPI, so what it runs has to be what a reader would
# run, from the page a reader would copy it off.
#
# It lives in a file rather than inside a workflow because two workflows run
# it: `ci.yml` builds the image without pushing and calls this, and
# `docker-publish.yml` calls it before the push. A second copy of a seventy-line
# smoke test would drift, and the copy that drifts is always the one guarding
# the release.
#
# Run it from the repository root. It needs `docker`, `python3`, a `README.md`
# beside it, and `docker/smoke_suite.py`.
set -euo pipefail

IMAGE="${1:-digline:smoke}"
work="${RUNNER_TEMP:-${TMPDIR:-/tmp}}/digline-smoke"
rm -rf "$work" && mkdir -p "$work"

# Extracted from README.md rather than copied into this file: a second copy of
# the suite would drift. The page holds more than one suite, and
# `tests/test_readme.py` replays each of them; this takes the quickstart by the
# name its `Suite(...)` declares. `docker/smoke_suite.py` does the taking, and
# `tests/test_docker.py` runs it against the page in every gate, because this
# script runs only when `docker/` or a workflow moves.
python3 docker/smoke_suite.py extract README.md "$work/suite.py"

# No file in the image keeps a setuid or setgid bit: the Dockerfile clears
# them, and this is what holds it. As root, so that no directory the walk
# cannot read hides one. Read into a variable rather than piped into `grep`:
# under `pipefail` a `find` that failed would read as an image with none, and
# here `set -e` stops the script on it instead.
privileged="$(docker run --rm --user 0 --entrypoint find "$IMAGE" \
  / -xdev -perm /6000 -type f)"
if [ -n "$privileged" ]; then
  echo "the image keeps a setuid or setgid bit on:"
  echo "$privileged"
  exit 1
fi

# `--user`, because the checkout is not owned by the image's uid 1000 — the
# case README.md documents, run here rather than only described.
digline() {
  docker run --rm --user "$(id -u):$(id -g)" -v "$work:/work" "$IMAGE" "$@"
}

digline --help > /dev/null
digline run --suite suite.py
# A fresh directory has no baseline, so the first promotion replaces none.
digline promote --suite suite.py --run latest --replacing none

# "Now make it worse": the sign-off leaves the second answer, which is the
# regression the front page shows.
python3 docker/smoke_suite.py worsen "$work/suite.py"

digline run --suite suite.py
set +e
digline compare --suite suite.py --run latest
status=$?
set -e
if [ "$status" -ne 1 ]; then
  echo "compare should have exited 1 on a worse run, exited $status"; exit 1
fi

# Decision 2 of CLAUDE.md, checked on the filesystem: everything the run wrote
# is in the mounted repository, and it belongs to the user who owns that
# repository rather than to root.
test -f "$work/.digline/northwind/baselines/support.json"
test -d "$work/.digline/northwind/runs/support"
test -f "$work/.digline/.gitignore"
if find "$work/.digline" ! -user "$(id -u)" -print -quit | grep -q .; then
  echo "the run left files the caller does not own:"
  find "$work/.digline" ! -user "$(id -u)" -ls
  exit 1
fi
echo "quickstart ok: exit 0 before the break, exit 1 after it"
