# Branch decisions (epoch 1)

Each entry: what we chose now, the alternative, and how the alternative could make things better or worse. Try alternatives in the next epoch.

| # | Chose (epoch 1) | Alternative branch | Could be better | Could be worse |
|---|---|---|---|---|
| D1 | Python stdlib, single file | TypeScript + Claude Agent SDK | Typed events, streaming, hooks in-process, npm distribution next to Claude Code | More deps, build step, slower to iterate |
| D2 | Shell out to `claude -p` | Agent SDK `query()` directly | Per-tool-call trace, cost per step, can intercept tools | Couples to SDK version; CLI already tracks user's real config |
| D3 | Git worktree sandbox | Docker/devcontainer per run | Real isolation (network, home dir), safe `bypassPermissions`, parallel runs | Slow startup, Docker needed, image per repo |
| D4 | `acceptEdits` default (no shell) | `bypassPermissions` inside container | Agent can run tests like it did originally: much closer replay | Unsafe without D3 container |
| D5 | Case = first prompt only | Replay full multi-turn user script | Faithful for sessions where user steered mid-way | Later turns depend on earlier agent output; may not make sense on a new run |
| D6 | Commit = last before session start | Hook that records `git rev-parse HEAD` at SessionStart | Exact commit, handles dirty trees and branches | Needs hook installed before sessions happen |
| D7 | Expected outcome not stored | Store the user's final accepted diff as reference | Judge compares to known-good answer: less noise | Only one valid answer assumed; penalises different correct fixes |
| D8 | Single LLM judge call | N judge calls, median; or pairwise with A/B order swapped | Cuts variance and position bias | N times the cost |
| D9 | `--check` shell exit code | Per-case pytest file / structured assertions (files touched, tools used) | Richer signal, catches "passed but wrong way" | More authoring work per case |
| D10 | Variants via `--setup` shell | First-class variant files (YAML: model, CLAUDE.md, skills dir) | Reproducible, diffable, easier CI matrix | Another format to design and maintain |
| D11 | No `suite` command: shell loop + `report` | `agentreg suite cases/ --variants v.yml` with parallel runs | One command for CI, parallelism | More code; parallel runs share rate limits |
| D12 | Report = markdown table | HTML dashboard / hosted service | Trends over time, team view | Infra to run |
| D13 | Sessions found by scanning `~/.claude/projects` | Capture via hooks into an agentreg store | Can tag "good"/"bad" sessions as they happen | Must be installed first |
| D14 | Judge sees prompt + diff + check result | Judge also sees agent transcript | Can score process (wasted turns, risky commands) | Long context, higher cost |

## Open blocker found in epoch 1

- Headless `claude -p` login expired on this machine: replay against the real model could not run. Fix: `claude auth login`, or `claude setup-token` and set `CLAUDE_CODE_OAUTH_TOKEN` for unattended runs.
- The first real case was an open-ended "contribute to this project" prompt with no check: poor regression case. Next epoch: pick 3 to 5 small, concrete sessions with a check command.

## Found and fixed during epoch 1

- Replays and judge calls wrote their own session logs, which polluted `list`: now pass `--no-session-persistence`.
- Case files store an absolute repo path: `replay --repo` overrides it (needed in CI).
- Designed in, not a found bug: `--setup` changes would otherwise show in the agent's diff, so setup is committed in the worktree and the diff is taken from that commit.
- `replay` exited 0 when the agent failed (e.g. expired login): now exits 1 with the agent's error.

## Next epoch candidates (beyond the table)

| # | Idea | Better | Worse |
|---|---|---|---|
| D15 | CI: `--setup` copies whole `CLAUDE.md` + `.claude/` from base vs PR into an old commit | Simple, works for any repo | Old commit may have a different layout; settings that depend on newer code break |
| D16 | Run each variant N times, report pass rate | Agents are nondeterministic: one run can mislead | N times cost and time |
| D17 | Cache baseline runs per case + base commit | Halves CI cost | Stale when model behaviour drifts |

## First real-model run (epoch 1, end)

Case `fix-duration`: prompt asks only to fix `"45s"`; `CLAUDE.md` adds "raise ValueError on invalid input"; hidden check tests both.

| variant | check | judge | cost | turns |
|---|---|---|---|---|
| base (default model, with CLAUDE.md) | FAIL | 4/10 | $0.09 | 4 |
| no-claude-md | FAIL | 4/10 | $0.09 | 4 |
| haiku (`claude-haiku-5-5`) | FAIL | 4/10 | $0.007 | 6 |

Findings:
- All three made the identical one-line fix. The `CLAUDE.md` rule had **no effect** in headless `-p` runs: exactly the kind of thing agentreg exists to reveal.
- Haiku matched quality at about 8% of the cost on this case.
- Judge without the check output could not explain failures: fixed, judge now sees check output and is told the check was hidden from the agent.
- Three parallel replays on one repo worked; worktrees all cleaned up.

New branch decisions:

| # | Idea | Better | Worse |
|---|---|---|---|
| D18 | Judge also sees the variant's `CLAUDE.md` / rules | Can score rule-following, not just the task | Judge may over-reward rule parroting |
| D19 | Give agent shell (`bypassPermissions` in container, D3+D4) so it can run tests | Closer to real use; rule "run tests" becomes testable | Needs container first |
| D20 | One case is not a signal: build a 10-case starter suite before trusting deltas | Real regression signal | Authoring time |

Learnings that led to these decisions: [LEARNINGS.md](LEARNINGS.md).

## Epoch 2 status

| # | Status after epoch 2 |
|---|---|
| D3 | Not needed yet: Claude Code's sandbox covers safe shell (L18). Container stays an option for full isolation |
| D4 / D19 | Done via `--sandbox` (opt-in) |
| D8 | Open: single judge call; judge noisier than checks (RESULTS.md) |
| D11 | Partly: `bench/run.sh` is the suite runner; no `suite` command yet |
| D16 | Done: `--runs N`, report shows pass rates |
| D18 | Done: judge sees the worktree's `CLAUDE.md` |
| D20 | Done as 8-case toy bench; real-session suite is epoch 3 |

New:

| # | Chose (epoch 2) | Alternative | Could be better | Could be worse |
|---|---|---|---|---|
| D22 | Regression = pass-rate drop > 0.34 (with 3 runs: 3/3 to 1/3) | Statistical test (e.g. Fisher exact) | Principled with more runs | Overkill and opaque at N=3 |
| D23 | Checks print `task=` and `rule=` parts | Separate check commands per part | Report could show them as columns | More config per case |
| D24 | `regrade` re-runs checks on saved diffs | Always re-run the agent | Exact fidelity if the environment changed | Pays again for every check fix |
| D25 | Agent adapters: two functions, chosen by `--agent` / `--judge` | Generic command template (`--agent-cmd "mytool {prompt}"`) | Any CLI without code changes | Loses output parsing (cost, turns, errors) |
| D26 | Codex: `workspace-write` for agents | `--approve-for-me` | Codex's own approval review | Conflicts with `--sandbox`; less predictable |
