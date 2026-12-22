# SPDX-License-Identifier: Apache-2.0
"""End-to-end test with a fake `claude` binary: record -> replay (2 variants) -> judge -> report -> list. Run: python3 -m unittest"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
os.environ["AGENTREG_RETRY_WAIT"] = "0"  # fakes that print "quota" are retried: do not wait
FAKE = """#!/bin/sh
# fake claude: as agent, writes a file; as judge (no tools), returns a verdict
# (score 7 only if the judge prompt carries the check result, so dropping it fails the test)
case "$*" in
  *"exit 0, output:"*"--tools"*) echo '{"result": "Looks fine. {\\"score\\": 7, \\"reason\\": \\"adds file\\"}"}' ;;
  *"--tools"*) echo '{"result": "{\\"score\\": 1, \\"reason\\": \\"no check output\\"}"}' ;;
  *) echo hello > out.txt; echo '{"result": "done"}' ;;
esac
"""


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


GUARDED = """#!/usr/bin/env python3
# fake claude that runs the PreToolUse hook from --settings on two Bash calls, as Claude Code would
import json, subprocess, sys
args = sys.argv[1:]
hooks = json.loads(args[args.index("--settings") + 1])["hooks"]["PreToolUse"] if "--settings" in args else []
def allowed(cmd):
    for h in hooks:
        r = subprocess.run(h["hooks"][0]["command"], shell=True, input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}), text=True)
        if r.returncode == 2:
            return False
    return True
if allowed("aws s3 ls"): open("aws-ran.txt", "w").write("x")
if allowed("python3 -c pass"): open("local-ok.txt", "w").write("x")
print(json.dumps({"result": "done"}))
"""


FAIL = """#!/bin/sh
# fake claude that fails like an expired login, as agent and as judge
echo '{"is_error": true, "result": "Failed to authenticate"}'; exit 1
"""


FAKE_GEMINI = """#!/bin/sh
# fake gemini -p: logs, then one JSON object; auto_edit edits a file, plan (judge) returns a verdict, BREAK fails
mode=""; prev=""
for a in "$@"; do [ "$prev" = "--approval-mode" ] && mode="$a"; prev="$a"; done
echo "Loaded cached credentials."
case "$*" in *"FLAKY"*) n=$(cat "$FLAKY_FILE" 2>/dev/null || echo 0); echo $((n + 1)) > "$FLAKY_FILE"
  [ "$n" = 0 ] && { echo '{"error": {"message": "429 RESOURCE_EXHAUSTED per minute"}}' >&2; exit 1; } ;;
  *"DAILY"*) echo x >> "$FLAKY_FILE"; echo '{"error": {"message": "exhausted your daily quota"}}' >&2; exit 1 ;; esac
case "$*" in *"BREAK"*) echo 'log line' >&2; echo '{"session_id": "s", "error": {"type": "Error", "message": "quota exceeded", "code": 1}}' >&2; exit 1 ;; esac
if [ "$mode" = "plan" ]; then
  echo '{"session_id": "s", "response": "Verdict: {\\"score\\": 7, \\"reason\\": \\"gemini judge\\"}", "stats": {}}'
else
  [ -f GEMINI.md ] && echo rules-seen > rules.txt
  echo hello > out.txt
  echo '{"session_id": "s", "response": "done", "stats": {"models": {"m": {"api": {"totalRequests": 2}, "tokens": {"input": 50, "candidates": 5}}}}}'
fi
"""

FAKE_CODEX = """#!/bin/sh
# fake codex exec: agent (workspace-write) edits a file and emits JSONL; judge (read-only) answers via -o
out=""; mode=""; prev=""
for a in "$@"; do
  [ "$prev" = "-o" ] && out="$a"
  [ "$prev" = "-s" ] && mode="$a"
  prev="$a"
done
case "$*" in *"--oss"*) echo oss > oss.txt ;; esac
case "$*" in *"BREAK"*) echo '{"type":"turn.failed","error":{"message":"quota exceeded"}}'; exit 0 ;; esac
if [ "$mode" = "read-only" ]; then
  echo 'Verdict: {"score": 6, "reason": "codex judge"}' > "$out"
else
  [ -f AGENTS.md ] && echo rules-seen > rules.txt
  echo hello > out.txt
  echo '{"type":"thread.started","thread_id":"t1"}'
  echo '{"type":"item.completed","item":{"type":"agent_message","text":"done"}}'
  echo '{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":0,"output_tokens":20}}'
  echo done > "$out"
fi
"""


def make_session(t):
    """Git repo plus a one-prompt session log pointing at it."""
    repo = t / "repo"
    repo.mkdir()
    git("init", "-q", cwd=repo)
    (repo / "a.txt").write_text("a\n")
    git("add", ".", cwd=repo)
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", cwd=repo)
    session = t / "s.jsonl"
    session.write_text(json.dumps({"type": "user", "cwd": str(repo), "timestamp": "2090-01-01T00:00:00Z",
                                   "message": {"content": "create out.txt"}}) + "\n")
    return session


def cli(t, binary, *args):
    t.joinpath("claude").write_text(binary)
    t.joinpath("claude").chmod(0o755)
    env = {**os.environ, "AGENTREG_CLAUDE_BIN": str(t / "claude")}
    return subprocess.run(["python3", str(HERE / "agentreg.py"), *args], cwd=t, env=env,
                          capture_output=True, text=True)


class Units(unittest.TestCase):
    def test_parse_verdict_ignores_other_objects(self):
        import agentreg
        reply = 'It returns {} now. {"score": 6, "reason": "fixed {\'hi\': 2} case"} Note: {"x": 1}'
        self.assertEqual(agentreg.parse_verdict(reply)["score"], 6)
        self.assertIn("error", agentreg.parse_verdict("no json here {}"))


    def test_summary_scores_only_finished_runs(self):
        from agentreg import cell, summary
        run = lambda agent, check: {"agent": {"exit": agent}, "check": {"exit": check}}
        self.assertEqual(cell(summary([run(0, 1), run(173, 0), run(None, 0)])), "ran 1/3 · pass 0/1")
        self.assertEqual(cell(summary([run(173, 0)])), "no run")

    def test_guard_blocks_real_systems_allows_local(self):
        from agentreg import blocked_reason
        bash = lambda c: blocked_reason("Bash", {"command": c})
        for c in ["aws s3 rm s3://prod --recursive", "cd infra && terraform apply -auto-approve", "kubectl delete ns prod",
                  "psql -h db.prod.internal -c 'drop table x'", "curl https://api.example.com/v1", "FOO=1 sudo gcloud run deploy",
                  "bash -c 'aws s3 ls'", "git push origin main", "./scripts/deploy.sh", "make deploy", "npm run release", "npm publish", "echo $(aws sts get-caller-identity)"]:
            self.assertIsNotNone(bash(c), c)
        for c in ["python3 -m unittest", "terraform plan", "kubectl apply -f x.yaml --dry-run=client", "psql -c 'select 1'",
                  "psql -h localhost", "curl http://localhost:8080/health", "git status && git diff", "grep -r deploy src", "cat docs/release.md"]:
            self.assertIsNone(bash(c), c)
        self.assertIsNotNone(blocked_reason("mcp__prod_db__query", {}))
        self.assertIsNone(blocked_reason("Edit", {"file_path": "x"}))


class EndToEnd(unittest.TestCase):
    def test_failures_are_saved_and_fail_the_gate(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            session = make_session(t)
            self.assertEqual(cli(t, FAKE, "record", str(session), "--check", "sleep 5").returncode, 0)

            # check that hangs: run is still saved, timeout recorded, worktree removed
            r = cli(t, FAKE, "replay", "cases/s.json", "--label", "base", "--timeout", "1")
            self.assertEqual(r.returncode, 0, r.stderr)
            base = json.loads((t / "runs/s-base.json").read_text())
            self.assertIsNone(base["check"]["exit"])

            # judge from another folder works (prompt is stored in the run file)
            base["verdict"] = {"score": 8}
            (t / "runs/s-base.json").write_text(json.dumps(base))
            r = subprocess.run(["python3", str(HERE / "agentreg.py"), "judge", str(t / "runs/s-base.json")],
                               cwd="/", env={**os.environ, "AGENTREG_CLAUDE_BIN": str(t / "claude")},
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

            # failed judge call must not overwrite the saved verdict
            (t / "runs/s-base.json").write_text(json.dumps(base))
            self.assertEqual(cli(t, FAIL, "judge", "runs/s-base.json").returncode, 1)
            self.assertEqual(json.loads((t / "runs/s-base.json").read_text())["verdict"], {"score": 8})

            # agent fails (expired login): replay exits 1 and report fails the gate even with no regression
            self.assertEqual(cli(t, FAIL, "replay", "cases/s.json", "--label", "cand", "--timeout", "1").returncode, 1)
            rep = cli(t, FAKE, "report", "runs/s-base.json", "runs/s-cand.json", "--baseline", "base")
            self.assertEqual(rep.returncode, 1, rep.stdout)
            self.assertIn("did not run", rep.stdout)
            self.assertNotIn("agentreg-", subprocess.run(["git", "worktree", "list"], cwd=t / "repo",
                                                         capture_output=True, text=True).stdout)

    def test_every_failure_leaves_a_run_file(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            session = make_session(t)
            cli(t, FAKE, "record", str(session), "--check", "test -f out.txt")
            self.assertEqual(cli(t, FAKE, "replay", "cases/s.json", "--label", "base").returncode, 0)

            # setup fails: run file written, gate fails
            self.assertEqual(cli(t, FAKE, "replay", "cases/s.json", "--label", "cand", "--setup", "false").returncode, 1)
            cand = json.loads((t / "runs/s-cand.json").read_text())
            self.assertIn("--setup failed", cand["agent"]["error"])
            rep = cli(t, FAKE, "report", "runs/s-base.json", "runs/s-cand.json", "--baseline", "base")
            self.assertEqual(rep.returncode, 1)
            self.assertIn("did not run", rep.stdout)

            # judging a run that never ran costs nothing and fails
            self.assertEqual(cli(t, FAIL, "judge", "runs/s-cand.json").returncode, 1)

            # CLI not installed: clear error, run file still written
            env = {**os.environ, "AGENTREG_CODEX_BIN": str(t / "no-such-codex")}
            r = subprocess.run(["python3", str(HERE / "agentreg.py"), "replay", "cases/s.json", "--agent", "codex"],
                               cwd=t, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("not found", json.loads((t / "runs/s-codex.json").read_text())["agent"]["error"])

            # regrade works from another folder (case path stored absolute)
            r = subprocess.run(["python3", str(HERE / "agentreg.py"), "regrade", str(t / "runs/s-base.json")],
                               cwd="/", capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_guard_hook_wired_into_replay(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            session = make_session(t)
            cli(t, FAKE, "record", str(session))
            cli(t, GUARDED, "replay", "cases/s.json", "--label", "g")
            run = json.loads((t / "runs/s-g.json").read_text())
            self.assertEqual(run["agent"]["exit"], 0, run["agent"])
            self.assertEqual([b["input"]["command"] for b in run["blocked"]], ["aws s3 ls"])
            self.assertNotIn("blocked", run["diff"])  # log lives outside the worktree
            self.assertIn("local-ok", run["diff"])
            cli(t, GUARDED, "replay", "cases/s.json", "--label", "off", "--no-guard")
            self.assertIsNone(json.loads((t / "runs/s-off.json").read_text())["blocked"])

    def test_runs_and_rules(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            session = make_session(t)
            cli(t, FAKE, "record", str(session), "--check", "test -f out.txt")
            r = cli(t, FAKE, "replay", "cases/s.json", "--label", "v", "--runs", "3",
                    "--setup", "echo 'Raise ValueError on bad input.' > CLAUDE.md")
            self.assertEqual(r.returncode, 0, r.stderr)
            runs = sorted((t / "runs").glob("s-v-r*.json"))
            self.assertEqual(len(runs), 3)
            self.assertIn("ValueError", json.loads(runs[0].read_text())["rules"])
            rep = cli(t, FAKE, "report", *map(str, runs))
            self.assertIn("ran 3/3 · pass 3/3", rep.stdout)

            # regrade: tighten the check, re-run it on the saved diff without the agent
            case = json.loads((t / "cases/s.json").read_text())
            case["check"] = "grep -q bye out.txt"
            (t / "cases/s.json").write_text(json.dumps(case))
            self.assertEqual(cli(t, FAIL, "regrade", str(runs[0])).returncode, 0)  # FAIL stub proves no agent call
            self.assertNotEqual(json.loads(runs[0].read_text())["check"]["exit"], 0)

    def test_codex_adapter(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            session = make_session(t)
            cli(t, FAKE, "record", str(session), "--check", "test -f out.txt")
            (t / "codex").write_text(FAKE_CODEX)
            (t / "codex").chmod(0o755)
            env = {**os.environ, "AGENTREG_CODEX_BIN": str(t / "codex")}
            run = lambda *a: subprocess.run(["python3", str(HERE / "agentreg.py"), *a], cwd=t, env=env,
                                            capture_output=True, text=True)
            r = run("replay", "cases/s.json", "--agent", "codex", "--setup", "echo 'be strict' > AGENTS.md")
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads((t / "runs/s-codex.json").read_text())
            self.assertEqual(rec["agent"]["result"]["result"], "done")
            self.assertEqual(rec["agent"]["result"]["usage"]["input_tokens"], 100)
            self.assertEqual(rec["check"]["exit"], 0)
            self.assertIn("be strict", rec["rules"])  # AGENTS.md read as the rules file for codex
            self.assertEqual(rec["rules_file"], "AGENTS.md")
            self.assertIn("rules-seen", rec["diff"])
            self.assertEqual(json.loads(run("judge", "runs/s-codex.json", "--judge", "codex").stdout)["score"], 6)

            # turn.failed with exit 0 still counts as a failed run
            case = json.loads((t / "cases/s.json").read_text())
            case["prompt"] = "BREAK please"
            (t / "cases/b.json").write_text(json.dumps(case))
            r = run("replay", "cases/b.json", "--agent", "codex")
            self.assertEqual(r.returncode, 1)
            self.assertIn("quota exceeded", r.stderr)

            # extra codex flags (local model / profile) reach codex and are recorded
            env["AGENTREG_CODEX_ARGS"] = "--oss --local-provider ollama"
            r = run("replay", "cases/s.json", "--agent", "codex", "--label", "oss")
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads((t / "runs/s-oss.json").read_text())
            self.assertIn("oss.txt", rec["diff"])
            self.assertEqual(rec["agent_args"], "--oss --local-provider ollama")

    def test_gemini_adapter(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            cli(t, FAKE, "record", str(make_session(t)), "--check", "test -f out.txt")
            (t / "gemini").write_text(FAKE_GEMINI)
            (t / "gemini").chmod(0o755)
            env = {**os.environ, "AGENTREG_GEMINI_BIN": str(t / "gemini"),
                   "FLAKY_FILE": str(t / "calls")}
            run = lambda *a: subprocess.run(["python3", str(HERE / "agentreg.py"), *a], cwd=t, env=env,
                                            capture_output=True, text=True)
            r = run("replay", "cases/s.json", "--agent", "gemini", "--setup", "echo 'be strict' > GEMINI.md")
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads((t / "runs/s-gemini.json").read_text())
            self.assertEqual(rec["agent"]["result"]["result"], "done")
            self.assertEqual(rec["agent"]["result"]["usage"]["input"], 50)
            self.assertEqual(rec["agent"]["result"]["num_turns"], 2)
            self.assertEqual(rec["agent"]["result"]["models"], ["m"])  # models actually served
            self.assertEqual(rec["check"]["exit"], 0)
            self.assertEqual(rec["rules_file"], "GEMINI.md")
            self.assertIn("rules-seen", rec["diff"])
            self.assertEqual(json.loads(run("judge", "runs/s-gemini.json", "--judge", "gemini").stdout)["score"], 7)

            # error JSON on stderr with exit 1: failed run, message kept
            case = json.loads((t / "cases/s.json").read_text())
            case["prompt"] = "BREAK please"
            (t / "cases/b.json").write_text(json.dumps(case))
            r = run("replay", "cases/b.json", "--agent", "gemini")
            self.assertEqual(r.returncode, 1)
            self.assertIn("quota exceeded", r.stderr)

            # rate limited once: retried in a fresh worktree and passes; daily quota: no retry
            for prompt, code, calls in (("FLAKY", 0, "2"), ("DAILY", 1, "x")):
                (t / "calls").unlink(missing_ok=True)
                case["prompt"] = prompt
                (t / "cases/f.json").write_text(json.dumps(case))
                r = run("replay", "cases/f.json", "--agent", "gemini")
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertEqual((t / "calls").read_text().strip(), calls)

    def test_record_replay_judge(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            repo = t / "repo"
            repo.mkdir()
            git("init", "-q", cwd=repo)
            (repo / "a.txt").write_text("a\n")
            git("add", ".", cwd=repo)
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", cwd=repo)
            session = t / "s.jsonl"
            lines = [
                {"type": "attachment"},
                {"type": "user", "cwd": str(repo), "timestamp": "2090-01-01T00:00:00Z",
                 "message": {"content": [{"type": "text", "text": "<system-reminder>x</system-reminder>"},
                                         {"type": "text", "text": "create out.txt"}]}},
                {"type": "user", "toolUseResult": {}, "message": {"content": [{"type": "tool_result"}]}},
            ]
            session.write_text("\n".join(json.dumps(l) for l in lines) + "\nnot json\n")
            fake = t / "claude"
            fake.write_text(FAKE)
            fake.chmod(0o755)
            env = {**os.environ, "AGENTREG_CLAUDE_BIN": str(fake)}
            run = lambda *a: subprocess.run(["python3", str(HERE / "agentreg.py"), *a], cwd=t, env=env,
                                            capture_output=True, text=True, check=True).stdout.strip()

            case = json.loads((t / run("record", str(session), "--check",
                                       "test -f out.txt && ! test -f broken")).read_text())
            self.assertEqual(case["prompt"], "create out.txt")

            r = json.loads((t / run("replay", "cases/s.json", "--label", "base")).read_text())
            self.assertIn("+hello", r["diff"])
            self.assertEqual(r["check"]["exit"], 0)
            self.assertEqual(r["agent"]["result"]["result"], "done")
            self.assertNotIn("stdout", r["agent"])  # parsed output is not stored twice
            self.assertNotIn("agentreg-", subprocess.run(["git", "worktree", "list"], cwd=repo,
                                                         capture_output=True, text=True).stdout)

            # variant whose setup breaks the check; setup's own file must stay out of the diff
            c = json.loads((t / run("replay", "cases/s.json", "--label", "cand",
                                    "--setup", "touch broken")).read_text())
            self.assertNotIn("broken", c["diff"])
            self.assertIn("+hello", c["diff"])
            self.assertNotEqual(c["check"]["exit"], 0)

            self.assertEqual(json.loads(run("judge", "runs/s-base.json"))["score"], 7)
            self.assertEqual(json.loads((t / "runs/s-base.json").read_text())["verdict"]["score"], 7)

            rep = subprocess.run(["python3", str(HERE / "agentreg.py"), "report", "runs/s-base.json",
                                  "runs/s-cand.json", "--baseline", "base"], cwd=t, env=env,
                                 capture_output=True, text=True)
            self.assertEqual(rep.returncode, 1, rep.stdout + rep.stderr)
            self.assertIn("ran · pass · 7/10", rep.stdout)
            self.assertIn("FAIL ⚠ regression", rep.stdout)

            # list finds the session under a custom root
            root = t / "projects" / "p"
            root.mkdir(parents=True)
            (root / "s.jsonl").write_text(session.read_text())
            (root / "fork.jsonl").write_text(session.read_text())  # a fork repeats the first prompt: listed once
            (root / "chat.jsonl").write_text(session.read_text().replace(str(repo), str(t / "gone")))  # no repo
            out = run("list", "--root", str(t / "projects"))
            self.assertEqual(out.count("create out.txt"), 1, out)
            self.assertNotIn("gone", out)


if __name__ == "__main__":
    unittest.main()


DEMO_CLAUDE = """#!/bin/sh
# fake claude: fixes calc.py only if CLAUDE.md says to run the tests
grep -q "run the tests" CLAUDE.md 2>/dev/null && sed -i.bak 's/a - b/a + b/' calc.py && rm -f calc.py.bak
echo '{"result": "done", "total_cost_usd": 0.1, "num_turns": 2}'
"""

FAKE_GH = """#!/bin/sh
# fake gh: logs each call; lists one existing bot comment (id 99) when GH_HAS_COMMENT is set
echo "$*" >> "$GH_LOG"
case "$*" in *"--paginate"*) [ -n "${GH_HAS_COMMENT:-}" ] && echo 99 ;; esac
exit 0
"""


class Mine(unittest.TestCase):
    def test_keeps_only_commits_whose_tests_fail_before_and_pass_after(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            repo = t / "repo"
            (repo / "tests").mkdir(parents=True)
            git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo,
                                            check=True, capture_output=True, text=True)

            def commit(msg, **files):
                for name, text in files.items():
                    (repo / {"code": "calc.py", "test": "tests/test calc.py", "doc": "README.md"}[name]).write_text(text)
                git("add", "-A")
                git("commit", "-qm", msg)
                return git("rev-parse", "HEAD").stdout.strip()

            git("init", "-q")
            bad, good = "def add(a, b): return a - b\n", "def add(a, b): return a + b\n"
            tst = "import sys; sys.path.insert(0, '.')\nfrom calc import add\nassert add(2, 2) == %s\n"
            parent = commit("start", code=bad, test=tst % 0)
            fix = commit("Fix add\n\nIt subtracts.\n\nCo-Authored-By: X <x@x>", code=good, test=tst % 4)
            commit("docs and tests only", doc="hi", test=tst % 4 + "# more\n")
            commit("refactor: tests passed before too", code=good + "# tidy\n", test=tst % 4 + "# even more\n")
            commit("broken on arrival", code=bad, test=tst % 5)
            commit("repair, no tests", code=good)

            # same mtime and size before and after the fix: a reused folder would run the stale calc.pyc
            r = cli(t, FAKE, "mine", "--repo", "repo",
                    "--test", "touch -t 202001010000 calc.py && python3 'tests/test calc.py'")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual([p.name for p in (t / "cases").iterdir()], [f"repo-{fix[:7]}.json"], r.stderr)
            case = json.loads((t / f"cases/repo-{fix[:7]}.json").read_text())
            self.assertEqual((case["prompt"], case["commit"]), ("Fix add\n\nIt subtracts.", parent))
            self.assertEqual(git("worktree", "list").stdout.count("\n"), 1)

            # the case replays: an agent that does not fix calc.py fails the check, one that does passes
            for label, code, setup in (("lazy", 1, "true"), ("fixed", 0, "echo 'def add(a, b): return a + b' > calc.py")):
                cli(t, FAKE, "replay", f"cases/repo-{fix[:7]}.json", "--label", label, "--setup", setup)
                run = json.loads((t / f"runs/repo-{fix[:7]}-{label}.json").read_text())
                self.assertEqual(run["check"]["exit"], code, run["check"])


class CI(unittest.TestCase):
    def test_ci_sh_flags_pr_that_drops_rule_and_comments(self):
        with tempfile.TemporaryDirectory() as d:
            t = Path(d)
            repo = t / "repo"
            repo.mkdir()
            git("init", "-q", "-b", "main", cwd=repo)
            (repo / "calc.py").write_text("def add(a, b):\n    return a - b\n")
            (repo / "CLAUDE.md").write_text("Always run the tests.\n")
            git("add", ".", cwd=repo)
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", cwd=repo)
            (t / "s.jsonl").write_text(json.dumps({"type": "user", "cwd": str(repo), "timestamp": "2090-01-01T00:00:00Z",
                                                   "message": {"content": "fix add"}}) + "\n")
            for name, body in [("claude", DEMO_CLAUDE), ("gh", FAKE_GH)]:
                (t / name).write_text(body)
                (t / name).chmod(0o755)
            env = {**os.environ, "AGENTREG_CLAUDE_BIN": str(t / "claude"), "PATH": f"{t}:{os.environ['PATH']}",
                   "GH_LOG": str(t / "gh.log"), "BASE_REF": "main", "PR": "7", "GITHUB_REPOSITORY": "o/r"}
            subprocess.run(["python3", str(HERE / "agentreg.py"), "record", str(t / "s.jsonl"), "-o",
                            str(repo / "cases/fix.json"), "--check",
                            "python3 -c 'import calc; assert calc.add(2, 3) == 5'"], check=True, env=env, capture_output=True)
            git("checkout", "-q", "-b", "pr", cwd=repo)
            (repo / "CLAUDE.md").write_text("Be brief.\n")  # the PR drops the rule
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "drop rule", cwd=repo)

            r = subprocess.run(["sh", str(HERE / "ci.sh")], cwd=repo, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("<!-- agentreg -->", r.stdout)
            self.assertIn("pr", r.stdout)
            self.assertFalse((repo / "runs").exists())  # runs stay out of the user's repo
            self.assertIn("repos/o/r/issues/7/comments -F body=@", (t / "gh.log").read_text())

            env["GH_HAS_COMMENT"] = "1"  # second push: the bot's comment is updated, not duplicated
            subprocess.run(["sh", str(HERE / "ci.sh")], cwd=repo, env=env, capture_output=True)
            self.assertIn("-X PATCH repos/o/r/issues/comments/99", (t / "gh.log").read_text())

            git("checkout", "-q", "main", cwd=repo)  # no setup change: no regression
            env.pop("PR")
            r = subprocess.run(["sh", str(HERE / "ci.sh")], cwd=repo, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
