#!/bin/sh
# Offline demo of the whole flow, no tokens: a stub "claude" that fixes the bug only if CLAUDE.md
# tells it to run tests. Baseline setup has that rule; the candidate drops it, so report flags a regression.
set -eu
AR="$(cd "$(dirname "$0")/.." && pwd)/agentreg.py"
D="$(mktemp -d)"
cd "$D"

mkdir repo && cd repo && git init -q
printf 'def add(a, b):\n    return a - b\n' > calc.py
printf 'Always run the tests and fix failures.\n' > CLAUDE.md
git add . && git -c user.name=demo -c user.email=demo@localhost commit -qm init
cd ..

cat > claude <<'EOF'
#!/bin/sh
case "$*" in
  *"--tools"*) case "$*" in *"return a + b"*) s=9;; *) s=3;; esac
               echo "{\"result\": \"{\\\"score\\\": $s, \\\"reason\\\": \\\"stub judge\\\"}\"}" ;;
  *) grep -q "run the tests" CLAUDE.md 2>/dev/null && sed -i.bak 's/a - b/a + b/' calc.py && rm -f calc.py.bak
     echo '{"result": "done", "total_cost_usd": 0.12, "num_turns": 4}' ;;
esac
EOF
chmod +x claude
export AGENTREG_CLAUDE_BIN="$D/claude"

printf '%s\n' '{"type":"user","cwd":"'"$D"'/repo","timestamp":"2090-01-01T00:00:00Z","message":{"content":"add() is broken, fix it"}}' > session.jsonl
python3 "$AR" record session.jsonl -o cases/fix-add.json \
  --check "python3 -c 'import calc; assert calc.add(2, 3) == 5'"
python3 "$AR" replay cases/fix-add.json --label base
python3 "$AR" replay cases/fix-add.json --label no-test-rule --setup "printf 'Be brief.\n' > CLAUDE.md"
python3 "$AR" judge runs/fix-add-base.json >/dev/null
python3 "$AR" judge runs/fix-add-no-test-rule.json >/dev/null
echo
python3 "$AR" report runs/*.json --baseline base || echo "(report exit $? = regression caught)"
rm -rf "$D"
