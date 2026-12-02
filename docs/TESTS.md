# Tests

```bash
. ~/.local/share/cybermind/venv/bin/activate   # ou ton environnement de développement
cd cybermind
QT_QPA_PLATFORM=offscreen pytest -q
```

Les tests n'utilisent jamais tes vraies données : chaque test crée une instance isolée dans un dossier
temporaire, avec une horloge contrôlée (`FixedClock`). Les tests de scripts remplacent `systemctl` et `pkill`
par des programmes factices : ils ne touchent jamais au service réellement installé.

| Fichier | Vérifie |
|---|---|
| `test_evaluation.py` | correction de tous les formats, normalisation, regex invalides, pénalités, auto-évaluation |
| `test_srs.py` | intervalles, échec → lendemain, réussite anticipée sans progression, « acquis » exigeant |
| `test_levels.py` | validation des niveaux par maîtrise, ordre obligatoire, niveau global |
| `test_selector.py` | révisions prioritaires, place pour la nouveauté, domaines variés, ajustement de niveau, niveau fixé |
| `test_quota_rules.py` | règle de quota pure : 2 par événement, dernière question unique, anti-rebond |
| `test_lock_state.py` | machine à états du verrouillage |
| `test_session_monitor.py` | sources multiples → une seule transition ; clé de démarrage ; démarrage automatique (repli XDG) |
| `test_bank_quality.py` | banque : identifiants et contenus uniques, couverture domaine × niveau, réponses modèles acceptées, mauvaises réponses expliquées, « je ne sais pas » toujours refusé |
| `test_labs.py` | labs des 6 domaines, chaque commande prévue reconnue, commande inconnue jamais exécutée, aucun import de `subprocess`/`os` dans le moteur |
| `test_database.py` | migrations, droits 600, chargement et synchronisation idempotente, import validé, doublons, protection de la banque intégrée |
| `test_quota.py` | **règle des 10 questions** de bout en bout : démarrage dédoublonné, 10 exactement, dernière question unique, anti-rebond, questions en attente reproposées, ouverture manuelle, changement de jour, événements simultanés |
| `test_learning_service.py` | correction et planification, échec → lendemain, double réponse refusée, niveaux initiaux, auto-évaluation bornée, domaines actifs, statistiques, recherche paramétrée |
| `test_backup.py` | sauvegarde/restauration, sauvegarde de sécurité, refus d'un fichier corrompu, rotation, sauvegarde quotidienne unique |
| `test_ui_smoke.py` | interface hors écran : toutes les pages, une série complète, un lab complet, mélange des propositions |
| `test_scripts.py` | syntaxe bash, désinstallation qui conserve les données, purge exigeant « SUPPRIMER », binaire étranger préservé, service utilisateur durci |

Sans PySide6/SQLAlchemy installés, les tests correspondants sont ignorés (`importorskip`) ; les modules purs
restent testables.

## Vérifications manuelles

1. `cybermind event startup` deux fois de suite : la seconde est refusée (« démarrage déjà compté »).
2. Verrouiller (`Super+L`), attendre, déverrouiller : la fenêtre s'ouvre sur 2 questions après ~1,5 s.
3. Verrouiller/déverrouiller rapidement : pas de nouvelle série avant 90 s.
4. `journalctl --user -u cybermind -f` et `~/.local/state/cybermind/cybermind.log` pour suivre les événements.
