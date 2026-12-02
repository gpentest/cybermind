"""Sauvegardes cohérentes (API ``sqlite3.backup``, compatible WAL) et restauration vérifiée."""
from __future__ import annotations

import datetime as dt
import logging
import os
import shutil
import sqlite3
from pathlib import Path

log = logging.getLogger(__name__)
PREFIX = "cybermind-"


def _integrity_ok(path: Path) -> bool:
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            con.close()
    except sqlite3.Error:
        return False


def create_backup(db_path: Path, backup_dir: Path, reason: str = "manual", now: dt.datetime | None = None) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = (now or dt.datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"{PREFIX}{stamp}-{reason}.db"
    n = 1
    while target.exists():
        target = backup_dir / f"{PREFIX}{stamp}-{reason}-{n}.db"
        n += 1
    src = sqlite3.connect(str(db_path))
    fd = os.open(target, os.O_CREAT | os.O_WRONLY, 0o600)
    os.close(fd)
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    log.info("Sauvegarde créée : %s", target)
    return target


def list_backups(backup_dir: Path) -> list[Path]:
    if not backup_dir.exists():
        return []
    return sorted(backup_dir.glob(f"{PREFIX}*.db"), reverse=True)


def rotate(backup_dir: Path, keep: int) -> list[Path]:
    removed = []
    for old in list_backups(backup_dir)[keep:]:
        old.unlink(missing_ok=True)
        removed.append(old)
    return removed


def auto_backup(db_path: Path, backup_dir: Path, keep: int, now: dt.datetime | None = None) -> Path | None:
    """Une sauvegarde automatique par jour au plus."""
    now = now or dt.datetime.now()
    if not db_path.exists():
        return None
    today = now.strftime("%Y%m%d")
    if any(p.name.startswith(f"{PREFIX}{today}") and "auto" in p.name for p in list_backups(backup_dir)):
        return None
    path = create_backup(db_path, backup_dir, "auto", now)
    rotate(backup_dir, keep)
    return path


def restore_backup(backup: Path, db_path: Path, backup_dir: Path) -> Path:
    """Restaure ``backup`` après vérification d'intégrité. L'état courant est sauvegardé avant."""
    if not _integrity_ok(backup):
        raise ValueError(f"Sauvegarde corrompue ou illisible : {backup}")
    safety = create_backup(db_path, backup_dir, "before-restore") if db_path.exists() else None
    for suffix in ("-wal", "-shm"):
        Path(str(db_path) + suffix).unlink(missing_ok=True)
    tmp = db_path.with_suffix(".restoring")
    shutil.copyfile(backup, tmp)
    os.chmod(tmp, 0o600)
    os.replace(tmp, db_path)
    log.info("Base restaurée depuis %s (état précédent : %s)", backup, safety)
    return db_path
