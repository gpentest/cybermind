"""Identification de la session courante (clé anti-doublon du démarrage)."""
from __future__ import annotations

import os
from pathlib import Path


def boot_id() -> str:
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return "unknown-boot"


def startup_key() -> str:
    """Un seul événement « startup » par démarrage de la machine et par session graphique.

    Un redémarrage du service (plantage, mise à jour) dans la même session ne
    redéclenche pas de questions.
    """
    session = os.environ.get("XDG_SESSION_ID") or os.environ.get("CYBERMIND_SESSION") or _graphical_session_hint()
    return f"startup:{boot_id()}:{os.getuid()}:{session}"


def _graphical_session_hint() -> str:
    # Sous systemd --user, XDG_SESSION_ID n'est pas défini : on utilise l'instant
    # de démarrage du gestionnaire de session, stable pendant toute la session.
    for var in ("GNOME_SETUP_DISPLAY", "WAYLAND_DISPLAY", "DISPLAY"):
        if os.environ.get(var):
            runtime = os.environ.get("XDG_RUNTIME_DIR", "")
            sock = Path(runtime) / os.environ.get("WAYLAND_DISPLAY", "") if var == "WAYLAND_DISPLAY" else None
            if sock and sock.exists():
                return f"{var}@{int(sock.stat().st_mtime)}"
            return f"{var}={os.environ[var]}"
    return "nosession"
