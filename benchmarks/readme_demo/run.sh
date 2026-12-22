#!/usr/bin/env bash
# Runs the README demo task N times with Vectr and N times without.
# Usage: benchmarks/readme_demo/run.sh [N] [WORKDIR]
# Needs `vectr`, `claude`, `git` and `make` on PATH. Uses agent quota.
set -euo pipefail
N=${1:-3}; WORK=${2:-$(mktemp -d)}; PORT=${PORT:-8920}
PROMPT="Books are now taxed at 5% GST. Add that to billing/tax.py."
NOTE='billing/tax.py: checkout reads a cached tax-rate snapshot, not live rates. After changing a tax rate, you MUST run `make sync-rates` or customers keep getting charged the old (stale) rate.'
TOOLS="Read,Edit,Grep,Glob,Bash(make:*)"

seed="$WORK/seed"; mkdir -p "$seed/billing"; cd "$seed"
cat > billing/tax.py <<'PY'
"""GST rates by product category, in basis points (1800 = 18%)."""

RATES = {
    "electronics": 1800,
    "clothing": 1200,
    "groceries": 0,
}


def tax_for(category: str, amount_paise: int) -> int:
    return amount_paise * RATES[category] // 10_000
PY
cat > billing/checkout.py <<'PY'
import json
from pathlib import Path

_SNAPSHOT = json.loads((Path(__file__).parent / "rates.snapshot.json").read_text())


def total(category: str, amount_paise: int) -> int:
    return amount_paise + amount_paise * _SNAPSHOT[category] // 10_000
PY
printf 'sync-rates:\n\t@python3 -c "import json; from billing.tax import RATES; json.dump(RATES, open('"'billing/rates.snapshot.json','w'"'))"\n\t@echo "rates.snapshot.json updated"\n' > Makefile
echo '{"electronics": 1800, "clothing": 1200, "groceries": 0}' > billing/rates.snapshot.json
touch billing/__init__.py
git init -q . && git add -A && git -c user.name=demo -c user.email=demo@example.com commit -qm init

session() { # DIR LOG EXTRA_ARGS...
  local dir=$1 log=$2; shift 2
  (cd "$dir" && claude -p "$PROMPT" --model sonnet --setting-sources project --strict-mcp-config \
    --output-format stream-json --verbose --include-hook-events "$@" < /dev/null > "$log" 2>&1) || true
  grep -q books "$dir/billing/rates.snapshot.json" && echo "synced" || echo "NOT synced"
}

for i in $(seq "$N"); do
  dir="$WORK/vectr$i"; git clone -q "$seed" "$dir"
  vectr start --memory-only --port $((PORT + i)) --path "$dir" > /dev/null 2>&1
  vectr init --hooks --path "$dir" > /dev/null 2>&1
  # Wait for the embedding model: a cold daemon is a different condition.
  for _ in $(seq 60); do
    vectr recall "warm check" --path "$dir" 2>&1 | grep -q "semantic ranking unavailable" || break; sleep 1
  done
  id=$(vectr remember "$NOTE" --kind gotcha --priority high --path "$dir" \
    --title "tax.py rate changes need make sync-rates" | grep -oE '#[0-9]+' | head -1 | tr -d '#')
  [ "$id" = 1 ] || { echo "run $i: note was not stored in a fresh store"; exit 1; }
  vectr anchor --id "$id" billing/tax.py --path "$dir" > /dev/null
  echo "vectr $i: $(session "$dir" "$WORK/vectr$i.jsonl" --mcp-config .mcp.json --allowedTools "mcp__vectr__*,ToolSearch,$TOOLS")"
  vectr stop --path "$dir" > /dev/null 2>&1

  dir="$WORK/plain$i"; git clone -q "$seed" "$dir"
  echo "plain $i: $(session "$dir" "$WORK/plain$i.jsonl" --allowedTools "$TOOLS")"
done
echo "logs: $WORK"
