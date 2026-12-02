"""Initialisation de l'application (sans Qt) : chemins, journaux, base, migrations, banque."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from cybermind.core.clock import Clock, SystemClock
from cybermind.core.paths import AppPaths, default_paths
from cybermind.database import migrations
from cybermind.database.engine import Database
from cybermind.questions.loader import ImportReport, sync_builtin
from cybermind.services import backup_service
from cybermind.services.lab_service import LabService
from cybermind.services.learning_service import LearningService
from cybermind.services.settings_service import SettingsService
from cybermind.services.stats_service import StatsService

log = logging.getLogger(__name__)


@dataclass
class AppContext:
    paths: AppPaths
    db: Database
    learning: LearningService
    stats: StatsService
    labs: LabService
    settings: SettingsService
    bank_report: ImportReport

    def close(self) -> None:
        self.db.dispose()


def build_context(paths: AppPaths | None = None, clock: Clock | None = None, sync: bool = True) -> AppContext:
    paths = (paths or default_paths()).ensure()
    clock = clock or SystemClock()
    existed = paths.database.exists() and paths.database.stat().st_size > 0
    db = Database(paths.database)
    if existed and migrations.pending(db.engine):
        # Sécurité : une sauvegarde avant toute migration d'une base existante.
        backup_service.create_backup(paths.database, paths.backups, "pre-migration")
    migrations.migrate(db.engine)
    learning = LearningService(db, paths.lock_file, clock)
    learning.ensure_user()
    labs = LabService(db)
    report = ImportReport()
    if sync:
        with db.session() as s:
            report = sync_builtin(s)
        labs.sync()
        log.info("Banque de questions : %s", report.summary())
    settings = SettingsService(db)
    if settings.get("auto_backup"):
        try:
            backup_service.auto_backup(paths.database, paths.backups, settings.get("backup_keep"), clock.now())
        except Exception:  # une sauvegarde ratée ne doit pas empêcher d'apprendre
            log.exception("Sauvegarde automatique impossible")
    return AppContext(paths, db, learning, StatsService(db), labs, settings, report)
