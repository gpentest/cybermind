# Base de données

SQLite (fichier unique, local) via SQLAlchemy 2.0.

- Fichier : `~/.local/share/cybermind/cybermind.db`, droits **600** (dossier 700).
- Pragmas : `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=15000`, `synchronous=NORMAL`.
- Toutes les requêtes passent par l'ORM ou des expressions liées : aucune concaténation SQL
  (la recherche de l'historique utilise un paramètre lié).

## Tables

| Table | Contenu |
|---|---|
| `users` | utilisateur local (un seul) |
| `categories` | les 6 domaines |
| `subcategories` | thèmes par domaine |
| `questions` | énoncé, format, réponse attendue, explication, exemple, commande, piège, suite, exercice, temps, compétences, sources, spécification de correction (JSON), empreinte, origine (`builtin`, `generated`, `user`, `ai`), statut (`active`, `draft`, `retired`) |
| `answers` | propositions des QCM (texte, bonne/mauvaise, pourquoi) |
| `session_events` | événements démarrage/déverrouillage/manuel : accepté ou non, raison, questions accordées, clé anti-doublon unique |
| `sessions` | série de questions ouverte par un événement |
| `session_items` | questions d'une série : `pending`, `answered`, `expired` |
| `attempts` | réponses : contenu, note automatique, auto-évaluation, note retenue, verdict, qualité SM-2, durée, détails |
| `learning_progress` | agrégats par domaine et niveau |
| `review_schedule` | état de répétition espacée par question (facilité, répétitions, intervalle, échecs, échéance) |
| `achievements` | succès débloqués |
| `settings` | paramètres (clé → valeur JSON validée) |
| `daily_limits` | compteur quotidien : limite, accordées, répondues, événements (unique par jour) |
| `labs`, `lab_results` | scénarios du Lab et résultats |

## Migrations

`database/migrations.py` : liste ordonnée `(version, description, fonction)`, version courante dans
`PRAGMA user_version`. Au démarrage, si la base existe et qu'une migration est en attente, une sauvegarde
`pre-migration` est créée **avant** toute modification. Pour faire évoluer le schéma : ajouter une étape
`(2, "description", fonction)` ; ne jamais modifier une étape déjà publiée.

## Sauvegardes

| Opération | Comportement |
|---|---|
| automatique | une fois par jour au démarrage (paramètre `auto_backup`), rotation sur `backup_keep` fichiers (14) |
| manuelle | Paramètres, `cybermind backup` ou `scripts/backup.sh` |
| méthode | API de sauvegarde SQLite (copie cohérente même pendant l'utilisation), fichiers en 600 |
| restauration | contrôle d'intégrité du fichier choisi → sauvegarde `before-restore` de l'état actuel → remplacement atomique → redémarrage |

Emplacement : `~/.local/share/cybermind/backups/cybermind-AAAAMMJJ-HHMMSS-raison.db`.
