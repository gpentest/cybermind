"""Niveaux de progression : Débutant → Initié → Intermédiaire → Avancé → Expert → Professionnel.

Un niveau se **valide par la maîtrise démontrée**, jamais par le volume :
pour valider le niveau L d'un domaine il faut, à ce niveau, un nombre minimal
de questions dont la maîtrise (voir ``srs.mastery``) dépasse un seuil, et
avoir validé tous les niveaux inférieurs.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Iterable, Mapping

from cybermind.core.catalog import LEVELS

MASTERY_THRESHOLD = 0.6
REQUIRED_MASTERED = 4  # questions maîtrisées exigées par niveau (ou toutes s'il y en a moins)


@dataclass
class DomainLevel:
    domain: str
    achieved: int  # 0..6 (0 = rien validé)
    working: int  # niveau en cours de travail (1..6)
    per_level: dict[int, tuple[int, int]]  # niveau -> (maîtrisées, requises)
    mastery: float  # maîtrise moyenne du domaine sur les questions vues

    @property
    def title(self) -> str:
        return LEVELS[max(1, self.achieved)]


def domain_level(domain: str, masteries: Mapping[int, Iterable[float]], available: Mapping[int, int]) -> DomainLevel:
    """``masteries[L]`` = maîtrises des questions vues au niveau L ; ``available[L]`` = nb de questions."""
    achieved = 0
    per_level: dict[int, tuple[int, int]] = {}
    all_values: list[float] = []
    for lvl in range(1, 7):
        values = list(masteries.get(lvl, []))
        all_values.extend(values)
        required = min(REQUIRED_MASTERED, max(1, available.get(lvl, 0)))
        mastered = sum(1 for v in values if v >= MASTERY_THRESHOLD)
        per_level[lvl] = (mastered, required)
        if achieved == lvl - 1 and available.get(lvl, 0) > 0 and mastered >= required:
            achieved = lvl
    working = min(6, achieved + 1)
    return DomainLevel(domain, achieved, working, per_level, round(mean(all_values), 3) if all_values else 0.0)


def global_level(levels: Iterable[DomainLevel]) -> int:
    """Niveau global = moyenne (arrondie vers le bas) des niveaux validés des domaines actifs."""
    values = [d.achieved for d in levels]
    if not values:
        return 0
    return int(sum(values) // len(values))


def level_title(achieved: int) -> str:
    return LEVELS[max(1, min(6, achieved))]
