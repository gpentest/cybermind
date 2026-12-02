"""Correction pédagogique des réponses.

Module pur (sans Qt ni SQL). Formats pris en charge :

* ``single``   : QCM à choix unique (index de la réponse) ;
* ``multiple`` : QCM à choix multiples, notation partielle (bonnes − mauvaises) ;
* ``numeric``  : calcul (tolérance, plusieurs valeurs acceptées) ;
* ``text``     : réponse courte (commande, mot-clé) comparée à des motifs regex ;
* ``rubric``   : question ouverte notée par critères. Chaque critère liste des
  formulations équivalentes : on n'impose jamais une phrase exacte, et l'on
  indique précisément **ce qui manque** au lieu de déclarer « faux ».
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Sequence

CORRECT_THRESHOLD = 0.8
RUBRIC_CORRECT_THRESHOLD = 0.7
PARTIAL_THRESHOLD = 0.4


@dataclass
class CriterionResult:
    label: str
    weight: float
    met: bool
    hint: str = ""


@dataclass
class Evaluation:
    score: float
    verdict: str  # correct | partial | incorrect
    feedback: list[str] = field(default_factory=list)
    criteria: list[CriterionResult] = field(default_factory=list)

    @property
    def missing(self) -> list[CriterionResult]:
        return [c for c in self.criteria if not c.met]

    @property
    def met(self) -> list[CriterionResult]:
        return [c for c in self.criteria if c.met]


def normalize(text: str) -> str:
    """Minuscules, sans accents, espaces compactés (rend la correction tolérante)."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("’", "'").replace("`", "")
    return re.sub(r"\s+", " ", text).strip()


def _verdict(score: float, correct_threshold: float = CORRECT_THRESHOLD) -> str:
    if score >= correct_threshold - 1e-9:
        return "correct"
    if score >= PARTIAL_THRESHOLD - 1e-9:
        return "partial"
    return "incorrect"


def _safe_search(pattern: str, text: str) -> bool:
    """Recherche regex insensible à la casse ; un motif invalide est traité comme littéral."""
    try:
        return re.search(pattern, text, flags=re.IGNORECASE) is not None
    except re.error:
        return normalize(pattern) in text


def evaluate_single(choices: Sequence[dict], selected: int | None) -> Evaluation:
    correct_idx = [i for i, c in enumerate(choices) if c.get("correct")]
    ok = selected is not None and selected in correct_idx
    feedback = []
    if selected is None:
        feedback.append("Aucune réponse sélectionnée.")
    return Evaluation(1.0 if ok else 0.0, "correct" if ok else "incorrect", feedback)


def evaluate_multiple(choices: Sequence[dict], selected: Sequence[int]) -> Evaluation:
    sel = set(selected or [])
    good = {i for i, c in enumerate(choices) if c.get("correct")}
    if not good:
        return Evaluation(0.0, "incorrect", ["Question mal définie : aucune bonne réponse."])
    hits = len(sel & good)
    wrong = len(sel - good)
    score = max(0.0, (hits - wrong) / len(good))
    feedback = []
    if hits < len(good):
        feedback.append(f"{len(good) - hits} bonne(s) réponse(s) non cochée(s).")
    if wrong:
        feedback.append(f"{wrong} réponse(s) cochée(s) à tort.")
    verdict = "correct" if sel == good else _verdict(min(score, 0.79))
    return Evaluation(round(score, 3), verdict, feedback)


_NUM_RE = re.compile(r"[-+]?\d+(?:[.,]\d+)?")


def evaluate_numeric(spec: dict, answer: str) -> Evaluation:
    text = normalize(answer)
    accepted_text = [normalize(str(a)) for a in spec.get("accept_text", [])]
    if text and text in accepted_text:
        return Evaluation(1.0, "correct")
    numbers = _NUM_RE.findall(text)
    if not numbers:
        return Evaluation(0.0, "incorrect", ["Réponse attendue : une valeur numérique."])
    tol = float(spec.get("tolerance", 0))
    accepted = [float(a) for a in spec.get("accept", [])]
    # On évalue la dernière valeur saisie : « 32 - 2 = 30 » → 30.
    value = float(numbers[-1].replace(",", "."))
    ok = any(math.isclose(value, a, abs_tol=tol) for a in accepted)
    if ok:
        return Evaluation(1.0, "correct")
    return Evaluation(0.0, "incorrect", [f"Valeur donnée : {numbers[-1]}."])


def evaluate_text(spec: dict, answer: str) -> Evaluation:
    text = normalize(answer)
    if not text:
        return Evaluation(0.0, "incorrect", ["Aucune réponse saisie."])
    for pattern in spec.get("accept", []):
        if _safe_search(pattern, text):
            return Evaluation(1.0, "correct")
    for item in spec.get("partial", []):
        if _safe_search(item["pattern"], text):
            return Evaluation(0.5, "partial", [item.get("hint", "Réponse incomplète.")])
    return Evaluation(0.0, "incorrect")


def evaluate_rubric(spec: dict, answer: str) -> Evaluation:
    text = normalize(answer)
    criteria_spec = spec.get("rubric", [])
    total = sum(float(c.get("weight", 1)) for c in criteria_spec) or 1.0
    results: list[CriterionResult] = []
    gained = 0.0
    for c in criteria_spec:
        w = float(c.get("weight", 1))
        met = any(_safe_search(p, text) for p in c.get("any", []))
        if met:
            gained += w
        results.append(CriterionResult(c["label"], w, met, c.get("hint", "")))
    score = gained / total
    feedback: list[str] = []
    min_words = int(spec.get("min_words", 0))
    words = len(text.split())
    if min_words and words < min_words:
        feedback.append(f"Réponse courte ({words} mots) : développe ton raisonnement.")
        score *= 0.85
    # Des pratiques dangereuses pénalisent la note (sécurité de la solution).
    for bad in spec.get("penalties", []):
        if _safe_search(bad["pattern"], text):
            score = max(0.0, score - float(bad.get("malus", 0.2)))
            feedback.append("⚠ " + bad.get("hint", "Pratique risquée détectée."))
    score = round(min(1.0, score), 3)
    return Evaluation(score, _verdict(score, RUBRIC_CORRECT_THRESHOLD), feedback, results)


def evaluate(answer_format: str, spec: dict[str, Any], response: Any) -> Evaluation:
    """Point d'entrée unique. ``response`` dépend du format (int, liste d'int, texte)."""
    if answer_format == "single":
        return evaluate_single(spec.get("choices", []), response)
    if answer_format == "multiple":
        return evaluate_multiple(spec.get("choices", []), response or [])
    if answer_format == "numeric":
        return evaluate_numeric(spec, str(response or ""))
    if answer_format == "text":
        return evaluate_text(spec, str(response or ""))
    if answer_format == "rubric":
        return evaluate_rubric(spec, str(response or ""))
    raise ValueError(f"Format de réponse inconnu : {answer_format}")


def self_assessment_score(level: str) -> float:
    """Auto-évaluation après lecture de la correction (questions ouvertes)."""
    return {"yes": 1.0, "partly": 0.6, "no": 0.0}[level]


def combine_with_self_assessment(auto_score: float, self_score: float) -> float:
    """Combine la note automatique et l'auto-évaluation honnête de l'apprenant.

    * Si l'apprenant s'estime moins bon que la machine (réponse devinée), on le croit.
    * S'il s'estime meilleur (formulation non reconnue), on fait la moyenne :
      la rubrique par mots-clés n'est pas infaillible, mais l'auto-évaluation non plus.
    """
    if self_score <= auto_score:
        return round(self_score, 3)
    return round((auto_score + self_score) / 2, 3)
