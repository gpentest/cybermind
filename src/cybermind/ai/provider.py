"""Point d'extension IA (optionnel, désactivé par défaut).

CyberMind fonctionne entièrement hors ligne. Ce module définit l'interface
qu'un fournisseur d'IA devra implémenter (génération de questions,
reformulation d'explications). Règles imposées :

* aucun appel réseau sans ``ai_enabled = True`` **et** un fournisseur explicitement configuré ;
* aucune donnée personnelle (réponses, statistiques) n'est envoyée ;
* une question générée passe par ``validate_question`` puis par ``coherence_check``,
  est enregistrée avec ``origin = "ai"`` et ``status = "draft"`` : elle n'est jamais
  présentée comme une vérité technique tant qu'elle n'a pas été relue et validée.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from cybermind.evaluation.evaluator import evaluate
from cybermind.questions.schema import QuestionError, answer_spec, validate_question


class AIProvider(Protocol):
    name: str

    def generate_questions(self, domain: str, level: int, topic: str, n: int) -> list[dict]: ...


class NullProvider:
    """Fournisseur par défaut : ne fait rien et ne contacte aucun service."""
    name = "aucun"

    def generate_questions(self, domain: str, level: int, topic: str, n: int) -> list[dict]:
        return []


@dataclass
class CoherenceReport:
    ok: bool
    problems: list[str] = field(default_factory=list)


def coherence_check(question: dict) -> CoherenceReport:
    """Contrôles automatiques minimaux avant relecture humaine."""
    problems: list[str] = []
    try:
        q = validate_question(dict(question), question.get("domain", ""))
    except QuestionError as exc:
        return CoherenceReport(False, [str(exc)])
    fmt = q["format"]
    if fmt == "rubric":
        if evaluate("rubric", answer_spec(q), q["expected"]).verdict != "correct":
            problems.append("La réponse modèle ne satisfait pas sa propre grille de correction.")
        if evaluate("rubric", answer_spec(q), "je ne sais pas").score >= 0.4:
            problems.append("Une réponse vide obtient une note trop élevée.")
    if fmt in ("single", "multiple"):
        if any(not c.get("correct") and not c.get("why") for c in q.get("choices", [])):
            problems.append("Chaque mauvaise proposition doit être expliquée.")
    if not q.get("sources"):
        problems.append("Aucune source citée : vérification manuelle impossible.")
    return CoherenceReport(not problems, problems)


def prepare_generated(question: dict) -> dict:
    """Marque une question générée comme brouillon à relire (jamais publiée automatiquement)."""
    q = dict(question)
    q["origin"], q["status"] = "ai", "draft"
    return q


def get_provider(settings: dict) -> AIProvider:
    # Aucun fournisseur externe n'est livré : l'ajout d'un fournisseur doit être un choix explicite.
    return NullProvider()
