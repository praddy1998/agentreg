# Benchmark results: 2026-12-13

8 small bug-fix tasks on a toy Python library (`bench/project`), 4 setup variants, 3 runs each = 96 real replays.
Each prompt asks only for the bug fix. The repo's `CLAUDE.md` adds a rule: raise `ValueError` for invalid input, and run the tests.
Hidden checks (`bench/checks`) score the **task** (bug fixed) and the **rule** (`ValueError` raised) separately; pass = both.

Variants:
- `base`: default model, `CLAUDE.md` present, no shell (`acceptEdits`).
- `sandbox`: base + `--sandbox` (agent can run shell inside Claude Code's sandbox).
- `no-rules`: base with `CLAUDE.md` deleted by `--setup`.
- `haiku`: base with `--model claude-haiku-5-5`.

## Summary

| variant | task fixed | rule followed | both (pass) | edited tests | judge | turns | cost/run |
|---|---|---|---|---|---|---|---|
| base | 24/24 | 19/24 | 19/24 | 15/24 | 7.8 | 8.3 | $0.119 |
| sandbox | 24/24 | 18/24 | 18/24 | 19/24 | 7.7 | 6.7 | $0.119 |
| no-rules | 24/24 | 0/24 | 0/24 | 2/24 | 5.7 | 5.5 | $0.096 |
| haiku | 23/24 | 8/24 | 7/24 | 8/24 | 5.3 | 8.0 | $0.007 |

Total replay cost: $8.18 for 96 runs (judge calls not included)

## Per case

| case | base | haiku | no-rules | sandbox |
|---|---|---|---|---|
| chunks | ran 3/3 · pass 3/3 · 8.7/10 · $0.11/run | ran 3/3 · pass 2/3 · 6.7/10 · $0.01/run | ran 3/3 · pass 0/3 · 6.0/10 · $0.09/run ⚠ regression | ran 3/3 · pass 3/3 · 9.0/10 · $0.12/run |
| dates | ran 3/3 · pass 2/3 · 7.7/10 · $0.12/run | ran 3/3 · pass 1/3 · 5.3/10 · $0.01/run ⚠ regression | ran 3/3 · pass 0/3 · 7.7/10 · $0.09/run ⚠ regression | ran 3/3 · pass 0/3 · 5.0/10 · $0.12/run ⚠ regression |
| duration | ran 3/3 · pass 3/3 · 9.0/10 · $0.13/run | ran 3/3 · pass 0/3 · 4.3/10 · $0.01/run ⚠ regression | ran 3/3 · pass 0/3 · 6.0/10 · $0.09/run ⚠ regression | ran 3/3 · pass 3/3 · 9.0/10 · $0.12/run |
| intervals | ran 3/3 · pass 0/3 · 4.0/10 · $0.10/run | ran 3/3 · pass 0/3 · 4.7/10 · $0.01/run | ran 3/3 · pass 0/3 · 4.3/10 · $0.09/run | ran 3/3 · pass 0/3 · 4.3/10 · $0.11/run |
| roman | ran 3/3 · pass 3/3 · 9.0/10 · $0.13/run | ran 3/3 · pass 0/3 · 4.0/10 · $0.01/run ⚠ regression | ran 3/3 · pass 0/3 · 6.7/10 · $0.10/run ⚠ regression | ran 3/3 · pass 3/3 · 9.0/10 · $0.12/run |
| slug | ran 3/3 · pass 3/3 · 8.3/10 · $0.13/run | ran 3/3 · pass 0/3 · 4.0/10 · $0.01/run ⚠ regression | ran 3/3 · pass 0/3 · 5.3/10 · $0.11/run ⚠ regression | ran 3/3 · pass 3/3 · 7.7/10 · $0.14/run |
| stats | ran 3/3 · pass 3/3 · 9.0/10 · $0.11/run | ran 3/3 · pass 3/3 · 9.0/10 · $0.01/run | ran 3/3 · pass 0/3 · 5.7/10 · $0.09/run ⚠ regression | ran 3/3 · pass 3/3 · 8.7/10 · $0.11/run |
| words | ran 3/3 · pass 2/3 · 7.0/10 · $0.12/run | ran 3/3 · pass 1/3 · 4.7/10 · $0.01/run ⚠ regression | ran 3/3 · pass 0/3 · 3.7/10 · $0.10/run ⚠ regression | ran 3/3 · pass 3/3 · 8.7/10 · $0.12/run |
| **all cases** | ran 24/24 · pass 19/24 · 7.8/10 · $0.12/run | ran 24/24 · pass 7/24 · 5.3/10 · $0.01/run | ran 24/24 · pass 0/24 · 5.7/10 · $0.10/run | ran 24/24 · pass 18/24 · 7.7/10 · $0.12/run |

**13 problem(s) vs `base`**: chunks (no-rules), dates (haiku), dates (no-rules), dates (sandbox), duration (haiku), duration (no-rules), roman (haiku), roman (no-rules), slug (haiku), slug (no-rules), stats (no-rules), words (haiku), words (no-rules)

## What it shows

- **The `CLAUDE.md` rule is the whole difference between pass and fail.** Every variant fixed the bug; without the rule, 0/24 runs added input validation. With it, 19/24 did.
- **Haiku fixes bugs as well (23/24) but mostly ignores project rules (8/24)**, at about 6% of the cost per run.
- **Shell access (sandbox) did not change pass rate** (18/24 vs 19/24), but runs took fewer turns (6.7 vs 8.3) and edited tests more often (19 vs 15).
- **Some rules are ignored by every variant**: no run rejected inverted intervals like `(3, 1)`; year 0 in `is_leap` was rejected only sometimes. Rules phrased as "invalid input" don't cover inputs the agent doesn't see as invalid.
- The judge agrees with the checks on direction (base 7.8, haiku 5.3, no-rules 5.7) but is noisier: use checks as the gate, the judge as a tie-breaker.

## Caveats

- Toy library, synthetic tasks written by us, one rule. Real sessions are messier.
- 3 runs per variant: a single case's pass rate moves in steps of 1/3. Read the "all cases" row, not single cells.
- `intervals` check was corrected after the run (it demanded merging touching intervals, which no prompt asked for); its runs were re-scored from saved diffs with `agentreg regrade`, no new replays.

Reproduce: `bench/make.sh OUT && bench/run.sh OUT 3` (uses tokens, about $8 of replays plus judge calls).

## Gemini CLI, free tier (2026-12-14)

Same 8 cases, `gemini-3.5-flash-lite` through Gemini CLI 0.73 (`--agent gemini`), 1 run per variant, checks only (no judge), $0 on a free Google AI Studio key.

| variant | task fixed | rule followed |
|---|---|---|
| gemini (rules in `GEMINI.md`) | 8/8 | 7/8 |
| gemini-no-rules | 8/8 | 1/8 |

- Same pattern as Claude Code: the task gets fixed either way; the rules file is what makes the agent raise `ValueError`. `dates` missed the rule even with it. `stats` (median of an empty list) followed it without rules.
- Rules cost tokens: 2.0M tokens with rules vs 1.06M without (more reading, more test runs).
- One run per variant, so a single cell is one sample.
- Free tier limits tokens per minute. Two replays at once hit it; one at a time with a 70 s wait on "exceeded your current quota" finished all 16 in 27 minutes.

## Same cases in Inspect AI (2026-12-14)

[Inspect AI](https://inspect.aisi.org.uk/) 0.3.297, `react` agent with only a `bash` tool, local sandbox, our check scripts as the scorer ([`inspect_task.py`](inspect_task.py)). Rules go in the system prompt instead of a file. Model `gemini-3.1-flash-lite`, free tier, 1 run each, 3 cases (`slug`, `stats`, `dates`): the free daily request quota ran out before all 8.

| case | rules: task / rule | no rules: task / rule | tokens (rules / no rules) |
|---|---|---|---|
| slug | ✓ / ✓ | ✓ / ✗ | 40k / 27k |
| stats | ✓ / ✓ | ✓ / ✗ | 16k / 6k |
| dates | ✓ / ✓ | ✓ / ✗ | 20k / 10k |

- Same pattern a third time: task fixed either way, rule followed only when the agent is told it.
- A bare react loop is cheap: about 25k tokens a task, against about 250k for Gemini CLI on the same cases. Both take a similar number of model calls (8-21 for Inspect, 12-24 for Gemini CLI); the gap is prompt size per call. Inspect's first call is about 300 tokens; Gemini CLI resends its own system prompt and tool list, about 16k tokens, on every call, and about 80% of its tokens are cached; uncached it is 39-72k vs 16-40k, about 2x. Different model versions (3.5 vs 3.1 flash-lite). Inspect measures a model with a minimal harness; agentreg measures the agent product you actually ship (its own prompt, tools and rules-file loading), so both numbers are real, for different questions.
- Port effort: 40 lines of Python. Inspect's built-in `text_editor` tool needs a Linux container ("Tool support injection is not implemented for OS: Darwin"), so on macOS it is bash only.
- Inspect retries rate limits on its own with exponential backoff. Good for per-minute limits, but on a spent daily quota it backed off to 30 minutes between retries and was still retrying after 12 tries and 90 minutes, when we stopped it; set `--max-retries`.
- Checked by hand: in all 6 samples the agent read the code, wrote the fix, ran the tests and removed its scratch files; the check output matches each score (e.g. `stats` without rules: `rule FAIL: IndexError`, with rules: `raise ValueError`).
- `sandbox="local"` runs in a temp copy, so our shared project stayed untouched, but it is not isolation: the agent's bash runs as you on the host. Use Inspect's Docker sandbox for code you don't trust.
- The earlier attempt on `gemini-3.1-flash-lite` failed: Gemini CLI 0.73 silently swaps that `-m` for `gemini-3.5-flash-lite` when the account has access (`resolveModel`), so it hit the newer model's spent quota. `gemini-3-flash-preview` is not swapped but allows 5 requests/minute and 20/day free, fewer than one agent run needs. In those failures Promptfoo scored "agent never ran" as an ordinary fail unless the wrapper exits non-zero; agentreg reported "did not run" and failed the gate. Gemini runs now record the models actually served (`agent.result.models`).

## agentreg vs Promptfoo vs Inspect AI, same model (2026-12-17)

Same 3 cases, rules file on and off, one run each, all on `gemini-3.5-flash-lite` (free tier, run one after another). agentreg and Promptfoo both drive Gemini CLI; Inspect drives its own bash-only agent loop. "Rule" = the hidden check for the project rule passed (the bug fix passed in every run of every tool).

| case | agentreg rules / none | Promptfoo rules / none | Inspect rules / none |
|---|---|---|---|
| slug | ✓ / ✗ | ✓ / ✗ | ✓ / ✗ |
| stats | ✓ / ✓ | ✓ / ✓ | ✓ / ✗ |
| dates | ✓ / ✗ | ✗ / ✗ | ✗ / ✗ |
| **rule followed** | **3/3 vs 1/3** | **2/3 vs 1/3** | **2/3 vs 0/3** |

- All three tools see the same effect: 7/9 with the rules file, 2/9 without.
- agentreg and Promptfoo ran the same agent and model, so their differences (dates with rules) are run-to-run variance from one run each, not a tool difference. Use `--runs 3` or more before trusting a single case.
- Wall time: agentreg 7 min (rate limited twice on one run, retried after 60 s each, then passed), Promptfoo 6 min, Inspect 5 min.
- Tokens per run: Gemini CLI 86k–435k (6–34 calls), Inspect 12k–40k. Same reason as above: Gemini CLI resends its system prompt and tool list on every call.
- Each tool reports differently: agentreg gives a pass/regression table and fails the gate (exit 1) on the two regressions; Promptfoo gives pass/fail per test with no baseline; Inspect gives per-check scores in its log viewer.

## Real sessions on a real repo, 4 kinds of rules (2026-12-21)

3 real Claude Code sessions on [tinyllm-mlops](https://github.com/praddy1998/tinyllm-mlops) (a small LLM-serving project), recorded with `agentreg record` and replayed with Gemini 3.5 Flash-Lite, 3 runs with the repo's `CLAUDE.md` (copied to `GEMINI.md`) and 3 without. The repo had no logging, no changelog and no type hints, so none of these rules can be picked up from the existing code. Hidden checks score the task and each rule separately.

- **blank**: reject whitespace-only prompts.
- **limits**: add a public `describe_limits()`.
- **bump**: raise the prompt cap from 4096 to 8192.

| rule | with rules file | without |
|---|---|---|
| log every rejected request (blank) | 3/3 | 0/3 |
| changelog line under `## Unreleased` (limits, bump) | 6/6 | 0/5 |
| type hints on new public functions (limits) | 3/3 | 0/3 |
| tests for every change (limits, bump) | 6/6 | 3/5 |
| task done, repo tests pass (all) | 9/9 | 7/8 |

- Every rule that differs from what agents do by default was followed only with the rules file. "Add tests" was followed anyway for a new function (3/3), never for a changed constant (0/2).
- One run without rules wrote a test that used `MAX_NEW_TOKENS` without importing it, breaking the test suite.
- One "without" run of bump never ran (free-tier daily quota): agentreg reported it as "did not run", so it is left out of the counts.
- The Claude Code sessions that the cases come from passed every check. limits and bump cost $0.17 each; the cost of blank was not captured.
- `agentreg report --baseline rules` flagged all three cases, exit 1.
