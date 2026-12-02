#!/usr/bin/env bash
# Installation de CyberMind pour l'utilisateur courant (sans root permanent).
#
#   ./scripts/install.sh               installation standard + démarrage automatique
#   ./scripts/install.sh --no-autostart  sans lancement à l'ouverture de session
#   ./scripts/install.sh --dev           installation modifiable (développement) + pytest
#   ./scripts/install.sh --yes           répond « oui » aux questions (hors sudo)
#
# Seule l'installation éventuelle de paquets système (python3-venv, libxcb-cursor0…)
# demande sudo, et uniquement après confirmation.
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_HOME="$DATA_HOME/cybermind"
VENV="$APP_HOME/venv"
BIN_DIR="$HOME/.local/bin"
BIN="$BIN_DIR/cybermind"
UNIT_DIR="$CONFIG_HOME/systemd/user"
APPS_DIR="$DATA_HOME/applications"
ICONS_DIR="$DATA_HOME/icons/hicolor"

AUTOSTART=1; DEV=0; ASSUME_YES=0
for arg in "$@"; do
  case "$arg" in
    --no-autostart) AUTOSTART=0 ;;
    --dev) DEV=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "Option inconnue : $arg" >&2; exit 2 ;;
  esac
done

c_info() { printf '\033[1;36m▸\033[0m %s\n' "$*"; }
c_ok()   { printf '\033[1;32m✔\033[0m %s\n' "$*"; }
c_warn() { printf '\033[1;33m!\033[0m %s\n' "$*"; }
c_err()  { printf '\033[1;31m✘\033[0m %s\n' "$*" >&2; }
confirm() {  # confirm "question" → 0 si oui
  [ "$ASSUME_YES" = 1 ] && return 0
  local r; read -r -p "$1 [o/N] " r || true
  [[ "$r" =~ ^[oOyY]$ ]]
}

printf '\n\033[1m  CyberMind — Your Personal IT Trainer\033[0m\n  THINK. UNDERSTAND. MASTER.\n\n'

# 1. Vérifications ------------------------------------------------------------
if [ "$(id -u)" -eq 0 ]; then
  c_err "N'exécute pas ce script en root : CyberMind s'installe pour ton utilisateur."
  exit 1
fi
if [ -r /etc/os-release ]; then
  . /etc/os-release
  if [ "${ID:-}" != "ubuntu" ]; then
    c_warn "Système détecté : ${PRETTY_NAME:-inconnu}. CyberMind est conçu pour Ubuntu 24.04."
    confirm "Continuer quand même ?" || exit 1
  elif [ "${VERSION_ID:-}" != "24.04" ]; then
    c_warn "Ubuntu ${VERSION_ID:-?} détecté (cible : 24.04). L'installation devrait fonctionner."
  else
    c_ok "Ubuntu 24.04 détecté"
  fi
fi
if [ "$(uname -m)" != "x86_64" ]; then
  c_warn "Architecture $(uname -m) : les paquets PySide6 sont prévus pour amd64."
fi
if ! command -v python3 >/dev/null; then
  c_err "python3 est introuvable."; exit 1
fi
PYV="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  c_err "Python $PYV trop ancien (3.10 minimum)."; exit 1
fi
c_ok "Python $PYV"

# 2. Paquets système nécessaires ----------------------------------------------
NEEDED=(python3-venv python3-pip libxcb-cursor0 libxkbcommon-x11-0 libegl1)
MISSING=()
if command -v dpkg-query >/dev/null; then
  for p in "${NEEDED[@]}"; do
    dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "install ok installed" || MISSING+=("$p")
  done
fi
if [ "${#MISSING[@]}" -gt 0 ]; then
  c_warn "Paquets système manquants : ${MISSING[*]}"
  echo "   Commande : sudo apt install ${MISSING[*]}"
  if [ "$ASSUME_YES" = 0 ] && confirm "Les installer maintenant (sudo demandera ton mot de passe) ?"; then
    sudo apt-get update && sudo apt-get install -y "${MISSING[@]}"
  else
    if ! python3 -c 'import venv, ensurepip' 2>/dev/null; then
      c_err "python3-venv est indispensable. Installe-le puis relance ce script."; exit 1
    fi
    c_warn "Poursuite sans les paquets optionnels manquants."
  fi
else
  c_ok "Dépendances système présentes"
fi

# 3. Environnement Python isolé -------------------------------------------------
mkdir -p "$APP_HOME" && chmod 700 "$APP_HOME"
if [ ! -x "$VENV/bin/python" ]; then
  c_info "Création de l'environnement virtuel ($VENV)"
  python3 -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --quiet --upgrade pip
if [ "$DEV" = 1 ]; then
  c_info "Installation en mode développement"
  "$VENV/bin/pip" install --quiet -e "$SRC_DIR[dev]"
else
  c_info "Installation de CyberMind et de ses dépendances (PySide6, SQLAlchemy, jeepney)"
  "$VENV/bin/pip" install --quiet --upgrade "$SRC_DIR"
fi
c_ok "Application installée dans $VENV"

# Documentation locale (lien « Documentation » du service)
mkdir -p "$APP_HOME/app"
cp -r "$SRC_DIR/README.md" "$SRC_DIR/docs" "$APP_HOME/app/" 2>/dev/null || true

# 4. Commande « cybermind » -----------------------------------------------------
mkdir -p "$BIN_DIR"
if [ -e "$BIN" ] || [ -L "$BIN" ]; then
  if [ "$(readlink -f "$BIN")" != "$(readlink -f "$VENV/bin/cybermind")" ]; then
    c_err "$BIN existe déjà et n'appartient pas à CyberMind : je ne l'écrase pas."
    echo "   Renomme ou supprime ce fichier puis relance l'installation."
    exit 1
  fi
fi
ln -sfn "$VENV/bin/cybermind" "$BIN"
c_ok "Commande disponible : $BIN"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) c_warn "$BIN_DIR n'est pas dans ton PATH (il le sera à la prochaine connexion sous Ubuntu)." ;; esac

# 5. Base de données -------------------------------------------------------------
c_info "Initialisation de la base de données et de la banque de questions"
"$BIN" status

# 6. Icônes et lanceur ------------------------------------------------------------
ASSETS="$("$VENV/bin/python" -c 'from cybermind.core.paths import ASSETS_DIR; print(ASSETS_DIR)')"
for s in 16 24 32 48 64 128 256 512; do
  if [ -f "$ASSETS/icons/cybermind-$s.png" ]; then
    install -Dm644 "$ASSETS/icons/cybermind-$s.png" "$ICONS_DIR/${s}x${s}/apps/cybermind.png"
  fi
done
install -Dm644 "$ASSETS/icons/cybermind.svg" "$ICONS_DIR/scalable/apps/cybermind.svg"
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$ICONS_DIR" 2>/dev/null || true
mkdir -p "$APPS_DIR"
sed "s|@BIN@|$BIN|" "$SRC_DIR/packaging/cybermind.desktop.in" > "$APPS_DIR/cybermind.desktop"
chmod 644 "$APPS_DIR/cybermind.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS_DIR" 2>/dev/null || true
c_ok "Lanceur ajouté au menu des applications"

# 7. Service utilisateur / démarrage automatique -------------------------------------
if command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
  mkdir -p "$UNIT_DIR"
  if [ -f "$UNIT_DIR/cybermind.service" ] && ! cmp -s "$SRC_DIR/packaging/cybermind.service" "$UNIT_DIR/cybermind.service"; then
    cp "$UNIT_DIR/cybermind.service" "$UNIT_DIR/cybermind.service.bak"
    c_warn "Ancien service sauvegardé : $UNIT_DIR/cybermind.service.bak"
  fi
  install -m644 "$SRC_DIR/packaging/cybermind.service" "$UNIT_DIR/cybermind.service"
  systemctl --user daemon-reload
  if [ "$AUTOSTART" = 1 ]; then
    systemctl --user enable cybermind.service >/dev/null 2>&1
    c_ok "Démarrage automatique activé (systemd --user, cible graphical-session)"
    if systemctl --user is-active --quiet graphical-session.target; then
      systemctl --user restart cybermind.service && c_ok "CyberMind est lancé en arrière-plan"
    fi
  else
    c_info "Démarrage automatique non activé (cybermind autostart on pour l'activer)"
  fi
else
  c_warn "systemd --user indisponible : utilisation de ~/.config/autostart"
  [ "$AUTOSTART" = 1 ] && "$BIN" autostart on
fi

# 8. Vérification ---------------------------------------------------------------------
c_info "Vérification"
"$BIN" --version
"$BIN" validate >/dev/null && c_ok "Banque de questions valide"
"$BIN" autostart status || true
if [ "$DEV" = 1 ]; then
  (cd "$SRC_DIR" && QT_QPA_PLATFORM=offscreen "$VENV/bin/python" -m pytest -q) || c_warn "Des tests ont échoué"
fi
printf '\n'
c_ok "Installation terminée. Lance CyberMind depuis le menu des applications ou avec : cybermind"
echo "   Données : $APP_HOME   ·   Journal : ${XDG_STATE_HOME:-$HOME/.local/state}/cybermind/cybermind.log"
