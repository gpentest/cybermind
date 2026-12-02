# CyberMind — Architecture technique (Phase 1)

> THINK. UNDERSTAND. MASTER.

## 1. Choix technologiques et justification

| Besoin | Choix | Pourquoi |
|---|---|---|
| Langage | **Python 3.12** (celui d'Ubuntu 24.04) | Aucun runtime supplémentaire, très lisible, écosystème riche. |
| Interface | **PySide6-Essentials** (Qt 6, LGPL) | Application native, rendu Wayland/X11, QSS pour le thème sombre, QtSvg pour le logo. La variante *Essentials* évite ~150 Mo de modules inutiles : les graphiques sont dessinés avec `QPainter` (pas besoin de QtCharts). |
| Données | **SQLite** + **SQLAlchemy 2.0 (ORM)** | Base embarquée, fichier unique, transactions ACID, requêtes paramétrées (pas d'injection SQL). |
| Migrations | **Migrateur interne versionné** (`database/migrations.py`) | Une seule base mono-utilisateur : une table `schema_version` + des étapes Python ordonnées suffisent, sans dépendance ni configuration Alembic à l'exécution. Une sauvegarde est faite automatiquement **avant** chaque migration. L'architecture reste compatible avec Alembic si le projet grandit. |
| D-Bus | **jeepney** (pur Python) | Pas de compilation, fonctionne dans un venv (contrairement à `dbus-python`), écoute dans un thread dédié. |
| Intégration session | **systemd --user** (`graphical-session.target`) + secours XDG autostart | Démarrage à l'ouverture de session, redémarrage contrôlé en cas de plantage, aucun privilège root. |
| Tests | **pytest** (+ `QT_QPA_PLATFORM=offscreen` pour l'UI) | Standard Python, tests sans affichage. |
| IA (optionnelle) | Interface `ai/provider.py` (fournisseur nul par défaut) | Le cœur fonctionne **hors-ligne et sans API payante**. Une IA future passe par un contrôle de cohérence. |

## 2. Vue d'ensemble

```
┌──────────────────────────── Processus unique « cybermind » (user) ───────────────────────────┐
│                                                                                              │
│  ubuntu/session_monitor  ──(signal Qt: locked / unlocked)──►  scheduler/events (anti-rebond)  │
│  (thread jeepney : org.gnome.ScreenSaver + logind)                     │                     │
│                                                                        ▼                     │
│  ubuntu/single_instance (QLocalServer)                      scheduler/quota (10/jour, 2/évén.)│
│                                                                        │                     │
│                                                                        ▼                     │
│  ui/ (PySide6)  ◄────────────  services/session_service  ◄──  learning/selector (adaptatif)   │
│   dashboard, session,           │        │                      learning/srs (SM-2 modifié)  │
│   correction, parcours,         │        └──► evaluation/ (QCM, numérique, rubriques)        │
│   lab, stats, historique,       ▼                                                            │
│   paramètres              database/ (SQLAlchemy ⇄ SQLite)  ◄── questions/loader (JSON validé) │
│                                  ▲                                                           │
│                        services/backup_service (API sqlite3.backup, rotation)                │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

Règle de dépendance : `ui → services → (learning, evaluation, scheduler, questions) → database → core`.
Les modules `learning`, `evaluation` et `scheduler/quota` sont **purs** (aucune dépendance Qt ni SQL) et donc testables isolément.

## 3. Arborescence

```
cybermind/
├── pyproject.toml / requirements.txt / README.md / LICENSE
├── src/cybermind/
│   ├── __main__.py, main.py        # point d'entrée + CLI (run, status, import, backup, restore…)
│   ├── core/                       # paths XDG, configuration, journalisation, horloge
│   ├── database/                   # moteur, modèles ORM, migrations, dépôt (repository)
│   ├── questions/                  # schéma, validation, import, doublons, générateurs
│   │   └── generators/subnet.py    # exercices de sous-réseaux calculés (toujours justes)
│   ├── evaluation/                 # correction : choix unique/multiple, numérique, texte, rubrique
│   ├── learning/                   # SM-2 modifié, maîtrise, niveaux, sélection adaptative
│   ├── scheduler/                  # quota quotidien, anti-doublon d'événements
│   ├── services/                   # orchestration : sessions, stats, labs, sauvegardes, réglages
│   ├── ubuntu/                     # D-Bus (verrouillage), notifications, autostart, instance unique
│   ├── ai/                         # interface pour une IA future (désactivée par défaut)
│   ├── ui/                         # thème, fenêtre principale, pages, widgets, splash, tray
│   ├── data/questions/*.json       # banque de questions vérifiées (embarquée dans le paquet)
│   ├── data/labs/*.json            # CyberMind Lab (simulations, jamais d'exécution réelle)
│   └── assets/                     # logo SVG, icônes PNG générées
├── packaging/                      # cybermind.service, cybermind.desktop, autostart
├── scripts/                        # install.sh, uninstall.sh, backup.sh, build_assets.py
├── tests/                          # pytest
└── docs/                           # documentation française
```

Les données (questions, labs, logo) sont **dans le paquet Python** pour être trouvées quelle que soit
la manière dont l'application est installée.

## 4. Emplacements sur le système (standards XDG, aucun fichier système modifié)

| Élément | Emplacement |
|---|---|
| Base de données | `~/.local/share/cybermind/cybermind.db` |
| Sauvegardes | `~/.local/share/cybermind/backups/` |
| Environnement virtuel | `~/.local/share/cybermind/venv/` |
| Journaux | `~/.local/state/cybermind/cybermind.log` (rotation) |
| Lanceur | `~/.local/bin/cybermind` |
| Service | `~/.config/systemd/user/cybermind.service` |
| Menu GNOME | `~/.local/share/applications/cybermind.desktop` |
| Icônes | `~/.local/share/icons/hicolor/<taille>/apps/cybermind.png` |

## 5. Flux d'un événement « déverrouillage »

1. GNOME émet `org.gnome.ScreenSaver.ActiveChanged(false)` (ou logind `Unlock` / `LockedHint=false`).
2. `SessionMonitor` normalise en `unlocked` **uniquement** s'il avait observé un état verrouillé (une machine à états élimine les doublons des deux sources).
3. `EventGate` applique un anti-rebond (90 s par défaut) et un verrou de fichier inter-processus.
4. `QuotaPolicy` calcule les questions accordées : `min(2, limite − déjà accordées aujourd'hui)`, sur la **date locale**.
5. L'événement et les questions réservées sont écrits dans **une seule transaction** (`BEGIN IMMEDIATE`). Une contrainte d'unicité empêche de compter deux fois un même événement.
6. Les questions réservées et non répondues restent **en attente** : elles sont reproposées au prochain événement **sans consommer de nouveau quota**.
7. Rien n'est affiché sur l'écran de verrouillage : la fenêtre apparaît seulement après le déverrouillage.

## 6. Plan de développement

| Phase | Contenu | Livrable vérifiable |
|---|---|---|
| 1 | Analyse, architecture | ce document |
| 2 | Squelette, pyproject, config, logs | `python -m cybermind --version` |
| 3 | Base de données, migrations | tests `test_database.py` |
| 4 | Banque de questions + validation + import | tests `test_bank_quality.py`, `test_database.py` |
| 5 | Moteur pédagogique (SRS, évaluation) | tests `test_srs.py`, `test_evaluation.py` |
| 6 | Niveaux et progression | tests `test_levels.py` |
| 7 | Interface graphique | captures offscreen, `test_ui_smoke.py` |
| 8 | Système quotidien 10 questions | tests `test_quota.py` |
| 9 | Intégration Ubuntu | tests `test_session_monitor.py`, service systemd |
| 10 | CyberMind Lab | tests `test_labs.py` |
| 11 | Statistiques et historique | tests `test_learning_service.py` (statistiques, historique) |
| 12 | Sécurité et tests | suite complète |
| 13 | Installation / désinstallation | `install.sh`, `uninstall.sh`, `test_scripts.py` |
| 14 | Documentation finale | `docs/` |
