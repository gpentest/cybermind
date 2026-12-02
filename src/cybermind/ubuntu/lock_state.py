"""Machine à états du verrouillage (module pur).

Plusieurs sources signalent le même verrouillage (GNOME ScreenSaver, logind
``Lock``/``Unlock``, propriété ``LockedHint``). La machine ne produit une
transition que lors d'un **changement d'état réel** : un double signal ne
déclenche jamais deux séries de questions, et un « déverrouillage » sans
verrouillage préalable observé est ignoré.
"""
from __future__ import annotations

from typing import Literal

Transition = Literal["locked", "unlocked"]


class LockStateMachine:
    def __init__(self) -> None:
        self.locked: bool | None = None  # inconnu au démarrage

    def feed(self, locked: bool, source: str = "") -> Transition | None:
        if self.locked is None:
            self.locked = locked
            return "locked" if locked else None
        if locked == self.locked:
            return None
        self.locked = locked
        return "locked" if locked else "unlocked"
