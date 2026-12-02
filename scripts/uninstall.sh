#!/usr/bin/env bash
# Désinstallation propre de CyberMind.
#
# Par défaut, tes données d'apprentissage (base, sauvegardes, journal) sont
# CONSERVÉES. Elles ne sont supprimées qu'avec --purge ET une confirmation
# explicite (taper SUPPRIMER) : aucune suppression silencieuse n'est possible.
#
#   ./scripts/uninstall.sh            retire l'application, garde les données
#   ./scripts/uninstall.sh --purge    propose aussi de supprimer les données
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
APP_HOME="$DATA_HOME/cybermind"
VENV="$APP_HOME/venv"
BIN="$HOME/.local/bin/cybermind"
UNIT="$CONFIG_HOME/systemd/user/cybermind.service"

PURGE=0
for arg in "$@"; do
  case "$arg" in
    --purge) PURGE=1 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "Option inconnue : $arg" >&2; exit 2 ;;
  esac
done
if [ "$(id -u)" -eq 0 ]; then
  echo "N'exécute pas ce script en root." >&2; exit 1
fi

say() { printf '\033[1;36m▸\033[0m %s\n' "$*"; }

# 1. Arrêt et retrait du service
if command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
  systemctl --user disable --now cybermind.service >/dev/null 2>&1 || true
fi
if [ -f "$UNIT" ]; then
  rm -f "$UNIT" "$UNIT.bak"
  command -v systemctl >/dev/null && systemctl --user daemon-reload >/dev/null 2>&1 || true
  say "Service utilisateur retiré"
fi
rm -f "$CONFIG_HOME/autostart/cybermind.desktop"
# Arrêt d'une instance lancée hors systemd (processus de l'utilisateur uniquement)
pkill -u "$(id -u)" -f "$VENV/bin/cybermind" >/dev/null 2>&1 || true

# 2. Lanceur, icônes, commande
rm -f "$DATA_HOME/applications/cybermind.desktop"
find "$DATA_HOME/icons/hicolor" -path '*/apps/cybermind.*' -delete 2>/dev/null || true
command -v update-desktop-database >/dev/null && update-desktop-database -q "$DATA_HOME/applications" 2>/dev/null || true
if [ -L "$BIN" ] && [ "$(readlink "$BIN")" = "$VENV/bin/cybermind" ]; then
  rm -f "$BIN"
elif [ -e "$BIN" ]; then
  echo "  $BIN n'appartient pas à CyberMind : laissé en place."
fi
say "Lanceur, icônes et commande retirés"

# 3. Application (environnement Python) — jamais les données
rm -rf "$VENV" "$APP_HOME/app"
say "Application retirée"

# 4. Données personnelles : uniquement sur demande explicite
if [ "$PURGE" = 1 ]; then
  echo
  echo "Données concernées :"
  echo "  $APP_HOME   (progression, historique, sauvegardes)"
  echo "  $STATE_HOME/cybermind   (journal)"
  read -r -p "Pour supprimer DÉFINITIVEMENT ces données, tape SUPPRIMER : " answer || answer=""
  if [ "$answer" = "SUPPRIMER" ]; then
    rm -rf "$APP_HOME" "$STATE_HOME/cybermind"
    say "Données supprimées"
  else
    say "Suppression annulée : données conservées"
  fi
fi
if [ -d "$APP_HOME" ]; then
  echo
  echo "Tes données sont conservées dans $APP_HOME"
  echo "(une réinstallation les retrouvera ; pour les effacer : $0 --purge)."
fi
say "Désinstallation terminée"
