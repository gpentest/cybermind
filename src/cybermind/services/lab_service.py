"""CyberMind Lab : exercices pratiques **simulés**.

Aucune commande n'est jamais exécutée sur le système réel : le terminal du
lab compare la saisie à des motifs et renvoie une sortie pré-enregistrée.
Les étapes sont corrigées par le même moteur que les questions.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select

from cybermind.core.catalog import DOMAINS
from cybermind.core.paths import LABS_DIR
from cybermind.database.engine import Database
from cybermind.database.models import Lab, LabResult
from cybermind.evaluation.evaluator import Evaluation, evaluate, normalize
from cybermind.questions.loader import ensure_categories

USER_ID = 1


class LabError(ValueError):
    pass


def validate_lab(lab: dict) -> dict:
    for key in ("id", "domain", "title", "level", "summary", "scenario", "steps"):
        if key not in lab:
            raise LabError(f"lab {lab.get('id', '?')}: champ manquant {key}")
    if lab["domain"] not in DOMAINS or not 1 <= int(lab["level"]) <= 6:
        raise LabError(f"lab {lab['id']}: domaine ou niveau invalide")
    if not lab["steps"]:
        raise LabError(f"lab {lab['id']}: aucune étape")
    for cmd in lab.get("commands", []):
        re.compile(cmd["match"])
        if "output" not in cmd:
            raise LabError(f"lab {lab['id']}: commande sans sortie")
    for step in lab["steps"]:
        if step.get("format") not in ("single", "multiple", "text", "numeric", "rubric"):
            raise LabError(f"lab {lab['id']}: format d'étape invalide")
        if "prompt" not in step or "explanation" not in step:
            raise LabError(f"lab {lab['id']}: étape incomplète")
    return lab


@dataclass
class TerminalReply:
    output: str
    known: bool


class SimulatedTerminal:
    """Terminal factice : correspondance de motifs → sortie enregistrée. Jamais de ``subprocess``."""

    def __init__(self, lab: dict) -> None:
        self.commands = lab.get("commands", [])
        self.prompt = lab.get("prompt", "student@lab:~$")
        self.history: list[str] = []

    def run(self, line: str) -> TerminalReply:
        line = line.strip()
        if not line:
            return TerminalReply("", True)
        self.history.append(line)
        if line in ("help", "aide"):
            names = sorted({c.get("hint", c["match"]) for c in self.commands})
            return TerminalReply("Commandes disponibles dans ce lab :\n  " + "\n  ".join(names), True)
        if line == "clear":
            return TerminalReply("\x0c", True)
        try:
            norm = " ".join(shlex.split(line))
        except ValueError:
            norm = line
        for cmd in self.commands:
            if re.fullmatch(cmd["match"], norm) or re.fullmatch(cmd["match"], line):
                return TerminalReply(cmd["output"], True)
        prog = norm.split(" ")[0] if norm else ""
        return TerminalReply(f"{prog}: commande non simulée dans ce lab (tape « aide »)", False)


class LabService:
    def __init__(self, db: Database, directory: Path = LABS_DIR) -> None:
        self.db = db
        self.directory = directory

    def sync(self) -> int:
        n = 0
        with self.db.session() as s:
            ensure_categories(s)
            for path in sorted(self.directory.glob("*.json")):
                data = json.loads(path.read_text(encoding="utf-8"))
                for lab in data if isinstance(data, list) else data.get("labs", []):
                    validate_lab(lab)
                    row = s.get(Lab, lab["id"])
                    if row is None:
                        row = Lab(id=lab["id"])
                        s.add(row)
                    row.category_code, row.title, row.level = lab["domain"], lab["title"], int(lab["level"])
                    row.summary, row.data = lab["summary"], lab
                    n += 1
        return n

    def labs(self) -> list[Lab]:
        with self.db.session() as s:
            return list(s.scalars(select(Lab).order_by(Lab.category_code, Lab.level, Lab.id)))

    def best_scores(self) -> dict[str, float]:
        with self.db.session() as s:
            out: dict[str, float] = {}
            for r in s.scalars(select(LabResult).where(LabResult.completed_at.is_not(None))):
                out[r.lab_id] = max(out.get(r.lab_id, 0.0), r.score)
            return out

    @staticmethod
    def evaluate_step(step: dict, response: Any) -> Evaluation:
        return evaluate(step["format"], step, response)

    def save_result(self, lab_id: str, step_scores: list[float], started: dt.datetime, now: dt.datetime) -> float:
        score = round(sum(step_scores) / len(step_scores), 3) if step_scores else 0.0
        with self.db.session() as s:
            s.add(LabResult(user_id=USER_ID, lab_id=lab_id, started_at=started, completed_at=now, score=score,
                            steps={"scores": step_scores}))
        return score


def command_matches(expected: str, typed: str) -> bool:
    return normalize(expected) == normalize(typed)
