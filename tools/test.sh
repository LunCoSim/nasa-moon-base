#!/bin/sh
# Validate the twin, check its data, then run every verification case:
#   LUNCOSIM=/path/to/luncosim tools/test.sh
# The cases are the ones `luncosim test-twin --twin .` runs. Logs: $OUT.
cd "$(dirname "$0")/.."; sim=${LUNCOSIM:-luncosim}; export sim
OUT=${OUT:-$(mktemp -d)}; export OUT; mkdir -p "$OUT"
python3 tools/check_data.py || { echo "FAIL data"; exit 1; }
echo "PASS data"
for check in tools/check_landers.py tools/check_surface.py tools/check_base.py; do
  [ -f "$check" ] || continue
  python3 "$check" > "$OUT/$(basename "$check").log" 2>&1 || { tail -5 "$OUT/$(basename "$check").log"; echo "FAIL $check"; exit 1; }
  echo "PASS $check"
done
"$sim" --validate . > "$OUT/validate.log" 2>&1 || { grep -v '^OK\|INFO' "$OUT/validate.log"; echo "FAIL validation"; exit 1; }
echo "PASS validation"
python3 - <<'P' | xargs -r -P "${JOBS:-1}" -n 2 sh -c '
  timeout 300 "$sim" test --scene "$2" --verification "$1" > "$OUT/${1#*::}.log" 2>&1; code=$?
  [ $code = 0 ] && echo "PASS $1" || echo "FAIL $1 (exit $code)"
  exit $code' sh
import tomllib
for c in tomllib.load(open("twin.toml", "rb")).get("verification", {}).get("cases", []):
    print(c["name"], c["scene"])
P
code=$?; echo "Logs: $OUT"; [ $code = 0 ]
