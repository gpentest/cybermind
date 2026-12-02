"""Lecture/écriture validée des paramètres (table ``settings``)."""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select

from cybermind.core.config import SPECS, default_settings, validate_setting
from cybermind.database.engine import Database
from cybermind.database.models import Setting

log = logging.getLogger(__name__)


class SettingsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def all(self) -> dict[str, Any]:
        values = default_settings()
        with self.db.session() as s:
            for row in s.scalars(select(Setting)):
                if row.key in SPECS:
                    try:
                        values[row.key] = validate_setting(row.key, row.value)
                    except ValueError:
                        log.warning("Paramètre corrompu ignoré : %s", row.key)
        return values

    def get(self, key: str) -> Any:
        return self.all()[key]

    def set(self, key: str, value: Any) -> None:
        validate_setting(key, value)
        with self.db.session() as s:
            row = s.get(Setting, key)
            if row is None:
                s.add(Setting(key=key, value=value))
            else:
                row.value = value

    def update(self, values: dict[str, Any]) -> None:
        for k, v in values.items():
            validate_setting(k, v)
        for k, v in values.items():
            self.set(k, v)
