"""Emplacements XDG utilisés par CyberMind (aucun fichier système n'est touché)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PACKAGE_DIR / "data"
QUESTIONS_DIR = DATA_DIR / "questions"
LABS_DIR = DATA_DIR / "labs"
ASSETS_DIR = PACKAGE_DIR / "assets"


def _xdg(var: str, default: str) -> Path:
    value = os.environ.get(var)
    if value and os.path.isabs(value):
        return Path(value)
    return Path.home() / default


@dataclass(frozen=True)
class AppPaths:
    data: Path
    state: Path
    config: Path
    runtime: Path

    @property
    def database(self) -> Path:
        return self.data / "cybermind.db"

    @property
    def backups(self) -> Path:
        return self.data / "backups"

    @property
    def log_file(self) -> Path:
        return self.state / "cybermind.log"

    @property
    def lock_file(self) -> Path:
        return self.runtime / "cybermind-events.lock"

    def ensure(self) -> "AppPaths":
        for p in (self.data, self.state, self.config, self.runtime, self.backups):
            p.mkdir(parents=True, exist_ok=True, mode=0o700)
        return self


def default_paths() -> AppPaths:
    """Chemins par défaut. ``CYBERMIND_HOME`` permet d'isoler une instance (tests, démo)."""
    root = os.environ.get("CYBERMIND_HOME")
    if root:
        base = Path(root)
        return AppPaths(base / "data", base / "state", base / "config", base / "run")
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    run = Path(runtime) / "cybermind" if runtime else _xdg("XDG_STATE_HOME", ".local/state") / "cybermind" / "run"
    return AppPaths(
        data=_xdg("XDG_DATA_HOME", ".local/share") / "cybermind",
        state=_xdg("XDG_STATE_HOME", ".local/state") / "cybermind",
        config=_xdg("XDG_CONFIG_HOME", ".config") / "cybermind",
        runtime=run,
    )
