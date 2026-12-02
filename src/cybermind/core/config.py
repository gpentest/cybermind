"""Paramètres de l'application : valeurs par défaut, types et validation.

Les valeurs sont stockées dans la table ``settings`` (clé/valeur JSON).
Toute valeur lue est validée : une valeur corrompue retombe sur la valeur par défaut.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

DOMAINS = ("linux", "network", "security", "dev", "devops", "ot")


@dataclass(frozen=True)
class SettingSpec:
    key: str
    default: Any
    validate: Callable[[Any], bool]
    label: str


def _int_range(lo: int, hi: int) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _bool(v: Any) -> bool:
    return isinstance(v, bool)


def _domains(v: Any) -> bool:
    return isinstance(v, list) and len(v) >= 1 and all(d in DOMAINS for d in v) and len(set(v)) == len(v)


def _choice(*opts: str) -> Callable[[Any], bool]:
    return lambda v: v in opts


SPECS: dict[str, SettingSpec] = {s.key: s for s in [
    SettingSpec("daily_limit", 10, _int_range(1, 30), "Limite quotidienne de questions"),
    SettingSpec("questions_per_event", 2, _int_range(1, 5), "Questions par événement"),
    SettingSpec("event_debounce_seconds", 90, _int_range(0, 3600), "Anti-rebond des événements (s)"),
    SettingSpec("autostart", True, _bool, "Lancement automatique"),
    SettingSpec("notifications", True, _bool, "Notifications"),
    SettingSpec("sound", False, _bool, "Son"),
    SettingSpec("theme", "dark", _choice("dark", "midnight"), "Thème"),
    SettingSpec("active_domains", list(DOMAINS), _domains, "Domaines actifs"),
    SettingSpec("difficulty_mode", "adaptive", _choice("adaptive", "fixed"), "Mode de difficulté"),
    SettingSpec("start_level", 1, _int_range(1, 6), "Niveau de départ / niveau fixé"),
    SettingSpec("auto_backup", True, _bool, "Sauvegarde automatique quotidienne"),
    SettingSpec("backup_keep", 14, _int_range(1, 365), "Nombre de sauvegardes conservées"),
    SettingSpec("user_name", "", lambda v: isinstance(v, str) and len(v) <= 40, "Prénom affiché"),
    SettingSpec("ai_enabled", False, _bool, "IA externe (désactivée par défaut)"),
]}


def validate_setting(key: str, value: Any) -> Any:
    """Retourne la valeur si elle est valide, sinon lève ``ValueError``."""
    spec = SPECS.get(key)
    if spec is None:
        raise ValueError(f"Paramètre inconnu : {key}")
    if not spec.validate(value):
        raise ValueError(f"Valeur invalide pour {key} : {value!r}")
    return value


def default_settings() -> dict[str, Any]:
    return {k: (list(s.default) if isinstance(s.default, list) else s.default) for k, s in SPECS.items()}
