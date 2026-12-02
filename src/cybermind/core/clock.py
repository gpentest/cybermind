"""Horloge injectable : la date locale Ubuntu fait foi pour le quota quotidien."""
from __future__ import annotations

import datetime as dt
from typing import Protocol


class Clock(Protocol):
    def now(self) -> dt.datetime: ...


class SystemClock:
    """Heure locale du système (fuseau configuré dans Ubuntu)."""

    def now(self) -> dt.datetime:
        return dt.datetime.now().replace(microsecond=0)


class FixedClock:
    """Horloge contrôlable pour les tests."""

    def __init__(self, start: dt.datetime) -> None:
        self._now = start

    def now(self) -> dt.datetime:
        return self._now

    def set(self, value: dt.datetime) -> None:
        self._now = value

    def advance(self, **kwargs) -> dt.datetime:
        self._now = self._now + dt.timedelta(**kwargs)
        return self._now


def local_day(moment: dt.datetime) -> dt.date:
    return moment.date()
