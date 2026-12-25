#!/bin/sh
# Generate every USD layer with a LunCoSim of its own:
#   LUNCOSIM=/path/to/luncosim tools/build.sh [part of a layer's path, comma-separated]
set -e
cd "$(dirname "$0")/.."
# Pages and the panel's index made from data/: no simulator needed.
python3 tools/make_references.py; python3 tools/make_plan.py; python3 tools/build/panel.py
port=${PORT:-4177}; log=$(mktemp)
"${LUNCOSIM:-luncosim}" --no-ui --api "$port" > "$log" 2>&1 & pid=$!
trap 'kill $pid 2>/dev/null' EXIT
for _ in $(seq 120); do curl -sf -o /dev/null "http://127.0.0.1:$port/api/ready" && break; sleep 1; done
python3 tools/build_scenes.py --api "$port" --only "${1:-}"
