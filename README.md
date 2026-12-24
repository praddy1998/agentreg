# agentreg

Regression tests for your Claude Code setup. Did changing `CLAUDE.md`, a skill, a hook or the model make your agent worse? Replay real past work under both setups and find out: commits from your git history, or recorded sessions.

Python 3.9+, standard library only. Needs `git` and a coding agent CLI: `claude` (default), `codex` or `gemini`. Design: [ARCHITECTURE.md](ARCHITECTURE.md). Choices and alternatives to try: [DECISIONS.md](DECISIONS.md).

## Install

```bash
uv tool install git+https://github.com/praddy1998/agentreg
```

Or `pipx install git+https://github.com/praddy1998/agentreg`. To try it without installing: `uvx --from git+https://github.com/praddy1998/agentreg agentreg --help`. It is one file, so `python3 agentreg.py` from a clone works too.

## Quick start: cases from your git history

No session logs and no hand-written checks. `mine` looks for past commits that changed both code and tests. The commit message becomes the prompt, the parent commit the starting point, and the commit's tests the hidden check.

```bash
cd your-repo
agentreg mine --test "pytest -q"
agentreg replay cases/<repo>-<sha>.json --label base --runs 3
agentreg replay cases/<repo>-<sha>.json --label no-rules --setup "rm CLAUDE.md" --runs 3
agentreg report runs/*.json --baseline base
```

- A commit is kept only if its tests fail on the parent and pass on the commit. Both runs use your current environment, so old commits with other dependencies drop out.
- Read the prompts before you replay. A vague message ("fix bug") makes an unfair case: edit `prompt` in the case file or delete it. `mine` warns when the tests use names the commit added.
- `--test` runs your repo's code, and so does every check. Use it on repos you trust.
- The original fix is still in the repo's git objects, so an agent with a shell could look it up.

## Flow: cases from recorded sessions

```bash
# 1. Find a good session: small, concrete task in a git repo
agentreg list

# 2. Turn it into a case (prompt + repo + commit before the session). --check makes scoring objective.
agentreg record ~/.claude/projects/<project>/<session>.jsonl --check "pytest -q"

# 3. Replay under two setups. --setup runs in the worktree before the agent.
agentreg replay cases/<session>.json --label base
agentreg replay cases/<session>.json --label new-claude-md --setup "cp ~/drafts/CLAUDE.md ."
agentreg replay cases/<session>.json --label opus --model claude-opus-5-5
# Agents are nondeterministic: repeat runs. --sandbox lets the agent run shell (tests) inside Claude Code's sandbox.
agentreg replay cases/<session>.json --label base-shell --sandbox --runs 3

# 4. Judge each run (verdict is saved into the run file), or compare two head to head
agentreg judge runs/<session>-base.json
agentreg judge runs/<session>-base.json runs/<session>-new-claude-md.json

# Fixed a check? Re-score saved diffs without paying for new replays (clears verdicts; re-judge after)
agentreg regrade runs/<session>-*.json

# 5. Report. Exits 1 if any run did not run, or a variant regressed vs the baseline (check broke, or judge score fell > 2).
agentreg report runs/*.json --baseline base
```

## Agents

Replay and judge work with any of the three CLIs. Mix them freely, e.g. Codex as the agent and Claude as the judge.

```bash
agentreg replay cases/<session>.json --agent codex --label codex --setup "cp CLAUDE.md AGENTS.md"
agentreg judge runs/<session>-codex.json --judge codex
```

- Codex reads `AGENTS.md`, Claude Code reads `CLAUDE.md`, Gemini CLI reads `GEMINI.md`. Each run records the rules file its agent reads (falling back to the others), and the judge sees it.
- Gemini CLI runs `gemini -p ... -o json --approval-mode auto_edit --skip-trust`: it edits files but runs no shell commands, like Claude's default. `--sandbox` adds Gemini's `-s`. It reports tokens, not dollars. A free Google AI Studio key (`GEMINI_API_KEY`) works.
- Codex runs `codex exec --json --ephemeral` with `-s workspace-write`: it can edit and run shell commands inside Codex's sandbox. There is no "edit only" mode, so `--sandbox` and `--permission-mode` apply to Claude only.
- Codex reports tokens, not dollars: its runs show no cost in the report (token usage is in the run file).
- `record` and `list` read Claude Code sessions only, for now.
- Rate limits: a run that fails with a rate-limit error (429, quota) is replayed again in a fresh worktree, up to 3 times, `AGENTREG_RETRY_WAIT` seconds apart (default 60). A daily-quota error is not retried.
- Codex with a free local model or another provider: set `AGENTREG_CODEX_ARGS`, e.g. `"--oss --local-provider ollama"` with `--model gpt-oss:20b`, or `"-p <profile>"` for a provider in your Codex config. The flags are saved in each run file.
- For diffs you didn't write (CI on PRs), judge with Claude: it runs with no tools. The Codex and Gemini judges run read-only but can still read local files.

## Benchmark

`bench/` has 8 small bug-fix tasks with hidden checks that score the fix and a `CLAUDE.md` rule separately. Real run, 4 variants x 3 runs ([full results](bench/RESULTS.md)):

| variant | task fixed | rule followed | cost/run |
|---|---|---|---|
| base (with `CLAUDE.md`) | 24/24 | 19/24 | $0.119 |
| sandbox (can run tests) | 24/24 | 18/24 | $0.119 |
| no `CLAUDE.md` | 24/24 | 0/24 | $0.096 |
| haiku | 23/24 | 8/24 | $0.007 |

Reproduce: `bench/make.sh /tmp/bench && bench/run.sh /tmp/bench 3` (uses tokens).
Codex only, no Claude needed: `VARIANTS="codex codex-no-rules" JUDGE=codex bench/run.sh /tmp/bench 3`. Gemini only: `VARIANTS="gemini gemini-no-rules" JUDGE=gemini`.
Errors go to `logs/<case>.log`; the script warns if any replay or judge call failed.

## CI

This repo's own tests run on every push ([.github/workflows/test.yml](.github/workflows/test.yml)).

GitHub Action ([action.yml](action.yml)): on a PR that changes the agent setup (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.claude/`), it replays every committed case twice, with the base branch's setup (`base`) and the PR's (`pr`). It posts the report as one PR comment, updated on each push, and fails the check on a regression. Copy [examples/agentreg.yml](examples/agentreg.yml) to `.github/workflows/`; it needs a `CLAUDE_CODE_OAUTH_TOKEN` secret from `claude setup-token`. Inputs: `cases`, `setup-paths`, `agent`, `model`, `runs`, `judge` (default `none`: the checks are the gate), `comment`.

Live example: [agentreg-demo PR #1](https://github.com/praddy1998/agentreg-demo/pull/1) drops a `CLAUDE.md` rule and the check fails (stub agent, no tokens).

The same flow runs locally, without GitHub: `BASE_REF=main sh ci.sh` from your repo root.

## Safety

- Replay runs a real agent with `--permission-mode acceptEdits`: it can edit files in a throwaway git worktree but not run shell commands. With `--sandbox` it can run shell commands inside Claude Code's sandbox, which blocks writes outside the worktree. Neither is a container: the agent can still read your home directory.
- Replay guard (Claude only, on by default): a PreToolUse hook blocks calls that would reach real systems: cloud and cluster CLIs (`aws`, `gcloud`, `az`, `kubectl`, `helm`, `ssh`, `gh`...), `terraform`/`pulumi` except `plan`/`preview`, database clients pointed at a non-local host, `curl`/`wget` outside localhost and `AGENTREG_ALLOW_HOSTS`, `git push`, package publishing, deploy scripts, and every MCP tool. Commands with `--dry-run` are allowed. The agent is told why, and blocked calls are saved in the run file under `blocked`, so you can grade what it meant to do. `--no-guard` turns it off. It matches command lines, it does not isolate: `python -c` with an HTTP client gets through, so pair it with `--sandbox` for cases you don't trust. Codex and Gemini have no such hook: they rely on their own sandboxes (Codex `workspace-write` has network off by default).
- `--setup` and `--check` run as shell commands. Treat case files like scripts.
- Each replay and judge call uses tokens. Replays and judge calls don't write session logs (`--no-session-persistence`).

Test: `python3 -m unittest` (fake `claude`, no tokens).

License: Apache-2.0.
