#!/bin/sh
# Run every case under each variant, RUNS times, cases in parallel; judge each run; print the report.
# Usage: bench/run.sh OUT_DIR [RUNS]   (OUT_DIR from make.sh). Real runs use tokens.
# Env: VARIANTS (default "base no-rules haiku sandbox"; codex ones: "codex codex-no-rules"; gemini ones: "gemini gemini-no-rules"),
#      JUDGE (claude|codex|none, default claude), BASELINE (default: first variant),
#      REPLAY_ARGS (extra replay flags, e.g. "--model gpt-oss:20b --timeout 1800"), PARALLEL (default: all cases at once).
set -u
BENCH="$(cd "$(dirname "$0")" && pwd)"
AR="$BENCH/../agentreg.py"
cd "$1"
RUNS="${2:-3}"
VARIANTS="${VARIANTS:-base no-rules haiku sandbox}"
JUDGE="${JUDGE:-claude}"
BASELINE="${BASELINE:-${VARIANTS%% *}}"
# old runs would mix into this report; never delete them (they cost money)
if [ -n "$(ls -A runs 2>/dev/null)" ]; then
  echo "runs/ is not empty in $(pwd): move it away (e.g. mv runs runs.old) or use a new OUT_DIR" >&2
  exit 1
fi
one_case() {
  c="$1"
  for v in $VARIANTS; do
    case "$v" in
      base)     set -- ;;
      no-rules) set -- --setup "rm CLAUDE.md" ;;
      haiku)    set -- --model claude-haiku-5-5 ;;
      sandbox)  set -- --sandbox ;;
      codex)          set -- --agent codex --setup "cp CLAUDE.md AGENTS.md" ;;
      codex-no-rules) set -- --agent codex --setup "rm CLAUDE.md" ;;
      gemini)          set -- --agent gemini --setup "cp CLAUDE.md GEMINI.md" ;;
      gemini-no-rules) set -- --agent gemini --setup "rm CLAUDE.md" ;;
      *) echo "unknown variant $v" >&2; return 1 ;;
    esac
    # shellcheck disable=SC2086 # REPLAY_ARGS is a flag list
    python3 "$AR" replay "cases/$c.json" --label "$v" --runs "$RUNS" --timeout 600 "$@" ${REPLAY_ARGS:-} >/dev/null 2>>"logs/$c.log"
    [ "$JUDGE" = none ] && continue
    for r in runs/"$c-$v".json runs/"$c-$v"-r[0-9]*.json; do  # exact names: "codex" must not match "codex-no-rules"
      [ -e "$r" ] && python3 "$AR" judge "$r" --judge "$JUDGE" >/dev/null 2>>"logs/$c.log"
    done
  done
  echo "done $c"
}
rm -rf logs && mkdir -p logs
PARALLEL="${PARALLEL:-0}"  # 0 = all cases at once; a local model wants 1-2
n=0
for f in cases/*.json; do
  one_case "$(basename "$f" .json)" &
  n=$((n + 1))
  [ "$PARALLEL" -gt 0 ] && [ $((n % PARALLEL)) -eq 0 ] && wait
done
wait
# a replay that crashes writes no run file, so report can't flag it: surface errors here
if grep -qsE "Traceback|fatal|agent failed|judge call failed" logs/*.log; then
  echo "WARNING: some replays or judge calls failed; see logs/*.log" >&2
fi
python3 "$AR" report runs/*.json --baseline "$BASELINE" | tee report.md
