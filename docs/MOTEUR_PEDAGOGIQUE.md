# Moteur pédagogique

Le moteur est fait de modules **purs** (sans base ni interface), testés isolément :

| Module | Rôle |
|---|---|
| `evaluation/evaluator.py` | correction de tous les formats de réponse |
| `learning/srs.py` | répétition espacée et indice de maîtrise |
| `learning/levels.py` | validation des niveaux par domaine, niveau global |
| `learning/selector.py` | choix adaptatif des questions d'un événement |
| `scheduler/quota.py` | règle quotidienne et anti-doublons |

`services/learning_service.py` les assemble avec la base de données.

## 1. Correction

| Format | Saisie | Notation |
|---|---|---|
| `single` | une proposition | 1 ou 0 |
| `multiple` | plusieurs propositions | (bonnes cochées − mauvaises cochées) / bonnes, plancher 0 ; « correct » seulement si la sélection est exacte |
| `numeric` | nombre | dernière valeur saisie (« 32 − 2 = 30 » → 30), tolérance, formes textuelles acceptées |
| `text` | commande, mot-clé | motifs (regex) sur le texte normalisé : minuscules, sans accents ; plusieurs réponses valides ; motifs « partiels » avec indice |
| `rubric` | réponse rédigée | critères pondérés ; chaque critère accepte plusieurs formulations équivalentes |

Questions ouvertes (`rubric`) :

- on ne cherche jamais une phrase exacte : chaque critère liste des synonymes et formulations ;
- la correction affiche les critères remplis et **les éléments manquants** ;
- une réponse trop courte (sous `min_words`) est pondérée × 0,85 ;
- des **pénalités** sanctionnent une pratique dangereuse (ex. « couper le réseau des automates », « scan actif »
  sur un réseau de contrôle) ;
- l'auto-évaluation : `note = auto-évaluation` si elle est plus sévère, sinon `moyenne(auto, correction)`.

Seuils : correct ≥ 0,8 (≥ 0,7 pour les rubriques), partiel ≥ 0,4, sinon incorrect.

La banque est vérifiée automatiquement (tests) : la réponse modèle de chaque question ouverte obtient
« correct » avec sa propre grille, une réponse « je ne sais pas » échoue partout, chaque mauvaise proposition
de QCM a son explication.

## 2. Répétition espacée (SM-2 modifiée)

La note (0–1) devient une qualité SM-2 (0–5) : ≥ 0,95 → 5, ≥ 0,8 → 4, ≥ 0,6 → 3, ≥ 0,4 → 2, > 0 → 1, sinon 0.
Une bonne réponse plus de 2,5 fois plus lente que le temps conseillé perd un point (connaissance fragile).

| Règle | Effet |
|---|---|
| qualité < 3 | échec : retour **le lendemain**, répétitions remises à zéro, facilité réduite |
| réussite anticipée (avant l'échéance) | enregistrée, mais **ne fait pas progresser** |
| 1re / 2e réussite | intervalles selon le niveau : 1 puis 4 j (niv. 1-2), 1 puis 3 j (3-4), 1 puis 2 j (5-6) |
| réussites suivantes | intervalle × facilité (1,3 à 2,8) |
| qualité 3 (juste mais hésitant) | croissance freinée (× 0,6) |

**Acquis** = au moins N réussites espacées (N = 2 aux niveaux 1-2, 3 aux niveaux 3-4, 4 aux niveaux 5-6),
intervalle ≥ 6 jours et dernière note ≥ 0,6. Une question difficile n'est donc **jamais** acquise après
une seule réussite.

**Indice de maîtrise** (0–1) = 0,55 × progression des réussites espacées + 0,25 × espacement atteint
+ 0,20 × dernière note, réduit de 10 % par échec après apprentissage (plancher × 0,6).

## 3. Niveaux

Un niveau L d'un domaine est **validé** quand au moins `min(4, questions disponibles)` questions de ce niveau
ont une maîtrise ≥ 0,6, **et** que tous les niveaux inférieurs sont validés. Le niveau de travail est le
suivant. Le niveau global est la moyenne, arrondie vers le bas, des niveaux validés des domaines actifs.

Conséquence : répondre juste dix fois le même jour ne valide rien ; il faut retenir dans la durée.

## 4. Sélection adaptative

Pour un événement de N questions :

1. **Révisions dues** d'abord (les plus en retard et les plus fragiles), en laissant au moins une place à une
   nouvelle question ;
2. **Nouvelles questions** au niveau de travail, en commençant par les domaines les plus faibles, sans deux
   questions du même domaine dans le même événement ;
3. **Ajustement** : si la réussite récente au niveau de travail est ≥ 80 %, une question du niveau supérieur
   est proposée avec une probabilité de 30 % ; si elle est < 40 %, on redescend d'un niveau ;
4. tirage d'un **sous-domaine** puis d'une question, pour varier les thèmes (les questions générées de calcul
   réseau ne monopolisent pas un niveau) ;
5. mode « niveau fixé » : toutes les nouvelles questions sont au niveau choisi.

Les questions déjà répondues ou réservées aujourd'hui sont exclues.

## 5. Règle quotidienne

| Paramètre | Défaut |
|---|---|
| limite quotidienne | 10 |
| questions par événement | 2 |
| anti-rebond entre deux événements acceptés | 90 s |

- `accordées = min(par_événement − en_attente, limite − déjà_accordées)` : s'il ne reste qu'une question, une
  seule est donnée ; des questions encore en attente sont reproposées au lieu d'en ajouter ;
- démarrage : clé `boot_id + uid + session`, comptée une seule fois (un redémarrage du service ne redonne rien) ;
- verrou de fichier (`fcntl`) + transaction unique : deux événements simultanés ne dépassent jamais la limite ;
- date locale ; les questions réservées un jour précédent expirent ;
- ouverture manuelle : aucune question supplémentaire.

## 6. Contenu

| Domaine | Questions rédigées | Générées |
|---|---|---|
| Linux | 46 | — |
| Réseaux | 38 | 34 (calcul de sous-réseaux, déterministes) |
| Cybersécurité | 35 | — |
| Développement | 32 | — |
| DevOps | 30 | — |
| OT/ICS | 28 | — |

Total : 243 questions validées (14 des 15 types de questions utilisés) couvrant les 36 combinaisons
domaine × niveau (au moins 3 par case), et 9 labs. L'objectif de 600 questions est poursuivi par ajouts successifs : la qualité de chaque question
(explication, erreur fréquente, sources, mauvaises réponses expliquées) prime sur le volume. Voir
[BANQUE_DE_QUESTIONS.md](BANQUE_DE_QUESTIONS.md) pour en ajouter.

## 7. IA (optionnelle)

`ai/provider.py` définit l'interface d'un fournisseur. Par défaut `NullProvider` : aucun appel réseau.
Une question générée par IA serait validée par le schéma, soumise à `coherence_check` (réponse modèle
conforme à sa grille, mauvaises réponses expliquées, sources présentes), puis enregistrée en **brouillon**
(`origin = ai`, `status = draft`) : elle n'est jamais présentée comme une vérité technique sans relecture.
