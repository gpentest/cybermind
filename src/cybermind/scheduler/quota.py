"""Règles du quota quotidien et filtrage des événements de session (module pur).

* 2 questions par événement valide, 10 au maximum par jour (date locale) ;
* s'il ne reste qu'une question dans le quota, on n'en propose qu'une ;
* « startup » : un seul par couple (boot, session) — un redémarrage du service
  après un plantage ne redéclenche rien ;
* « unlock » : uniquement après un verrouillage observé, et pas moins de
  ``debounce`` secondes après le précédent événement accepté ;
* « manual » : l'ouverture manuelle de la fenêtre ne consomme jamais de quota
  (elle ne fait que reproposer les questions en attente).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

EVENT_KINDS = ("startup", "unlock", "manual")


@dataclass(frozen=True)
class QuotaPolicy:
    daily_limit: int = 10
    per_event: int = 2

    def remaining(self, granted_today: int) -> int:
        return max(0, self.daily_limit - granted_today)

    def grant(self, granted_today: int) -> int:
        return min(self.per_event, self.remaining(granted_today))


@dataclass(frozen=True)
class EventDecision:
    accepted: bool
    reason: str


def decide_event(kind: str, now: dt.datetime, *, last_accepted_at: dt.datetime | None,
                 debounce_seconds: int, startup_key_seen: bool = False) -> EventDecision:
    """Décide si un événement doit ouvrir une nouvelle série de questions."""
    if kind not in EVENT_KINDS:
        return EventDecision(False, "type d'événement inconnu")
    if kind == "manual":
        return EventDecision(False, "ouverture manuelle : aucune question supplémentaire")
    if kind == "startup" and startup_key_seen:
        return EventDecision(False, "démarrage déjà compté pour cette session")
    if last_accepted_at is not None and debounce_seconds > 0:
        delta = (now - last_accepted_at).total_seconds()
        if 0 <= delta < debounce_seconds:
            return EventDecision(False, f"anti-rebond ({int(delta)} s < {debounce_seconds} s)")
    return EventDecision(True, "ok")
