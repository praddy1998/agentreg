# agentreg architecture

## Goal

Answer one question on every change to an agent setup (`CLAUDE.md`, skills, hooks, model): **did the agent get better or worse on real tasks?**

## Flow

```
 ~/.claude/projects/*/<session>.jsonl          (real past sessions)
        │  agentreg list        find candidates, show first prompt
        │  agentreg record      prompt + repo + commit before session (+ optional --check)
        ▼
 cases/<name>.json                              (one replayable task)
        │  agentreg replay --setup "<cmd>" --model M --label L
        │    1. git worktree add --detach <tmp> <commit>
        │    2. run --setup in worktree         (variant: swap CLAUDE.md, skills, hooks)
        │    3. headless agent: claude -p ... | codex exec --json ... | gemini -p ... -o json  (--agent)
        │    4. git add -A; git diff <commit>   (what the agent changed)
        │    5. run --check in worktree         (objective pass/fail)
        │    6. git worktree remove             (always, in finally)
        ▼
 runs/<case>-<label>.json                       (diff, check, cost, turns, duration)
        │  agentreg regrade RUN...              re-run a fixed check on saved diffs (no agent)
        │  agentreg judge RUN [RUN_B]           LLM judge, no tools, sees CLAUDE.md; verdict saved into run file
        ▼
 runs/*.json + verdicts
        │  agentreg report runs/*.json          markdown table, baseline vs candidate
        ▼
 report.md                                      (PR comment / CI summary)
```

## Components

| Piece | Where | Notes |
|---|---|---|
| Session parser | `first_prompt` | Skips tool results, sidechains, `<system-reminder>` blocks, bad lines |
| Commit finder | `cmd_record` | Logs have no commit hash: `git rev-list -1 --before=<ts> HEAD` |
| Case miner | `cmd_mine` | Commit with code and tests: message = prompt, parent = start, its tests = check. Kept only if they fail before and pass after |
| Sandbox | `add_worktree`, `replay_once` | Git worktree, detached, unique name, retried on lock races. Not a container: agent shares host network and home dir |
| Agent adapters | `call_claude`, `call_codex`, `call_gemini` | Build the CLI call, normalise output to {exit, result text, is_error, turns, cost or usage}. Used by replay and judge |
| Agent runner | `replay_once` | `claude -p`, `--permission-mode acceptEdits` by default: edits yes, shell no. `--sandbox`: shell inside Claude Code's sandbox. `--runs N` repeats |
| Replay guard | `blocked_reason`, `cmd_guard`, `claude_settings` | PreToolUse hook passed via `--settings` (Claude only). Exit 2 blocks cloud CLIs, non-local DBs/HTTP, IaC apply, push/publish, deploy scripts, MCP tools; `--dry-run` and `plan` pass. Log in the temp dir outside the worktree, copied to the run's `blocked` |
| Variant hook | `--setup` | Any shell command in the worktree before the agent runs |
| Grader 1 | `--check` | Shell command, exit 0 = pass. Most trustworthy signal |
| Grader 2 | `cmd_judge` | LLM judge, single call. Noisy: see DECISIONS.md |
| Regrade | `cmd_regrade` | Applies a run's saved diff to a fresh worktree, re-runs the case check |
| Report | `cmd_report` | Groups by case and label, aggregates runs into pass rate, mean score, cost; "all cases" row |
| Benchmark | `bench/` | 8 toy tasks, hidden task+rule checks, `make.sh` and `run.sh` |

## Trust boundaries

- Session logs and repo content are untrusted input to the agent: replay runs whatever the original prompt asked, in a worktree of your repo.
- `--setup` and `--check` come from the case author and run as shell. Treat case files like scripts.
- Judge: the Claude judge runs with `--tools ""` in an empty folder: it reads the prompt, it cannot act. The Codex judge has no tools-off mode: it runs in Codex's `read-only` sandbox, which can still run commands that read files. Its prompt contains the agent's diff, so a crafted diff could steer it into reading local files. The Gemini judge runs in `plan` mode, also read-only with file reads. Use `--judge claude` for diffs you didn't write (CI on PRs). Saved verdict reasons are cut to 300 characters either way.
- Every replay writes a run file, even when setup, worktree creation or the agent CLI fails, so `report` can flag it as "did not run".
- Credentials: replay uses whatever `claude` is logged in as. CI should use `CLAUDE_CODE_OAUTH_TOKEN` from a secret store, never a committed file.
