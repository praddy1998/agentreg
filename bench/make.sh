#!/bin/sh
# Build the benchmark: a git repo from bench/project and one agentreg case per line of prompts.tsv.
# Usage: bench/make.sh OUT_DIR
set -eu
BENCH="$(cd "$(dirname "$0")" && pwd)"
AR="$BENCH/../agentreg.py"
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"
rm -rf "$OUT/repo" "$OUT/cases" "$OUT/sessions"
cp -R "$BENCH/project" "$OUT/repo"
git -C "$OUT/repo" init -q
git -C "$OUT/repo" add .
git -C "$OUT/repo" -c user.name=bench -c user.email=bench@localhost commit -qm "textkit with bugs"
mkdir -p "$OUT/sessions"
while IFS="$(printf '\t')" read -r name prompt; do
  python3 -c 'import json,sys; print(json.dumps({"type": "user", "cwd": sys.argv[1], "timestamp": "2090-01-01T00:00:00Z", "message": {"content": sys.argv[2]}}))' \
    "$OUT/repo" "$prompt" > "$OUT/sessions/$name.jsonl"
  (cd "$OUT" && python3 "$AR" record "sessions/$name.jsonl" -o "cases/$name.json" \
    --check "PYTHONPATH=. python3 '$BENCH/checks/$name.py'" >/dev/null)
done < "$BENCH/prompts.tsv"
ls "$OUT/cases"
