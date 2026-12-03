#!/usr/bin/env bash
# Replay docs/walkthroughs/python-three-prompts.md end to end, so its console
# blocks can be read against a fresh transcript of this tree.
#
#   tests/_story_python_replay.sh [WORK_DIR]
#
# WORK_DIR (default: a new temporary directory; if given, it must not hold
# `hiring/`) receives:
#
#   hiring/          the story's project, its files the page's python blocks.
#   hiring/.venv/    Python 3.13 with what the page says was installed:
#                    digline, digline-anthropic and pytest-digline, editable
#                    from this checkout, and their dependencies at the
#                    versions uv.lock pins. No other plugin, so the lines that
#                    list what is installed are the page's environment and not
#                    this checkout's.
#   transcript.txt   every command the page shows, prefixed `$ `, then what it
#                    printed, standard output and standard error together,
#                    then `[exit N]`. Paths under WORK_DIR are shortened to `…`
#                    as the page shortens them.
#
# The application and the judge are answered by the stand-in for the Messages
# API, tests/_story_python_stand_in.py, on the page's port, 18799, which must
# be free. No call leaves the machine except uv's, to install the pinned
# dependencies. Nothing is written in this repository.
#
# What it does not do: open a browser. `digline view` is started long enough
# to print its first line, then stopped, and the yes and no the page gives on
# the view's form are written by `digline record import`, the command the view
# prints under its button. Each answer is chosen by its text from the listing
# the same command prints.
#
# A shell script and not a test: nothing collects it, and it asserts nothing.
# Reading the transcript against the page is the replay.
# tests/test_story_python_many_prompts.py holds the application's part.

set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PAGE="$REPO/docs/walkthroughs/python-three-prompts.md"
WORK="$(cd "${1:-$(mktemp -d)}" && pwd -P)"
APP="$WORK/hiring"
OUT="$WORK/transcript.txt"
PORT=18799
unset VIRTUAL_ENV

if [ -e "$APP" ]; then
    echo "refused: $APP exists; give a WORK_DIR without it" >&2
    exit 2
fi
if curl -s -o /dev/null "http://127.0.0.1:$PORT/"; then
    echo "refused: something already answers on 127.0.0.1:$PORT" >&2
    exit 2
fi
mkdir -p "$APP"
: >"$OUT"

# The environment: the lock's pins, then the three packages from this tree.
uv venv --quiet --python 3.13 "$APP/.venv"
(cd "$REPO" && uv export --quiet --frozen --no-hashes --no-dev --no-emit-workspace \
    --package digline-anthropic --package pytest-digline -o "$WORK/requirements.txt")
uv pip install --quiet --python "$APP/.venv/bin/python" -r "$WORK/requirements.txt"
uv pip install --quiet --python "$APP/.venv/bin/python" --no-deps \
    -e "$REPO" -e "$REPO/packages/digline-anthropic" -e "$REPO/packages/pytest-digline"
export PATH="$APP/.venv/bin:$PATH"
python -c 'import anthropic, sys; print("anthropic", anthropic.__version__, "· Python", sys.version.split()[0])' >"$WORK/versions.txt"
git -C "$REPO" rev-parse --short=8 HEAD >>"$WORK/versions.txt"

# The page's python blocks, in order, each to blocks/<n>-<name>.
mkdir -p "$WORK/blocks"
awk -v dir="$WORK/blocks" '
    /^```python$/ { inside = 1; n++; file = ""; next }
    inside && /^```$/ { inside = 0; close(file); next }
    inside && file == "" { file = sprintf("%s/%d-%s", dir, n, $2) }
    inside { print > file }
' "$PAGE"
put() { cp "$WORK/blocks/$1" "$APP/$2"; }

# step DIR SHOWN -- ARGV...: print `$ SHOWN`, run ARGV in DIR, record both.
step() {
    local dir="$1" shown="$2"
    shift 3
    {
        printf '$ %s\n' "$shown"
        local status=0
        (cd "$dir" && "$@") 2>&1 || status=$?
        printf '[exit %s]\n\n' "$status"
    } | sed "s#$WORK#…#g" >>"$OUT"
}

BASE="ANTHROPIC_BASE_URL=http://127.0.0.1:$PORT"
KEY="ANTHROPIC_API_KEY=fake"

python "$REPO/tests/_story_python_stand_in.py" "$PORT" &
STAND_IN=$!
trap 'kill "$STAND_IN" 2>/dev/null || true' EXIT
for _ in $(seq 50); do
    curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break
    sleep 0.2
done

# Day one: recording.
put 1-prompts.py prompts.py
put 2-hiring.py hiring.py
put 3-traffic.py traffic.py
step "$APP" "digline record on --tenant acme" -- digline record on --tenant acme
step "$APP" "$BASE $KEY python traffic.py" -- env "$BASE" "$KEY" python traffic.py
step "$APP" "digline record status --tenant acme" -- digline record status --tenant acme
put 4-prompts.py prompts.py
step "$APP" "$BASE $KEY python traffic.py" -- env "$BASE" "$KEY" python traffic.py
step "$APP" "digline record status --tenant acme" -- digline record status --tenant acme

# Day two: one proposal per suite, each from eval/<suite>/.
for suite in screening job-ad candidate-reply; do
    mkdir -p "$APP/eval/$suite"
    step "$APP/eval/$suite" "digline suggest --suite $suite --tenant acme --repository private --root ../.." \
        -- digline suggest --suite "$suite" --tenant acme --repository private --root ../..
done

# Adopting: the three lines the page's diff shows, with each suite's rubric.
adopt() {
    local suite="$1" rubric="$2"
    sed -e 's|^# environment = WRITE: mandatory, with no default: where it runs$|environment = "dev"|' \
        -e "s|^  rubric = \"WRITE: one question a good answer says yes to\"  # placeholder: yours to write\$|  rubric = \"$rubric\"|" \
        -e 's|^  judge = "provider/model"  # placeholder: yours to write, docs/declarative.md#the-judge-by-coordinates$|  judge = "anthropic/claude-haiku-4-5"|' \
        "$APP/eval/$suite/suite.proposed.toml" >"$APP/eval/$suite/suite.toml"
}
adopt screening "Does the fit follow from the CV and the job?"
adopt job-ad "Does the ad name the role, the city and the way of working?"
adopt candidate-reply "Does the reply answer the candidate's question?"

# The two setups, as job-ad's proposal names them.
SETUPS=$(/usr/bin/grep -o -e '--setup [0-9a-f]\{8\} [0-9a-f]\{8\} --show-setup' "$OUT" | head -1 | cut -d' ' -f2,3)
# shellcheck disable=SC2086
step "$APP" "digline record compare --tenant acme --suite eval/job-ad/suite.toml --setup $SETUPS --show-setup" \
    -- digline record compare --tenant acme --suite eval/job-ad/suite.toml --setup $SETUPS --show-setup
step "$APP/eval/screening" "diff suite.proposed.toml suite.toml" -- diff suite.proposed.toml suite.toml

# The view, long enough for its first line.
VIEWLOG="$WORK/view.log"
(cd "$APP" && exec digline view --suite eval/screening/suite.toml --allow-record --port 7381 >"$VIEWLOG" 2>&1) &
VIEW=$!
for _ in $(seq 100); do
    [ -s "$VIEWLOG" ] && break
    sleep 0.2
done
kill "$VIEW" 2>/dev/null || true
wait "$VIEW" 2>/dev/null || true
{
    printf '$ %s\n' "digline view --suite eval/screening/suite.toml --allow-record --port 7381"
    head -1 "$VIEWLOG"
    printf '[stopped]\n\n'
} | sed "s#$WORK#…#g" >>"$OUT"

# answer_id SUITE TEXT: the id of the electable answer whose text holds TEXT,
# read from the listing `digline record import` prints.
answer_id() {
    (cd "$APP" && digline record import --tenant acme --suite "eval/$1/suite.toml") |
        awk -v want="$2" '
            /^  cap-[0-9a-f]+-[0-9a-f]+ · / { id = $1 }
            /^    answer: / { answer = $0 }
            /^    electable$/ && index(answer, want) { print id; exit }
        '
}
review() {
    local suite="$1"
    shift
    step "$APP" "digline record import --tenant acme --suite eval/$suite/suite.toml $* --by 'Ada Lovelace'" \
        -- digline record import --tenant acme --suite "eval/$suite/suite.toml" "$@" --by 'Ada Lovelace'
}
review screening \
    --good "$(answer_id screening 'Python and Django')" \
    --good "$(answer_id screening 'No backend work')" \
    --bad "$(answer_id screening 'Java is a backend')"
review job-ad \
    --good "$(answer_id job-ad 'Milan, hybrid')" \
    --good "$(answer_id job-ad 'fully remote from Rome')"
review candidate-reply \
    --good "$(answer_id candidate-reply 'ten working days')" \
    --good "$(answer_id candidate-reply 'Apply to each role')"

# Three runs, and a person's promotion of each.
for suite in screening job-ad candidate-reply; do
    step "$APP" "$BASE $KEY digline run --suite eval/$suite/suite.toml" \
        -- env "$BASE" "$KEY" digline run --suite "eval/$suite/suite.toml"
done
for suite in screening job-ad candidate-reply; do
    step "$APP" "digline promote --suite eval/$suite/suite.toml --run latest --replacing none" \
        -- digline promote --suite "eval/$suite/suite.toml" --run latest --replacing none
done

# Three gates.
put 5-later.py later.py
step "$APP" "$BASE $KEY python later.py" -- env "$BASE" "$KEY" python later.py
review candidate-reply --bad "$(answer_id candidate-reply 'I do not know')"
for suite in screening job-ad candidate-reply; do
    step "$APP" "$BASE $KEY digline run --suite eval/$suite/suite.toml" \
        -- env "$BASE" "$KEY" digline run --suite "eval/$suite/suite.toml"
done
for suite in screening job-ad candidate-reply; do
    step "$APP" "digline compare --suite eval/$suite/suite.toml --run latest" \
        -- digline compare --suite "eval/$suite/suite.toml" --run latest
done
SUITES="--digline-suite eval/screening/suite.toml --digline-suite eval/job-ad/suite.toml --digline-suite eval/candidate-reply/suite.toml"
# shellcheck disable=SC2086
step "$APP" "pytest -q -p no:cacheprovider $SUITES" -- pytest -q -p no:cacheprovider $SUITES

echo "versions: $(tr '\n' ' ' <"$WORK/versions.txt")"
echo "transcript: $OUT"
