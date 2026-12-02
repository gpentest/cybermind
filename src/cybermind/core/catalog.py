"""Référentiel pédagogique : domaines, niveaux, types de questions, formats de réponse."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    code: str
    name: str
    short: str
    color: str
    icon: str  # caractère affiché dans l'UI


DOMAINS: dict[str, Domain] = {d.code: d for d in [
    Domain("linux", "Linux & Administration système", "Linux", "#00D9FF", "❯_"),
    Domain("network", "Réseaux informatiques", "Réseaux", "#087CFF", "⇄"),
    Domain("security", "Cybersécurité & Pentesting", "Cybersécurité", "#7957FF", "⛨"),
    Domain("dev", "Développement Web & Programmation", "Développement", "#3DDC97", "</>"),
    Domain("devops", "DevOps & Infrastructure", "DevOps", "#FFB547", "∞"),
    Domain("ot", "Cybersécurité industrielle OT/ICS", "OT/ICS", "#FF5C7A", "⚙"),
]}

LEVELS: dict[int, str] = {
    1: "Débutant",
    2: "Initié",
    3: "Intermédiaire",
    4: "Avancé",
    5: "Expert",
    6: "Professionnel",
}

LEVEL_GOALS: dict[int, str] = {
    1: "Découvrir les concepts",
    2: "Commencer à utiliser les connaissances",
    3: "Développer les capacités techniques",
    4: "Diagnostiquer et résoudre des problèmes",
    5: "Maîtriser les concepts complexes",
    6: "Missions professionnelles réelles",
}

QUESTION_TYPES: dict[str, str] = {
    "single_choice": "QCM à choix unique",
    "multiple_choice": "QCM à choix multiples",
    "open": "Question ouverte",
    "technical": "Question technique",
    "reasoning": "Raisonnement",
    "command_analysis": "Analyse de commande",
    "script_analysis": "Analyse de script",
    "config_reading": "Lecture de configuration",
    "network_calc": "Calcul réseau",
    "diagnostic": "Diagnostic",
    "case_study": "Étude de cas",
    "simulation": "Simulation professionnelle",
    "comparison": "Comparaison",
    "practical": "Exercice pratique",
    "error_identification": "Identification d'erreur",
}

# Format de réponse = manière dont la réponse est saisie et corrigée.
ANSWER_FORMATS = ("single", "multiple", "text", "numeric", "rubric")

VERDICT_LABELS = {"correct": "Correct", "partial": "Partiellement correct", "incorrect": "Incorrect"}
