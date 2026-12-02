"""Moteur du CyberMind Lab (module pur) : validation des labs et terminal simulé.

Aucune commande n'est jamais exécutée sur le système réel : le terminal
compare la saisie à des motifs et renvoie une sortie pré-enregistrée.
"""
from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from cybermind.core.catalog import DOMAINS
from cybermind.core.paths import LABS_DIR


class LabError(ValueError):
    pass


def validate_lab(lab: dict) -> dict:
    for key in ("id", "domain", "title", "level", "summary", "scenario", "steps"):
        if key not in lab:
            raise LabError(f"lab {lab.get('id', '?')}: champ manquant {key}")
    if lab["domain"] not in DOMAINS or not 1 <= int(lab["level"]) <= 6:
        raise LabError(f"lab {lab['id']}: domaine ou niveau invalide")
    if not lab["steps"]:
        raise LabError(f"lab {lab['id']}: aucune étape")
    for cmd in lab.get("commands", []):
        re.compile(cmd["match"])
        if "output" not in cmd:
            raise LabError(f"lab {lab['id']}: commande sans sortie")
    for step in lab["steps"]:
        if step.get("format") not in ("single", "multiple", "text", "numeric", "rubric"):
            raise LabError(f"lab {lab['id']}: format d'étape invalide")
        if "prompt" not in step or "explanation" not in step:
            raise LabError(f"lab {lab['id']}: étape incomplète")
    return lab


@dataclass
class TerminalReply:
    output: str
    known: bool


class SimulatedTerminal:
    """Terminal factice : correspondance de motifs → sortie enregistrée. Jamais de ``subprocess``."""

    def __init__(self, lab: dict) -> None:
        self.commands = lab.get("commands", [])
        self.prompt = lab.get("prompt", "student@lab:~$")
        self.history: list[str] = []

    def run(self, line: str) -> TerminalReply:
        line = line.strip()
        if not line:
            return TerminalReply("", True)
        self.history.append(line)
        if line in ("help", "aide"):
            names = sorted({c.get("hint", c["match"]) for c in self.commands})
            return TerminalReply("Commandes disponibles dans ce lab :\n  " + "\n  ".join(names), True)
        if line == "clear":
            return TerminalReply("\x0c", True)
        try:
            norm = " ".join(shlex.split(line))
        except ValueError:
            norm = line
        for cmd in self.commands:
            if re.fullmatch(cmd["match"], norm) or re.fullmatch(cmd["match"], line):
                return TerminalReply(cmd["output"], True)
        prog = norm.split(" ")[0] if norm else ""
        return TerminalReply(f"{prog}: commande non simulée dans ce lab (tape « aide »)", False)


def load_labs(directory: Path = LABS_DIR) -> list[dict]:
    labs: list[dict] = []
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for lab in data if isinstance(data, list) else data.get("labs", []):
            labs.append(validate_lab(lab))
    return labs
