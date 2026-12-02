"""CyberMind Lab : exercices pratiques **simulés**.

Aucune commande n'est jamais exécutée sur le système réel : le terminal du
lab compare la saisie à des motifs et renvoie une sortie pré-enregistrée.
Les étapes sont corrigées par le même moteur que les questions.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from sqlalchemy import select

from cybermind.core.paths import LABS_DIR
from cybermind.database.engine import Database
from cybermind.database.models import Lab, LabResult
from cybermind.evaluation.evaluator import Evaluation, evaluate
from cybermind.questions.loader import ensure_categories
from cybermind.services.lab_engine import LabError, SimulatedTerminal, TerminalReply, load_labs, validate_lab  # noqa: F401

USER_ID = 1


class LabService:
    def __init__(self, db: Database, directory: Path = LABS_DIR) -> None:
        self.db = db
        self.directory = directory

    def sync(self) -> int:
        n = 0
        with self.db.session() as s:
            ensure_categories(s)
            for lab in load_labs(self.directory):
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

