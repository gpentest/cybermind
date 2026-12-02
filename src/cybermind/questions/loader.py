"""Import des questions dans la base : banque intégrée, fichiers utilisateur, doublons.

* La banque intégrée (``data/questions/*.json`` + générateurs) est synchronisée
  à chaque démarrage : les questions nouvelles ou corrigées sont mises à jour,
  l'historique de l'utilisateur (tentatives, révisions) est conservé.
* Une question retirée de la banque n'est pas supprimée (l'historique y fait
  référence) : elle passe au statut ``retired``.
* L'import utilisateur refuse les identifiants déjà pris par la banque intégrée
  et signale les doublons de contenu (même énoncé/choix).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from cybermind.core.catalog import DOMAINS
from cybermind.core.paths import QUESTIONS_DIR
from cybermind.database.models import Answer, Category, Question, Subcategory
from cybermind.questions.generators.subnet import generate_all as generate_subnets
from cybermind.questions.schema import QuestionError, answer_spec, content_hash, validate_question

log = logging.getLogger(__name__)
MAX_IMPORT_BYTES = 5 * 1024 * 1024


@dataclass
class ImportReport:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    retired: int = 0
    duplicates: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def summary(self) -> str:
        parts = [f"{self.added} ajoutée(s)", f"{self.updated} mise(s) à jour", f"{self.unchanged} inchangée(s)"]
        if self.retired:
            parts.append(f"{self.retired} retirée(s)")
        if self.duplicates:
            parts.append(f"{len(self.duplicates)} doublon(s) ignoré(s)")
        if self.errors:
            parts.append(f"{len(self.errors)} erreur(s)")
        return ", ".join(parts)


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


def ensure_categories(s: Session) -> None:
    existing = {c.code for c in s.scalars(select(Category))}
    for pos, d in enumerate(DOMAINS.values()):
        if d.code not in existing:
            s.add(Category(code=d.code, name=d.name, position=pos))
    s.flush()


def _subcategory(s: Session, cache: dict, domain: str, name: str) -> Subcategory:
    key = (domain, name)
    if key not in cache:
        sub = s.scalar(select(Subcategory).where(Subcategory.category_code == domain, Subcategory.name == name))
        if sub is None:
            sub = Subcategory(category_code=domain, name=name)
            s.add(sub)
            s.flush()
        cache[key] = sub
    return cache[key]


def _fields(q: dict, sub: Subcategory) -> dict:
    spec = answer_spec(q)
    spec.pop("choices", None)
    return dict(
        category_code=q["domain"], subcategory_id=sub.id, level=q["level"], qtype=q["type"], fmt=q["format"],
        prompt=q["prompt"], context=q.get("context", ""), expected=q["expected"], explanation=q["explanation"],
        example=q.get("example", ""), command=q.get("command", ""), pitfall=q.get("pitfall", ""),
        followup=q.get("followup", ""), exercise=q.get("exercise", ""), time_s=q["time"],
        skills=q["skills"], sources=q["sources"], spec=spec, content_hash=content_hash(q),
    )


def _apply(s: Session, row: Question, q: dict, sub: Subcategory) -> bool:
    """Met à jour ``row`` ; retourne True si quelque chose a changé."""
    changed = False
    for key, value in _fields(q, sub).items():
        if getattr(row, key) != value:
            setattr(row, key, value)
            changed = True
    new_choices = [(c["text"], bool(c["correct"]), c.get("why", "")) for c in q.get("choices", [])]
    old_choices = [(a.text, a.is_correct, a.why) for a in row.answers]
    if new_choices != old_choices:
        row.answers.clear()
        s.flush()
        for i, (t, ok, why) in enumerate(new_choices):
            row.answers.append(Answer(position=i, text=t, is_correct=ok, why=why))
        changed = True
    return changed


def upsert_questions(s: Session, questions: Iterable[dict], origin: str = "builtin",
                     protect_builtin: bool = False) -> ImportReport:
    report = ImportReport()
    ensure_categories(s)
    cache: dict = {}
    existing = {q.id: q for q in s.scalars(select(Question))}
    hashes = {q.content_hash: q.id for q in existing.values()}
    for q in questions:
        q_origin = q.get("origin", origin)
        h = content_hash(q)
        row = existing.get(q["id"])
        if row is not None and protect_builtin and row.origin in ("builtin", "generated"):
            report.errors.append(f"{q['id']}: identifiant réservé à la banque intégrée")
            continue
        if h in hashes and hashes[h] != q["id"]:
            report.duplicates.append(f"{q['id']} ≡ {hashes[h]}")
            continue
        sub = _subcategory(s, cache, q["domain"], q["subdomain"])
        if row is None:
            row = Question(id=q["id"], origin=q_origin, status="active", validated=q_origin != "ai")
            s.add(row)
            _apply(s, row, q, sub)
            existing[q["id"]] = row
            report.added += 1
        else:
            changed = _apply(s, row, q, sub)
            if row.status == "retired":
                row.status = "active"
                changed = True
            report.updated += int(changed)
            report.unchanged += int(not changed)
        hashes[h] = q["id"]
    s.flush()
    return report


def sync_builtin(s: Session, directory: Path = QUESTIONS_DIR) -> ImportReport:
    questions, errors = builtin_questions(directory)
    report = upsert_questions(s, questions)
    report.errors.extend(errors)
    ids = {q["id"] for q in questions}
    for row in s.scalars(select(Question).where(Question.origin.in_(("builtin", "generated")))):
        if row.id not in ids and row.status != "retired":
            row.status = "retired"
            report.retired += 1
    for e in errors:
        log.warning("Banque de questions : %s", e)
    return report


def import_user_file(s: Session, path: Path) -> ImportReport:
    """Importe un fichier de questions personnelles (validation complète, doublons ignorés)."""
    report = ImportReport()
    try:
        raw = read_bank_file(path)
    except (QuestionError, json.JSONDecodeError, OSError) as exc:
        report.errors.append(str(exc))
        return report
    valid = []
    for q in raw:
        try:
            valid.append(validate_question(q))
        except QuestionError as exc:
            report.errors.append(str(exc))
    sub_report = upsert_questions(s, valid, origin="user", protect_builtin=True)
    sub_report.errors = report.errors + sub_report.errors
    return sub_report


def export_question(row: Question) -> dict:
    q = {
        "id": row.id, "domain": row.category_code, "subdomain": row.subcategory.name, "level": row.level,
        "type": row.qtype, "format": row.fmt, "prompt": row.prompt, "expected": row.expected,
        "explanation": row.explanation, "time": row.time_s, "skills": row.skills, "sources": row.sources,
    }
    for key in ("context", "example", "command", "pitfall", "followup", "exercise"):
        if getattr(row, key):
            q[key] = getattr(row, key)
    q.update(row.evaluation_spec())
    return q
