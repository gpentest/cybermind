"""Sauvegarde et restauration."""
import datetime as dt
import sqlite3

import pytest

pytest.importorskip("sqlalchemy")

from cybermind.services import backup_service  # noqa: E402


def test_backup_and_restore_roundtrip(ctx, clock):
    ctx.settings.set("user_name", "Avant")
    b = backup_service.create_backup(ctx.paths.database, ctx.paths.backups, "test", clock.now())
    assert b.exists() and (b.stat().st_mode & 0o077) == 0
    ctx.settings.set("user_name", "Après")
    ctx.db.dispose()
    backup_service.restore_backup(b, ctx.paths.database, ctx.paths.backups)
    names = [p.name for p in backup_service.list_backups(ctx.paths.backups)]
    assert any("before-restore" in n for n in names)  # l'état précédent est conservé
    from cybermind.services.settings_service import SettingsService
    assert SettingsService(ctx.db).get("user_name") == "Avant"


def test_restore_refuses_corrupted_file(ctx, tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"ceci n'est pas une base sqlite" * 100)
    with pytest.raises(Exception):
        backup_service.restore_backup(bad, ctx.paths.database, ctx.paths.backups)
    con = sqlite3.connect(ctx.paths.database)
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()


def test_rotation_keeps_n_latest(ctx):
    for i in range(5):
        backup_service.create_backup(ctx.paths.database, ctx.paths.backups, f"r{i}",
                                     dt.datetime(2026, 1, 1 + i, 12, 0))
    backup_service.rotate(ctx.paths.backups, 2)
    assert len(backup_service.list_backups(ctx.paths.backups)) == 2


def test_auto_backup_once_per_day(ctx, clock):
    first = backup_service.auto_backup(ctx.paths.database, ctx.paths.backups, 14, clock.now())
    second = backup_service.auto_backup(ctx.paths.database, ctx.paths.backups, 14, clock.now())
    assert second is None
    _ = first
