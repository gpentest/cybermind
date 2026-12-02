"""Démarrage automatique : service systemd --user (préféré) ou fichier XDG autostart (secours)."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

SERVICE = "cybermind.service"


def _config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def unit_path() -> Path:
    return _config_home() / "systemd" / "user" / SERVICE


def autostart_desktop_path() -> Path:
    return _config_home() / "autostart" / "cybermind.desktop"


def _systemctl(*args: str) -> subprocess.CompletedProcess:
    # Arguments fixes, pas de shell : aucune injection possible.
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=15)


def has_systemd_user() -> bool:
    return shutil.which("systemctl") is not None and unit_path().exists()


def set_enabled(enabled: bool) -> None:
    if has_systemd_user():
        _systemctl("enable" if enabled else "disable", SERVICE)
        return
    desktop = autostart_desktop_path()
    if enabled:
        desktop.parent.mkdir(parents=True, exist_ok=True)
        desktop.write_text(
            "[Desktop Entry]\nType=Application\nName=CyberMind\nComment=Your Personal IT Trainer\n"
            "Exec=cybermind --background\nIcon=cybermind\nX-GNOME-Autostart-enabled=true\nNoDisplay=true\n",
            encoding="utf-8")
    else:
        desktop.unlink(missing_ok=True)


def is_enabled() -> bool:
    if has_systemd_user():
        return _systemctl("is-enabled", SERVICE).stdout.strip() == "enabled"
    return autostart_desktop_path().exists()


def status() -> str:
    mode = "systemd --user" if has_systemd_user() else "XDG autostart"
    return f"Démarrage automatique : {'activé' if is_enabled() else 'désactivé'} ({mode})"
