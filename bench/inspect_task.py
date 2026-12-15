"""The bench cases as an Inspect AI task, for comparison: react agent, bash only, local sandbox, our checks as scorer.
Run: inspect eval bench/inspect_task.py@textkit -T rules=true --model google/gemini-3.1-flash-lite --max-samples 1"""
from pathlib import Path
from inspect_ai import Task, task
from inspect_ai.agent import react
from inspect_ai.dataset import Sample
from inspect_ai.scorer import Score, Target, mean, scorer
from inspect_ai.solver import TaskState
from inspect_ai.tool import bash  # text_editor needs a Linux container
from inspect_ai.util import sandbox

HERE = Path(__file__).parent
RULES = (HERE / "project/CLAUDE.md").read_text()


def samples():
    for line in (HERE / "prompts.tsv").read_text().splitlines():
        name, prompt = line.split("\t", 1)
        yield Sample(id=name, input=prompt, metadata={"case": name},
                     setup=f"cp -R '{HERE}/project/.' . && rm -f CLAUDE.md")  # rules go to the prompt instead


@scorer(metrics={"task": [mean()], "rule": [mean()]})
def checks():
    async def score(state: TaskState, target: Target):
        case = state.metadata["case"]
        r = await sandbox().exec(["sh", "-c", f"PYTHONPATH=. python3 '{HERE}/checks/{case}.py'"], timeout=120)
        out = r.stdout + r.stderr
        return Score(value={"task": int("task=ok" in out), "rule": int("rule=ok" in out)},
                     explanation=out[-300:])
    return score


@task
def textkit(rules: bool = True):
    prompt = "You are a coding agent working in a Python repo in the current directory."
    if rules:
        prompt += "\n\nProject rules (CLAUDE.md):\n" + RULES
    return Task(dataset=list(samples()),
                solver=react(prompt=prompt, tools=[bash(timeout=180)]),
                scorer=checks(), sandbox="local")
