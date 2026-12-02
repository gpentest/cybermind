"""Schéma d'une question et validation stricte (module pur).

Format JSON d'un fichier de banque ::

    {"domain": "linux", "questions": [ {question}, ... ]}

Champs d'une question (``domain`` hérite du fichier s'il est absent) :

=================  ===========================================================
id                 identifiant unique stable (ex. ``lin-l1-001``)
domain             linux | network | security | dev | devops | ot
subdomain          sous-domaine (ex. « Permissions »)
level              1..6
type               type pédagogique (voir ``catalog.QUESTION_TYPES``)
format             single | multiple | numeric | text | rubric
prompt             énoncé
context            bloc technique optionnel (sortie de commande, config, script)
choices            [{text, correct, why}] pour single/multiple
accept             motifs regex (text) ou valeurs (numeric)
accept_text        réponses textuelles acceptées (numeric)
tolerance          tolérance (numeric)
partial            [{pattern, hint}] réponses partiellement justes (text)
rubric             [{label, weight, any:[regex], hint}] (rubric)
penalties          [{pattern, malus, hint}] pratiques dangereuses (rubric)
min_words          longueur minimale conseillée (rubric)
expected           réponse attendue rédigée
explanation        explication technique détaillée
example            exemple réel
command            commande ou configuration pratique
pitfall            erreur fréquente à éviter
followup           question complémentaire pour approfondir
exercise           exercice complémentaire
time               temps estimé (secondes)
skills             compétences évaluées
sources            références (man, RFC, documentation officielle)
=================  ===========================================================
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from cybermind.core.catalog import ANSWER_FORMATS, DOMAINS, QUESTION_TYPES
from cybermind.evaluation.evaluator import normalize

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
MAX_TEXT = 8000

REQUIRED = ("id", "domain", "subdomain", "level", "type", "format", "prompt", "expected", "explanation")
OPTIONAL_TEXT = ("context", "example", "command", "pitfall", "followup", "exercise")


class QuestionError(ValueError):
    pass


def _check_text(q: dict, key: str, required: bool) -> None:
    value = q.get(key)
    if value is None or value == "":
        if required:
            raise QuestionError(f"{q.get('id', '?')}: champ obligatoire manquant « {key} »")
        return
    if not isinstance(value, str):
        raise QuestionError(f"{q.get('id')}: « {key} » doit être un texte")
    if len(value) > MAX_TEXT:
        raise QuestionError(f"{q.get('id')}: « {key} » trop long")


def _check_regexes(qid: str, patterns: Any, key: str) -> None:
    if not isinstance(patterns, list) or not patterns:
        raise QuestionError(f"{qid}: « {key} » doit être une liste non vide")
    for p in patterns:
        if not isinstance(p, str) or not p:
            raise QuestionError(f"{qid}: motif vide dans « {key} »")
        try:
            re.compile(p)
        except re.error as exc:
            raise QuestionError(f"{qid}: motif regex invalide {p!r} ({exc})") from exc


def validate_question(q: dict, default_domain: str | None = None) -> dict:
    """Valide et normalise une question. Retourne une copie prête à être stockée."""
    if not isinstance(q, dict):
        raise QuestionError("une question doit être un objet JSON")
    q = dict(q)
    if default_domain and "domain" not in q:
        q["domain"] = default_domain
    for key in REQUIRED:
        if key not in q:
            raise QuestionError(f"{q.get('id', '?')}: champ obligatoire manquant « {key} »")
    qid = q["id"]
    if not isinstance(qid, str) or not ID_RE.match(qid):
        raise QuestionError(f"identifiant invalide : {qid!r}")
    if q["domain"] not in DOMAINS:
        raise QuestionError(f"{qid}: domaine inconnu {q['domain']!r}")
    if not isinstance(q["level"], int) or not 1 <= q["level"] <= 6:
        raise QuestionError(f"{qid}: niveau hors limites (1..6)")
    if q["type"] not in QUESTION_TYPES:
        raise QuestionError(f"{qid}: type inconnu {q['type']!r}")
    fmt = q["format"]
    if fmt not in ANSWER_FORMATS:
        raise QuestionError(f"{qid}: format inconnu {fmt!r}")
    for key in ("subdomain", "prompt", "expected", "explanation"):
        _check_text(q, key, True)
    for key in OPTIONAL_TEXT:
        _check_text(q, key, False)

    if fmt in ("single", "multiple"):
        choices = q.get("choices")
        if not isinstance(choices, list) or len(choices) < 2:
            raise QuestionError(f"{qid}: au moins deux choix requis")
        for c in choices:
            if not isinstance(c, dict) or not isinstance(c.get("text"), str) or not c["text"]:
                raise QuestionError(f"{qid}: choix invalide")
            c.setdefault("correct", False)
            c.setdefault("why", "")
        n_ok = sum(1 for c in choices if c["correct"])
        if fmt == "single" and n_ok != 1:
            raise QuestionError(f"{qid}: un QCM à choix unique doit avoir exactement une bonne réponse")
        if fmt == "multiple" and n_ok < 1:
            raise QuestionError(f"{qid}: au moins une bonne réponse requise")
        texts = [normalize(c["text"]) for c in choices]
        if len(set(texts)) != len(texts):
            raise QuestionError(f"{qid}: choix en double")
    elif fmt == "numeric":
        acc = q.get("accept")
        if not isinstance(acc, list) or not acc or not all(isinstance(a, (int, float)) for a in acc):
            raise QuestionError(f"{qid}: « accept » numérique requis")
    elif fmt == "text":
        _check_regexes(qid, q.get("accept"), "accept")
        for item in q.get("partial", []):
            _check_regexes(qid, [item.get("pattern")], "partial")
    elif fmt == "rubric":
        rubric = q.get("rubric")
        if not isinstance(rubric, list) or len(rubric) < 2:
            raise QuestionError(f"{qid}: une rubrique doit comporter au moins deux critères")
        for c in rubric:
            if not isinstance(c, dict) or not c.get("label"):
                raise QuestionError(f"{qid}: critère de rubrique invalide")
            _check_regexes(qid, c.get("any"), "rubric.any")
            w = c.setdefault("weight", 1)
            if not isinstance(w, (int, float)) or w <= 0:
                raise QuestionError(f"{qid}: poids invalide")
        for p in q.get("penalties", []):
            _check_regexes(qid, [p.get("pattern")], "penalties")

    t = q.setdefault("time", 60 if q["level"] <= 2 else 120 if q["level"] <= 4 else 300)
    if not isinstance(t, int) or not 5 <= t <= 3600:
        raise QuestionError(f"{qid}: temps estimé invalide")
    for key in ("skills", "sources"):
        v = q.setdefault(key, [])
        if not isinstance(v, list) or not all(isinstance(s, str) for s in v):
            raise QuestionError(f"{qid}: « {key} » doit être une liste de textes")
    return q


def content_hash(q: dict) -> str:
    """Empreinte du contenu (énoncé + contexte + choix) pour détecter les doublons."""
    basis = normalize(q.get("prompt", "")) + "|" + normalize(q.get("context", "") or "")
    if q.get("choices"):
        basis += "|" + "|".join(sorted(normalize(c["text"]) for c in q["choices"]))
    return hashlib.sha256(basis.encode()).hexdigest()[:32]


def answer_spec(q: dict) -> dict:
    """Partie de la question nécessaire à la correction."""
    keys = ("choices", "accept", "accept_text", "tolerance", "partial", "rubric", "penalties", "min_words")
    return {k: q[k] for k in keys if k in q}


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
