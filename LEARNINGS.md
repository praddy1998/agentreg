# Learnings → decisions

What we learned by building and running agentreg, and what we decided because of it. Open alternatives to try live in [DECISIONS.md](DECISIONS.md) (D1–D20).

Status: **done** = shipped in code, **next** = planned for epoch 2, **watch** = no action yet.

## Epoch 1 (2026-12-13)

| # | Learning | Evidence | Decision | Status |
|---|---|---|---|---|
| L1 | Session logs carry no commit hash | Read real `~/.claude/projects/*.jsonl` | Take last commit before the first prompt (`git rev-list --before`). Exact capture via hook is D6 | done / D6 next |
| L2 | First "user" line is often a system reminder or tool result, not the human prompt | Real logs start with hook output and `<system-reminder>` blocks | Parser skips tool results, sidechains and reminder blocks | done |
| L3 | Session folders get deleted (scratch workspaces) | `record` crashed on a real session | Clear error and `--repo` override | done |
| L4 | Headless `claude -p` logins expire separately from the desktop app | Replay and judge both failed with "Failed to authenticate" | Replay exits 1 on agent failure; report fails the gate if any run did not run; CI uses `CLAUDE_CODE_OAUTH_TOKEN` | done |
| L5 | Replays and judge calls write their own session logs | They showed up in `list` | Pass `--no-session-persistence` | done |
| L6 | A `CLAUDE.md` rule had **no effect** in headless runs | Real run: base, no-claude-md and haiku produced identical diffs, all failed the rule-based check | This is the product's core value: prove whether setup changes matter. Next: let the agent run shell (D19) and score rule-following (D18) | next |
| L7 | Cheaper model matched quality on a simple task | Haiku same diff at ~8% of cost ($0.007 vs $0.093) | Report shows cost per variant, so model choice can be made on data | done |
| L8 | Judge without check output can't explain failures | All three verdicts said "can't see why check failed" | Judge prompt includes check output | done |
| L9 | Telling the judge "agent never saw the check" is false for repo tests | Review: `--check "pytest -q"` cases | Neutral wording: "check run after the agent finished" | done |
| L10 | A gate that only counts regressions passes when nothing ran | Audit probe: two failed runs, report exit 0 | Failed runs fail the gate | done |
| L11 | `git archive` fails entirely if any named path is missing | Audit probe: "Unrecognized archive format", baseline lost `CLAUDE.md` | CI snapshots each path separately | done |
| L12 | Timeouts in setup/check crashed replay and lost paid agent work | Audit probe: `sleep 5` check, 0 run files | Timeouts are recorded, run file always written | done |
| L13 | Failed judge calls overwrote good scores | Audit probe: score 8 became an error | Save verdict only on success | done |
| L14 | Run files referenced cases by relative path | Judge from another folder: `FileNotFoundError` | Prompt stored in run file | done |
| L15 | PR-controlled `.claude/` hooks run during CI replay with the token in env | Audit review of CI template | CI limited to same-repo PRs; warning in template | done |
| L16 | One case, one run per variant is not a signal | Real run: 1 case, nondeterministic agent | Build 10-case starter suite (D20), N runs per variant (D16) before trusting deltas | next |

## Epoch 2 (2026-12-13)

| # | Learning | Evidence | Decision | Status |
|---|---|---|---|---|
| L18 | Claude Code's own sandbox lets the agent run shell in the worktree and blocks writes elsewhere; no Docker or token needed | Probe: `python3` ran in folder, `touch ~/...` got "Operation not permitted" | `--sandbox` uses it (D19 done without D3) | done |
| L19 | Epoch 1's "rule had no effect" was one run of one case. With 8 cases x 3 runs the rule clearly works | base 19/24 vs no-rules 0/24 follow it | Never draw conclusions from single runs: `--runs`, pass rates, "all cases" row | done |
| L20 | Cheaper model fixes bugs equally but ignores project rules | haiku task 23/24, rule 8/24, ~6% cost | Report task and rule separately in checks (`task=ok rule=FAIL`) | done |
| L21 | Shell access did not raise pass rate on small tasks, but changed behaviour (fewer turns, more test edits) | sandbox 18/24 vs base 19/24; 6.7 vs 8.3 turns | Keep `--sandbox` opt-in; measure on bigger tasks (epoch 3) | watch |
| L22 | Agents ignore rules for inputs they don't see as invalid | 0/12 runs rejected inverted intervals; year 0 mixed | Rule wording matters: test concrete rules, not vague ones | watch |
| L23 | Our own hidden check demanded more than the prompt (touching intervals) | 12/12 runs failed only that assert | Check authoring bug. Validate checks against a reference fix before running; `regrade` re-scores saved diffs without new replays | done |
| L24 | Verdict parser took the last `{...}`, which can be task data (`{}`) | all `words` verdicts were empty | Parser finds the object with `score`/`winner` | done |
| L25 | Parallel replays need unique worktree names | Code review: all were named `wt` | Worktree dir named after its unique temp dir | done |
| L26 | `ubuntu-latest` dropped Python 3.9 | CI: "version '3.9' ... was not found" | CI on 3.10 and 3.13; 3.9 still passes locally | done |
| L27 | CI template works end to end without a token, and fails safe | PR smoke run: snapshot ok, replays "Not logged in", report "did not run", job failed | Template validated except the model call | done |

## Epoch 2.5: Codex adapter (2026-12-13)

| # | Learning | Evidence | Decision | Status |
|---|---|---|---|---|
| L28 | Only replay and judge are tied to one vendor; sandbox, setup, checks, report, regrade are agent-agnostic | Code review | Adapters `call_claude` / `call_codex` behind `--agent` / `--judge` | done |
| L29 | Codex exec has no "edit but no shell" mode; default sandbox is read-only | Codex docs | Agent uses `-s workspace-write`, judge `-s read-only` in an empty dir | done |
| L30 | Codex reports tokens, not USD | Codex docs (`turn.completed.usage`) | Store usage; report shows no cost for Codex | done |
| L31 | Parallel `git worktree add` on one repo fails intermittently (exit 128) | Codex dry run: 1 of 32 replays crashed, its case loop stopped, no trace | Shared `add_worktree` retries; bench logs per case and warns. 160 replays clean after | done |
| L32 | Codex event and item names come from docs only, not a real run | Codex CLI not installed here | Verify `turn.completed`, `item.completed`/`agent_message`, `turn.failed` on first real run | next |
| L33 | Replays run on whatever account the agent CLI is logged into | `claude auth status` shows the account and plan | Check the account before real runs; the Codex and Gemini paths let the bench run without Claude | done |

## Epoch 2.6: model access and Gemini CLI (2026-12-14)

- L34. Getting a model was the bottleneck, not the code. OpenAI API key: "Quota exceeded" with no API credit. New AWS account: every Bedrock model at 0 tokens/min, Anthropic models also blocked on INVALID_PAYMENT_INSTRUMENT (Marketplace). Local gpt-oss:20b on 18 GB: 4 requests in 25 min, too slow.
- L35. Codex dropped `wire_api = "chat"`, so it only works with providers that offer the Responses API. Gemini's OpenAI-compatible endpoint has no Responses API (404).
- L36. Gemini CLI is the free path: headless JSON, `auto_edit` mode matches Claude's acceptEdits, needs `--skip-trust` in fresh worktrees, prints its error JSON on stderr. Added as `--agent gemini`.
- L37. Free tiers limit tokens per minute; parallel replays fail fast with exit 173. A rate-limit retry inside agentreg (wait, retry, record the waits) would make free tiers usable without a wrapper script. Candidate for epoch 3.
- L38. Rate-limited runs were saved as "did not run" and failed the gate instead of counting as agent failures: the review fix (every replay writes a run file) paid off on day one.

## Refinement plan for epoch 3

1. Real cases from real sessions (bigger, messier) instead of toy tasks; keep the toy bench as a fast smoke test.
2. Judge calibration: compare judge scores with check results, flag disagreements (L20, results table).
3. Run the CI template once with a real token on a throwaway repo (personal account).
5. First real Codex run on a personal login: verify event names (L32), then Claude Code vs Codex table in RESULTS.
4. Cost controls: `--max-cost` per suite, skip judge when the check already decides.
