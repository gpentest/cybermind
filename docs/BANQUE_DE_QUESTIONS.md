# Banque de questions

## Emplacement

- Banque intégrée : `src/cybermind/data/questions/*.json` (un fichier par domaine + `complements.json`),
  synchronisée à chaque démarrage (ajouts, mises à jour, retrait des questions supprimées).
- Questions générées : `questions/generators/subnet.py` (calcul de sous-réseaux, valeurs déterministes,
  donc toujours exactes).
- Labs : `src/cybermind/data/labs/*.json`.
- Tes questions personnelles : import depuis **Paramètres → Banque de questions** ou `cybermind import fichier.json`.

## Format d'un fichier

```json
{
  "domain": "linux",
  "questions": [ { … }, { … } ]
}
```

`domain` au niveau du fichier sert de valeur par défaut ; chaque question peut préciser le sien.

## Champs d'une question

| Champ | Obligatoire | Description |
|---|---|---|
| `id` | oui | identifiant unique : minuscules, chiffres, `.`, `_`, `-` (3 à 64 caractères) ; préfixe conseillé `usr-` |
| `domain` | oui | `linux`, `network`, `security`, `dev`, `devops`, `ot` |
| `subdomain` | oui | thème (ex. « Permissions », « Modbus TCP ») |
| `level` | oui | 1 à 6 |
| `type` | oui | un des 15 types (voir ci-dessous) |
| `format` | oui | `single`, `multiple`, `numeric`, `text`, `rubric` |
| `prompt` | oui | énoncé |
| `expected` | oui | réponse attendue / réponse modèle complète |
| `explanation` | oui | explication technique (le « pourquoi ») |
| `context` | non | journal, configuration, capture… affiché en police à chasse fixe |
| `example`, `command`, `pitfall`, `followup`, `exercise` | non | exemple réel, commande, erreur fréquente, question suivante, exercice complémentaire |
| `time` | non | temps conseillé en secondes (défaut : 60 / 120 / 300 selon le niveau) |
| `skills`, `sources` | non | listes de textes |

Selon le format :

| Format | Champs |
|---|---|
| `single` | `choices` : liste de `{"text", "correct", "why"}`, **exactement une** bonne réponse |
| `multiple` | `choices`, au moins une bonne réponse |
| `numeric` | `accept` : liste de nombres ; `tolerance` ; `accept_text` (formes écrites acceptées) |
| `text` | `accept` : motifs regex sur le texte normalisé (minuscules, sans accents) ; `partial` : `[{"pattern", "hint"}]` |
| `rubric` | `rubric` : ≥ 2 critères `{"label", "weight", "any": [motifs]}` ; `min_words` ; `penalties` : `[{"pattern", "malus", "hint"}]` |

Types : `single_choice`, `multiple_choice`, `open`, `technical`, `reasoning`, `command_analysis`,
`script_analysis`, `config_reading`, `network_calc`, `diagnostic`, `case_study`, `simulation`, `comparison`,
`practical`, `error_identification`.

## Exemple

```json
{
  "id": "usr-lin-001", "domain": "linux", "subdomain": "Processus", "level": 2,
  "type": "command_analysis", "format": "text",
  "prompt": "Quelle commande affiche en continu les processus triés par utilisation CPU ?",
  "accept": ["^(h)?top$", "^top -o %cpu$"],
  "expected": "top (ou htop)",
  "explanation": "top rafraîchit la liste des processus ; le tri par défaut est le %CPU.",
  "pitfall": "ps aux n'est qu'un instantané.",
  "skills": ["Processus"], "sources": ["man 1 top"]
}
```

## Contrôles à l'import

- validation stricte de chaque champ (types, bornes, regex compilables, une seule bonne réponse en `single`) ;
- taille de fichier limitée à 5 Mo, textes limités à 8 000 caractères ;
- **doublons** détectés par empreinte du contenu (énoncé + contexte + choix normalisés) : ignorés et signalés ;
- les identifiants de la banque intégrée sont protégés : un import ne peut pas les modifier ;
- les erreurs sont listées question par question ; les questions valides sont importées.

## Règles de qualité (vérifiées par les tests pour la banque intégrée)

1. chaque mauvaise proposition d'un QCM explique **pourquoi** elle est fausse ;
2. la réponse modèle d'une question ouverte obtient « correct » avec sa propre grille ;
3. « je ne sais pas » n'obtient jamais de points ;
4. explication, erreur fréquente et sources renseignées ;
5. chaque combinaison domaine × niveau contient au moins 3 questions.

Commande de contrôle : `cybermind validate`.
