#!/usr/bin/env bash
# Sauvegarde manuelle de la base CyberMind (copie cohérente via l'API de sauvegarde SQLite).
#   ./scripts/backup.sh          crée une sauvegarde dans ~/.local/share/cybermind/backups
#   ./scripts/backup.sh --list   liste les sauvegardes
set -euo pipefail
BIN="${CYBERMIND_BIN:-$HOME/.local/bin/cybermind}"
if [ ! -x "$BIN" ]; then
  echo "CyberMind n'est pas installé ($BIN introuvable)." >&2; exit 1
fi
case "${1:-}" in
  --list) exec "$BIN" backups ;;
  "") exec "$BIN" backup ;;
  *) echo "Usage : $0 [--list]" >&2; exit 2 ;;
esac
