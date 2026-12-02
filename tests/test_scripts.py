"""Scripts shell : syntaxe, refus du root, désinstallation qui préserve les données."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ["install.sh", "uninstall.sh", "backup.sh"]


@pytest.mark.parametrize("name", SCRIPTS)
def test_bash_syntax(name):
    subprocess.run(["bash", "-n", str(ROOT / "scripts" / name)], check=True)


def _fake_home(tmp_path):
    home = tmp_path / "home"
    data = home / ".local/share/cybermind"
    (data / "venv/bin").mkdir(parents=True)
    (data / "venv/bin/cybermind").write_text("#!/bin/sh\n")
    (data / "backups").mkdir()
    (data / "cybermind.db").write_bytes(b"progression")
    (data / "backups/cybermind-x.db").write_bytes(b"sauvegarde")
    (home / ".local/bin").mkdir(parents=True)
    (home / ".local/bin/cybermind").symlink_to(data / "venv/bin/cybermind")
    unit = home / ".config/systemd/user/cybermind.service"
    unit.parent.mkdir(parents=True)
    unit.write_text("[Unit]\n")
    apps = home / ".local/share/applications"
    apps.mkdir(parents=True)
    (apps / "cybermind.desktop").write_text("[Desktop Entry]\n")
    # Faux systemctl/pkill : le test ne touche jamais au vrai service de l'utilisateur.
    stub = tmp_path / "stub"
    stub.mkdir()
    for tool in ("systemctl", "pkill", "update-desktop-database"):
        (stub / tool).write_text("#!/bin/sh\nexit 1\n")
        (stub / tool).chmod(0o755)
    env = {"HOME": str(home), "PATH": f"{stub}:/usr/bin:/bin", "LANG": "C.UTF-8"}
    return home, data, env


@pytest.mark.skipif(os.geteuid() == 0, reason="les scripts refusent root")
def test_uninstall_keeps_personal_data(tmp_path):
    home, data, env = _fake_home(tmp_path)
    subprocess.run(["bash", str(ROOT / "scripts/uninstall.sh")], env=env, check=True, capture_output=True,
                   input="", text=True)
    assert (data / "cybermind.db").read_bytes() == b"progression"
    assert (data / "backups/cybermind-x.db").exists()
    assert not (data / "venv").exists()
    assert not (home / ".local/bin/cybermind").exists()
    assert not (home / ".config/systemd/user/cybermind.service").exists()
    assert not (home / ".local/share/applications/cybermind.desktop").exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="les scripts refusent root")
def test_purge_requires_typed_confirmation(tmp_path):
    _home, data, env = _fake_home(tmp_path)
    subprocess.run(["bash", str(ROOT / "scripts/uninstall.sh"), "--purge"], env=env, check=True,
                   capture_output=True, input="oui\n", text=True)
    assert (data / "cybermind.db").exists()  # « oui » ne suffit pas
    subprocess.run(["bash", str(ROOT / "scripts/uninstall.sh"), "--purge"], env=env, check=True,
                   capture_output=True, input="SUPPRIMER\n", text=True)
    assert not data.exists()


def test_uninstall_never_removes_foreign_binary(tmp_path):
    home, _data, env = _fake_home(tmp_path)
    link = home / ".local/bin/cybermind"
    link.unlink()
    link.write_text("#!/bin/sh\necho autre programme\n")
    subprocess.run(["bash", str(ROOT / "scripts/uninstall.sh")], env=env, check=True, capture_output=True,
                   input="", text=True)
    assert link.exists()


def test_service_unit_is_user_level_and_hardened():
    unit = (ROOT / "packaging/cybermind.service").read_text()
    assert "graphical-session.target" in unit and "User=" not in unit
    assert "NoNewPrivileges=yes" in unit and "--background" in unit
