"""Lecture et validation de la banque de questions (module pur, sans base de données)."""
from __future__ import annotations

import json
from pathlib import Path

from cybermind.core.paths import QUESTIONS_DIR
from cybermind.questions.generators.subnet import generate_all as generate_subnets
from cybermind.questions.schema import QuestionError, validate_question

MAX_IMPORT_BYTES = 5 * 1024 * 1024


def read_bank_file(path: Path) -> list[dict]:
    if path.stat().st_size > MAX_IMPORT_BYTES:
        raise QuestionError(f"{path.name}: fichier trop volumineux")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        raise QuestionError(f"{path.name}: format attendu {{'domain':…, 'questions':[…]}}")
    default = data.get("domain")
    for q in data["questions"]:
        if isinstance(q, dict) and default and "domain" not in q:
            q["domain"] = default
    return data["questions"]


def builtin_questions(directory: Path = QUESTIONS_DIR) -> tuple[list[dict], list[str]]:
    """Charge et valide toute la banque intégrée. Retourne (questions, erreurs)."""
    raw: list[dict] = []
    errors: list[str] = []
    for path in sorted(directory.glob("*.json")):
        try:
            raw.extend(read_bank_file(path))
        except (QuestionError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: {exc}")
    generated = generate_subnets()
    for q in generated:
        q["origin"] = "generated"
    raw.extend(generated)
    valid: list[dict] = []
    seen: set[str] = set()
    for q in raw:
        try:
            v = validate_question(q)
        except QuestionError as exc:
            errors.append(str(exc))
            continue
        if v["id"] in seen:
            errors.append(f"{v['id']}: identifiant en double")
            continue
        seen.add(v["id"])
        valid.append(v)
    return valid, errors
