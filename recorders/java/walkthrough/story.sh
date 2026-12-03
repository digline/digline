#!/usr/bin/env bash
# The walk of docs/walkthroughs/java-quarkus-bedrock.md, end to end, against
# this tree: digline and digline-bedrock from this checkout, the recorder's
# three files from recorders/java/src/main/java/dev/digline/, the Quarkus
# application in app/ and the Bedrock stand-in in stand_in.py.
#
#   recorders/java/walkthrough/story.sh [DIR]
#
# It builds the application in DIR/triage (a new temporary directory when DIR
# is not given) and prints every step as `$ command` followed by what the
# command printed, standard output and standard error together, then
# `[exit N]`. The page's console blocks are copied from this transcript, with
# paths shortened to `…`. Needs Java 21, Maven, curl and `uv sync
# --all-packages` done in this checkout. Ports: 18790 for the stand-in, 8080
# for the application, 7373 for `digline view`.
set -u
unset VIRTUAL_ENV

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
BASE=${1:-$(mktemp -d)}
WORK="$BASE/triage"
PIDS=()

digline() { uv run --no-sync --project "$REPO" digline "$@"; }

stop() {
    for pid in "${PIDS[@]}"; do
        kill "$pid" 2>/dev/null
        wait "$pid" 2>/dev/null
    done
}
trap stop EXIT

step() {
    printf '$ %s\n' "$1"
    eval "$1" 2>&1
    local code=$?
    printf '[exit %s]\n\n' "$code"
    return 0
}

# A request whose answer carries no newline: one is added, as a terminal shows it.
ask() {
    printf '$ %s\n' "$1"
    eval "$1" 2>&1
    local code=$?
    printf '\n[exit %s]\n\n' "$code"
}

free() { ! curl -s -o /dev/null "http://127.0.0.1:$1/" 2>/dev/null && ! lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

wait_free() {
    for _ in $(seq 1 120); do
        free "$1" && return 0
        echo "story: port $1 is taken, waiting" >&2
        sleep 5
    done
    echo "story: port $1 stayed taken" >&2
    exit 1
}

wait_up() {
    for _ in $(seq 1 120); do
        lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1 && return 0
        sleep 0.5
    done
    echo "story: nothing listens on $1" >&2
    exit 1
}

echo "story: digline $(git -C "$REPO" rev-parse --short=8 HEAD), in $WORK"
mkdir -p "$WORK"
cp -R "$HERE/app/." "$WORK/"
mkdir -p "$WORK/src/main/java/dev/digline"
for f in DiglineRecorder DiglineAws DiglineMessages; do
    cp "$REPO/recorders/java/src/main/java/dev/digline/$f.java" "$WORK/src/main/java/dev/digline/"
done
cd "$WORK" || exit 1
step "mvn -B -q package -DskipTests"

wait_free 18790
"$REPO/.venv/bin/python" "$HERE/stand_in.py" 18790 >"$BASE/stand-in.log" 2>&1 &
PIDS+=($!)
wait_up 18790

step "digline record on --tenant acme"

JAVA='DIGLINE_ROOT=$PWD AWS_ENDPOINT_URL_BEDROCK_RUNTIME=http://127.0.0.1:18790 AWS_REGION=us-east-1 AWS_ACCESS_KEY_ID=fake AWS_SECRET_ACCESS_KEY=fake java -jar target/quarkus-app/quarkus-run.jar'
wait_free 8080
( eval "exec env $JAVA" ) >"$BASE/app.log" 2>&1 &
PIDS+=($!)
wait_up 8080

ask "curl -s -X POST --data 'I need a refund for the broken lamp.' http://127.0.0.1:8080/triage/invoke"
ask "curl -s -X POST --data 'When will my parcel be delivered?' http://127.0.0.1:8080/triage/invoke"
ask "curl -s -X POST --data 'Where is my refund for the blue jacket?' http://127.0.0.1:8080/triage/converse"
ask "curl -s -X POST --data 'My parcel has not arrived yet.' http://127.0.0.1:8080/triage/converse"
ask "curl -s -X POST --data 'I want my money back for the shoes.' http://127.0.0.1:8080/triage/converse"
ask "curl -s -X POST --data 'The delivery was late again.' http://127.0.0.1:8080/triage/converse"
ask "curl -s -X POST --data 'Summarise this ticket.' http://127.0.0.1:8080/triage/titan"
sleep 2

printf '$ %s\n' "$JAVA"
cat "$BASE/app.log"
printf '[still running]\n\n'

step "digline record status --tenant acme"

mkdir -p eval
cd eval || exit 1
step "digline suggest --suite triage --tenant acme --repository private --root .."
cp suite.proposed.toml suite.toml
"$REPO/.venv/bin/python" "$HERE/walk.py" adopt suite.toml
step "diff suite.proposed.toml suite.toml"
cd .. || exit 1

wait_free 7373
"$REPO/.venv/bin/digline" view --suite eval/suite.toml --allow-record >"$BASE/view.log" 2>&1 &
VIEW=$!
for _ in $(seq 1 60); do
    /usr/bin/grep -q 'digline view on' "$BASE/view.log" && break
    sleep 0.5
done
printf '$ %s\n' "digline view --suite eval/suite.toml --allow-record"
head -1 "$BASE/view.log"
kill "$VIEW" 2>/dev/null
wait "$VIEW" 2>/dev/null
printf '[stopped]\n\n'

step "digline record import --tenant acme --suite eval/suite.toml"
digline record import --tenant acme --suite eval/suite.toml >"$BASE/listing.txt" 2>&1
MARKS=$("$REPO/.venv/bin/python" "$HERE/walk.py" pick "$BASE/listing.txt" first)
step "digline record import --tenant acme --suite eval/suite.toml $MARKS --by 'Ada Lovelace'"

RUN='AWS_ENDPOINT_URL_BEDROCK_RUNTIME=http://127.0.0.1:18790 AWS_DEFAULT_REGION=us-east-1 AWS_ACCESS_KEY_ID=fake AWS_SECRET_ACCESS_KEY=fake digline run --suite eval/suite.toml'
step "$RUN"
step "digline promote --suite eval/suite.toml --run latest --replacing none"

ask "curl -s -X POST --data 'I want a refund for order 42.' http://127.0.0.1:8080/triage/converse"
sleep 2
digline record import --tenant acme --suite eval/suite.toml >"$BASE/listing.txt" 2>&1
MARKS=$("$REPO/.venv/bin/python" "$HERE/walk.py" pick "$BASE/listing.txt" order)
step "digline record import --tenant acme --suite eval/suite.toml $MARKS --by 'Ada Lovelace'"
step "$RUN"
step "digline explain --suite eval/suite.toml --run latest"
step "digline compare --suite eval/suite.toml --run latest"

printf 'story: the application, at the end\n'
cat "$BASE/app.log"
