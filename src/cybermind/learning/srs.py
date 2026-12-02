"""Répétition espacée : SM-2 modifié pour la maîtrise réelle.

Différences avec SM-2 classique :

* la qualité (0–5) vient du score pédagogique **et** du temps de réponse ;
* les premiers intervalles sont plus courts pour les niveaux élevés ;
* une réussite **anticipée** (avant l'échéance) n'augmente pas le compteur de
  répétitions : réussir deux fois le même jour n'est pas une preuve de rétention ;
* une question n'est « acquise » qu'après un nombre de réussites espacées qui
  dépend de son niveau (2 pour les bases, jusqu'à 4 pour Expert/Pro) ;
* un échec (« lapse ») renvoie la question le lendemain et réduit la facilité.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, replace

MIN_EF = 1.3
MAX_EF = 2.8
INITIAL_EF = 2.5

# Intervalles (jours) des deux premières réussites, selon le niveau.
_FIRST_INTERVALS = {1: (1, 4), 2: (1, 4), 3: (1, 3), 4: (1, 3), 5: (1, 2), 6: (1, 2)}
_REQUIRED_REPS = {1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 4}
ACQUIRED_MIN_INTERVAL = 6  # jours


@dataclass(frozen=True)
class ReviewState:
    ef: float = INITIAL_EF
    repetitions: int = 0
    interval_days: int = 0
    lapses: int = 0
    due: dt.datetime | None = None
    last_score: float = 0.0
    attempts: int = 0


def quality_from(score: float, elapsed_s: float | None = None, expected_s: float | None = None) -> int:
    """Convertit un score 0..1 en qualité SM-2 (0..5)."""
    if score >= 0.95:
        q = 5
    elif score >= 0.8:
        q = 4
    elif score >= 0.6:
        q = 3
    elif score >= 0.4:
        q = 2
    elif score > 0:
        q = 1
    else:
        q = 0
    # Une bonne réponse très lente traduit une connaissance encore fragile.
    if q >= 4 and elapsed_s and expected_s and elapsed_s > 2.5 * expected_s:
        q -= 1
    return q


def required_repetitions(level: int) -> int:
    return _REQUIRED_REPS.get(level, 3)


def review(state: ReviewState, quality: int, level: int, now: dt.datetime) -> ReviewState:
    """Applique une révision et retourne le nouvel état (fonction pure)."""
    if not 0 <= quality <= 5:
        raise ValueError("quality doit être entre 0 et 5")
    ef = state.ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    ef = max(MIN_EF, min(MAX_EF, ef))
    score = quality / 5
    early = state.due is not None and now < state.due - dt.timedelta(hours=12)

    if quality < 3:
        # Échec : retour rapide (lendemain), répétitions remises à zéro.
        return replace(state, ef=ef, repetitions=0, interval_days=1,
                       lapses=state.lapses + (1 if state.repetitions > 0 else 0),
                       due=now + dt.timedelta(days=1), last_score=score, attempts=state.attempts + 1)

    if early:
        # Réussite anticipée : on mémorise le résultat sans accélérer la progression.
        return replace(state, ef=ef, last_score=score, attempts=state.attempts + 1)

    reps = state.repetitions + 1
    first, second = _FIRST_INTERVALS.get(level, (1, 3))
    if reps == 1:
        interval = first
    elif reps == 2:
        interval = second
    else:
        interval = max(state.interval_days + 1, round(state.interval_days * ef))
    if quality == 3:
        # Réponse juste mais hésitante / partielle : croissance freinée.
        interval = max(1, round(interval * 0.6))
    interval = min(interval, 365)
    return replace(state, ef=ef, repetitions=reps, interval_days=interval,
                   due=now + dt.timedelta(days=interval), last_score=score, attempts=state.attempts + 1)


def mastery(state: ReviewState, level: int) -> float:
    """Estimation 0..1 de la maîtrise réelle d'une question.

    Combine le nombre de réussites espacées exigé par le niveau et la qualité
    de la dernière réponse. Le nombre brut de bonnes réponses ne suffit pas.
    """
    if state.attempts == 0:
        return 0.0
    req = required_repetitions(level)
    progress = min(1.0, state.repetitions / req)
    spacing = min(1.0, state.interval_days / ACQUIRED_MIN_INTERVAL) if state.repetitions else 0.0
    value = 0.55 * progress + 0.25 * spacing + 0.20 * state.last_score
    # Des échecs répétés signalent une notion fragile.
    value *= max(0.6, 1 - 0.1 * state.lapses)
    return round(min(1.0, value), 3)


def is_acquired(state: ReviewState, level: int) -> bool:
    return (state.repetitions >= required_repetitions(level)
            and state.interval_days >= ACQUIRED_MIN_INTERVAL
            and state.last_score >= 0.6)
