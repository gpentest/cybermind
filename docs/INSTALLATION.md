# Installation

## Prérequis

| Élément | Requis |
|---|---|
| Système | Ubuntu 24.04 LTS amd64, session GNOME (Wayland ou X11) |
| Python | 3.10 ou plus (3.12 fourni par Ubuntu 24.04) |
| Paquets système | `python3-venv`, `python3-pip`, `libxcb-cursor0`, `libxkbcommon-x11-0`, `libegl1` |
| Espace disque | ≈ 450 Mo (dont ≈ 400 Mo pour Qt/PySide6) |
| Réseau | uniquement pendant l'installation (téléchargement des paquets Python) |

## Installation standard

```bash
cd cybermind
./scripts/install.sh
```

Étapes réalisées :

1. refus d'une exécution en root ; vérification d'Ubuntu, de l'architecture et de Python ;
2. détection des paquets système manquants : la commande `sudo apt install …` est affichée et n'est lancée
   **qu'après ta confirmation** ;
3. création de l'environnement virtuel `~/.local/share/cybermind/venv` et installation de CyberMind
   avec PySide6, SQLAlchemy et jeepney ;
4. lien `~/.local/bin/cybermind` (jamais d'écrasement d'un fichier existant qui n'appartient pas à CyberMind) ;
5. création de la base de données et chargement de la banque de questions et des labs ;
6. icônes (`~/.local/share/icons/hicolor`) et lanceur (`~/.local/share/applications/cybermind.desktop`) ;
7. service `~/.config/systemd/user/cybermind.service` activé sur `graphical-session.target`
   (un service existant différent est sauvegardé en `.bak`) ;
8. vérifications : version, validation de la banque, état du démarrage automatique.

Options :

| Option | Effet |
|---|---|
| `--no-autostart` | n'active pas le lancement à l'ouverture de session |
| `--dev` | installation modifiable (`pip install -e .[dev]`) et exécution des tests |
| `--yes` | répond « oui » aux questions (ne lance jamais `sudo` sans demande) |

## Installation manuelle (développement)

```bash
sudo apt install python3-venv python3-pip libxcb-cursor0
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cybermind            # interface
pytest -q            # tests
```

Pour isoler une instance de test (base, journaux, verrous dans un seul dossier) :

```bash
CYBERMIND_HOME=/tmp/cm-demo cybermind
```

## Mise à jour

Récupère la nouvelle version des sources puis relance `./scripts/install.sh`. Les données sont conservées ;
si le schéma de la base évolue, une sauvegarde `pre-migration` est créée automatiquement avant la migration.

## Désinstallation

```bash
./scripts/uninstall.sh           # retire l'application, CONSERVE les données
./scripts/uninstall.sh --purge   # propose aussi de supprimer les données (taper SUPPRIMER)
```

Sont retirés : service, démarrage automatique, lanceur, icônes, commande, environnement Python.
Les données (`~/.local/share/cybermind/cybermind.db`, `backups/`, journal) ne sont supprimées qu'avec
`--purge` **et** la saisie exacte de `SUPPRIMER`.
