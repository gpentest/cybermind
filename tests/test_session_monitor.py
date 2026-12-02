"""Moniteur de session : plusieurs sources de signaux → une seule transition par changement réel."""
from cybermind.ubuntu.session_monitor import SessionMonitor


def test_duplicate_signals_produce_single_unlock():
    seen = []
    m = SessionMonitor(seen.append)
    m.report(False, "startup-state")
    m.report(True, "gnome")
    m.report(True, "logind")       # même verrouillage signalé par une 2e source
    m.report(False, "gnome")
    m.report(False, "logind-hint")  # même déverrouillage signalé deux fois
    assert seen == ["locked", "unlocked"]


def test_unlock_without_prior_lock_is_ignored():
    seen = []
    m = SessionMonitor(seen.append)
    m.report(False, "gnome")
    m.report(False, "logind")
    assert seen == []


def test_startup_key_is_stable_and_scoped():
    import os
    from cybermind.ubuntu.session_info import startup_key
    k1, k2 = startup_key(), startup_key()
    assert k1 == k2 and f":{os.getuid()}:" in k1


def test_autostart_paths_are_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from cybermind.ubuntu import autostart
    assert str(autostart.unit_path()).startswith(str(tmp_path))
    assert str(autostart.autostart_desktop_path()).startswith(str(tmp_path))
    assert not autostart.has_systemd_user()  # aucune unité installée dans ce dossier
    autostart.set_enabled(True)               # repli XDG autostart
    assert autostart.is_enabled()
    text = autostart.autostart_desktop_path().read_text()
    assert "Exec=cybermind --background" in text
    autostart.set_enabled(False)
    assert not autostart.is_enabled()
