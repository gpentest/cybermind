"""Migrations versionnées (``PRAGMA user_version``).

Chaque migration est une fonction appliquée dans l'ordre. Avant toute
migration d'une base existante, une sauvegarde est réalisée par l'appelant
(voir ``services.backup_service``). Ajouter une version = ajouter une entrée
à ``MIGRATIONS`` ; ne jamais modifier une migration déjà publiée.
"""
from __future__ import annotations

import logging
from typing import Callable

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from cybermind.database.models import Base

log = logging.getLogger(__name__)


def _v1_initial(conn: Connection) -> None:
    Base.metadata.create_all(conn)


MIGRATIONS: list[tuple[int, str, Callable[[Connection], None]]] = [
    (1, "schéma initial", _v1_initial),
]
LATEST = MIGRATIONS[-1][0]


def current_version(engine: Engine) -> int:
    with engine.connect() as conn:
        return int(conn.execute(text("PRAGMA user_version")).scalar() or 0)


def pending(engine: Engine) -> list[int]:
    v = current_version(engine)
    return [n for n, _, _ in MIGRATIONS if n > v]


def migrate(engine: Engine) -> int:
    """Applique les migrations manquantes. Retourne la version finale."""
    version = current_version(engine)
    if version > LATEST:
        raise RuntimeError(f"Base en version {version}, plus récente que l'application ({LATEST}).")
    for number, label, fn in MIGRATIONS:
        if number <= version:
            continue
        log.info("Migration %s : %s", number, label)
        with engine.begin() as conn:
            fn(conn)
            conn.execute(text(f"PRAGMA user_version = {int(number)}"))
        version = number
    return version
