#!/bin/sh
# Fetch and prepare the NASA elevation maps a fresh clone lacks (231 MB):
#   LUNCOSIM=/path/to/luncosim tools/get_terrain.sh
# It starts a LunCoSim of its own without a window, opens this twin in it, asks
# for every data set Assets.toml declares, waits until LunCoSim reports each as
# available (prepared in .cache/terrain/), and stops that LunCoSim. Run it once;
# after that the scenes open at once. docs/TERRAIN.md, "Getting the terrain".
set -e
cd "$(dirname "$0")/.."
port=${PORT:-4181}; log=$(mktemp)
"${LUNCOSIM:-luncosim}" --no-ui --api "$port" --datasets > "$log" 2>&1 & pid=$!
trap 'kill $pid 2>/dev/null' EXIT
api() { curl -s -X POST "http://127.0.0.1:$port/api/commands" -H 'Content-Type: application/json' \
        -d "{\"type\":\"ExecuteCommand\",\"command\":\"$1\",\"params\":$2}"; }
up=no
for _ in $(seq 120); do
  kill -0 $pid 2>/dev/null || break
  curl -sf -o /dev/null "http://127.0.0.1:$port/api/ready" && { up=yes; break; }
  sleep 1
done
[ $up = yes ] || { echo "LunCoSim did not start: set LUNCOSIM to the luncosim program. Log: $log"; exit 1; }
api OpenTwin "{\"path\":\"$PWD\"}" > /dev/null

# The twin's data sets as LunCoSim lists them: "<id> <available> <state>" a line.
# Nothing is printed when LunCoSim does not answer.
mine() { api ListDatasets '{}' | python3 -c '
import json, sys, tomllib
group = tomllib.load(open("twin.toml", "rb"))["name"]
for d in json.load(sys.stdin).get("data", {}).get("datasets", []):
    if d.get("group") == group: print(d["id"], "yes" if d.get("available") else "no", d.get("state", {}).get("kind", "?"))' 2>/dev/null || true; }
# 0 when every data set is prepared, 1 when not yet; ends the script when LunCoSim is gone or a data set failed.
ready() {
  kill -0 $pid 2>/dev/null || { echo "LunCoSim stopped before the terrain was ready. Log: $log"; exit 1; }
  now=$(mine)
  [ -n "$now" ] || return 1
  case "$now" in *" failed"*) echo "$now"; echo "LunCoSim could not prepare a data set. Log: $log"; exit 1;; esac
  case "$now" in *" no "*) return 1;; esac
  return 0
}

for _ in $(seq 30); do [ -n "$(mine)" ] && break; sleep 1; done      # opening the twin takes a moment
sets=$(mine)
[ -n "$sets" ] || { echo "LunCoSim lists no data set of this twin. Log: $log"; exit 1; }
echo "$sets" | while read -r id available state; do
  [ "$available" = yes ] && { echo "$id is already prepared."; continue; }
  answer=$(api RequestDataset "{\"id\":\"$id\"}")
  case "$answer" in *error*) echo "LunCoSim refused $id: $answer"; exit 1;; esac
  echo "Asked for $id."
done || exit 1
if ready; then echo "Done: the terrain is in .cache/terrain/."; exit 0; fi

echo "Downloading and preparing; a minute or two on a fast line."
for _ in $(seq "${WAIT:-450}"); do
  if ready; then echo "Done: the terrain is in .cache/terrain/."; exit 0; fi
  sleep 2
done
echo "Not ready after the wait:"; mine; echo "Log: $log"; exit 1
