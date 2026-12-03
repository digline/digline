#!/usr/bin/env bash
# docs/walkthroughs/node.md, run end to end: the page's commands in its order,
# each printed as `$ command` and then what it printed, standard output and
# standard error together, which is what the page's console blocks are.
#
#   recorders/node/walkthrough/story.sh            # from the repository's root
#
# digline is this repository's, through `uv run --no-sync`, so run `uv sync
# --all-packages` first; Node's SDKs are recorders/node's, so run `npm ci`
# there first. The project is made in a temporary directory, named at the end,
# and kept. No call leaves the machine: test/stand-in.mjs answers the
# application on 127.0.0.1:18960 and 18961, and the judge on the first.
set -euo pipefail

REPO=$(cd "$(dirname "$0")/../../.." && pwd)
NODE_DIR="$REPO/recorders/node"
DESK=$(mktemp -d)/desk
mkdir -p "$DESK/eval"
cp -R "$NODE_DIR/digline" "$DESK/digline"
cp "$NODE_DIR/walkthrough/app.mjs" "$DESK/app.mjs"
ln -s "$NODE_DIR/node_modules" "$DESK/node_modules"

digline() { uv run --no-sync --project "$REPO" digline "$@"; }
export -f digline
export REPO

PIDS=()
finish() { for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap finish EXIT

# One step: the command as typed, then what it printed. A step may exit
# non-zero, as `compare` does; the exit code is printed after it.
step() {
  local where=$1 typed=$2
  echo
  echo "\$ $typed"
  set +e
  (cd "$where" && bash -c "$typed" 2>&1)
  local code=$?
  set -e
  [ "$code" -eq 0 ] || echo "[exit $code]"
}

APP_ENV='OPENAI_API_KEY=fake OPENAI_BASE_URL=http://127.0.0.1:18960/v1 ANTHROPIC_API_KEY=fake ANTHROPIC_BASE_URL=http://127.0.0.1:18960 AWS_ENDPOINT_URL_BEDROCK_RUNTIME=http://127.0.0.1:18961 AWS_REGION=us-east-1 AWS_ACCESS_KEY_ID=fake AWS_SECRET_ACCESS_KEY=fake'
JUDGE_ENV='OPENAI_BASE_URL=http://127.0.0.1:18960/v1 OPENAI_API_KEY=fake'

start_app() {
  echo
  echo "\$ $APP_ENV node app.mjs"
  (cd "$DESK" && exec env $APP_ENV "$@" node app.mjs >"$DESK/../app.log" 2>&1) &
  PIDS+=($!)
  disown
  for _ in $(seq 1 100); do
    curl -s -o /dev/null http://127.0.0.1:8080/ && break
    sleep 0.1
  done
  cat "$DESK/../app.log"
}

node "$NODE_DIR/test/stand-in.mjs" 18960 >/dev/null 2>&1 &
PIDS+=($!)
sleep 1

echo "# day one"
step "$DESK" "digline record on --tenant acme"
start_app
for ticket in 'Where is my refund for the blue jacket?' 'The parcel never arrived.' 'I want my money back for the shoes.' 'My order has not arrived yet.'; do
  step "$DESK" "curl -s -X POST --data '$ticket' http://127.0.0.1:8080/triage"
done
step "$DESK" "curl -s -X POST --data 'Where is my refund for the blue jacket?' http://127.0.0.1:8080/summary"
step "$DESK" "curl -s -X POST --data 'My parcel is late.' http://127.0.0.1:8080/apology"
step "$DESK" "curl -s -X POST --data 'My parcel is late.' http://127.0.0.1:8080/subject"
sleep 6  # the writer's interval, 5 s by default
step "$DESK" "digline record status --tenant acme"

echo "# day two"
step "$DESK/eval" "digline suggest --suite triage --tenant acme --repository private --root .."
cp "$DESK/eval/suite.proposed.toml" "$DESK/eval/suite.toml"
python3 - "$DESK/eval/suite.toml" <<'EOF'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
for old, new in (
    ("# environment = WRITE: mandatory, with no default: where it runs", 'environment = "dev"'),
    ('  rubric = "WRITE: one question a good answer says yes to"  # placeholder: yours to write', '  rubric = "Is the category right for the ticket?"'),
    ('  judge = "provider/model"  # placeholder: yours to write, docs/declarative.md#the-judge-by-coordinates', '  judge = "openai/gpt-4o-mini"'),
):
    assert text.count(old) == 1, old
    text = text.replace(old, new)
open(path, "w", encoding="utf-8").write(text)
EOF
step "$DESK/eval" "diff suite.proposed.toml suite.toml"

# The view: its first line, then stopped; the writes it serves are made with
# the command it shows.
echo
echo "\$ digline view --suite eval/suite.toml --allow-record"
(cd "$DESK" && exec uv run --no-sync --project "$REPO" digline view --suite eval/suite.toml --allow-record >"$DESK/../view.log" 2>&1) &
VIEW=$!
sleep 4
head -1 "$DESK/../view.log"
kill -TERM "$VIEW" 2>/dev/null || true
wait "$VIEW" 2>/dev/null || true

id_of() {
  uv run --no-sync --project "$REPO" python -c 'import sys; from digline.host.importing import answer_id; print(answer_id({"ticket": sys.argv[1]}, sys.argv[2]))' "$1" "$2"
}
REFUND='{"category":"refund"}'
DELIVERY='{"category":"delivery"}'
OTHER='{"category":"other"}'
A=$(id_of 'Where is my refund for the blue jacket?' "$REFUND")
B=$(id_of 'The parcel never arrived.' "$DELIVERY")
C=$(id_of 'I want my money back for the shoes.' "$OTHER")
D=$(id_of 'My order has not arrived yet.' "$DELIVERY")
step "$DESK" "digline record import --tenant acme --suite eval/suite.toml --good $A --good $B --bad $C --good $D --by 'Ada Lovelace'"
step "$DESK" "$JUDGE_ENV digline run --suite eval/suite.toml"
step "$DESK" "digline promote --suite eval/suite.toml --run latest --replacing none"

echo "# the gate"
step "$DESK" "curl -s -X POST --data 'I want a refund for order 42.' http://127.0.0.1:8080/triage"
sleep 6
E=$(id_of 'I want a refund for order 42.' "$REFUND")
step "$DESK" "digline record import --tenant acme --suite eval/suite.toml --good $E --by 'Ada Lovelace'"
step "$DESK" "$JUDGE_ENV digline run --suite eval/suite.toml"
step "$DESK" "digline compare --suite eval/suite.toml --run latest"
step "$DESK" "digline record import --tenant acme --suite eval/suite.toml --from _unassigned"

echo "# the call site, with return await"
for pid in "${PIDS[@]:1}"; do kill "$pid" 2>/dev/null || true; done
sleep 1
start_app SUBJECT_AWAITS=1
step "$DESK" "curl -s -X POST --data 'My parcel is late.' http://127.0.0.1:8080/subject"
sleep 6
step "$DESK" "digline record import --tenant acme --suite eval/suite.toml --from _unassigned"

echo
echo "# the project: $DESK"
