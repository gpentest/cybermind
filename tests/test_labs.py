import inspect
import re

from cybermind.evaluation.evaluator import evaluate
from cybermind.services import lab_engine
from cybermind.services.lab_engine import SimulatedTerminal, load_labs

LABS = load_labs()


def test_labs_cover_all_domains():
    assert {lab["domain"] for lab in LABS} == {"linux", "network", "security", "dev", "devops", "ot"}


def test_every_command_hint_matches_its_own_pattern():
    for lab in LABS:
        term = SimulatedTerminal(lab)
        for cmd in lab["commands"]:
            hint = cmd["hint"].split(" (")[0]
            reply = term.run(hint)
            assert reply.known, f"{lab['id']}: « {hint} » non reconnu"


def test_unknown_command_is_never_executed():
    term = SimulatedTerminal(LABS[0])
    reply = term.run("rm -rf / --no-preserve-root")
    assert not reply.known and "non simulée" in reply.output


def test_engine_never_spawns_processes():
    import ast
    tree = ast.parse(inspect.getsource(lab_engine))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                for a in n.names} | {n.module.split(".")[0] for n in ast.walk(tree)
                                     if isinstance(n, ast.ImportFrom) and n.module}
    assert not imported & {"subprocess", "os", "pty", "pexpect"}


def test_step_explanations_pass_their_rubric():
    for lab in LABS:
        for step in lab["steps"]:
            if step["format"] == "rubric":
                r = evaluate("rubric", step, step["explanation"])
                assert r.verdict == "correct", (lab["id"], step["prompt"], [c.label for c in r.missing])


def test_step_choices_and_patterns_valid():
    for lab in LABS:
        for step in lab["steps"]:
            if step["format"] in ("single", "multiple"):
                assert any(c.get("correct") for c in step["choices"])
            if step["format"] == "text":
                for p in step["accept"]:
                    re.compile(p)
