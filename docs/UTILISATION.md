# Guide d'utilisation

## Le rythme quotidien

| Moment | Questions |
|---|---|
| Ouverture de session (démarrage) | 2 |
| Chaque déverrouillage | 2 |
| Maximum par jour | 10 |

- S'il ne reste qu'**une** question dans le quota, une seule est proposée.
- Les questions non répondues sont **reproposées** au déverrouillage suivant au lieu de s'empiler.
- Le lendemain, le compteur repart à zéro (date locale) ; les questions de la veille non traitées expirent.
- Deux événements trop rapprochés (par défaut moins de 90 s) ne comptent qu'une fois ; un redémarrage de
  l'application dans la même session ne redonne pas de questions.
- Ouvrir manuellement CyberMind ne consomme jamais de quota.
- Les questions ne s'affichent **jamais** sur l'écran de verrouillage : la fenêtre s'ouvre après le déverrouillage.

Ces valeurs se règlent dans **Paramètres → Rythme d'apprentissage**.

## Les écrans

**Tableau de bord** : questions du jour, niveau global, série de jours actifs, taux de réussite, révisions
dues, progression des six domaines, points forts et axes de progrès, prochaines révisions.

**Session** : l'énoncé, le contexte technique (journal, configuration, capture), la saisie de la réponse, puis
la correction : verdict (correct / partiellement correct / incorrect), réponse attendue, critères remplis ou
manquants, analyse de chaque proposition, explication technique, exemple réel, commande, erreur fréquente,
exercice complémentaire et question pour aller plus loin. Les propositions des QCM sont mélangées à chaque
affichage. Pour les questions ouvertes, une auto-évaluation après lecture de la correction ajuste la note :
si tu t'estimes plus sévèrement que la correction automatique, ta note est retenue ; si tu t'estimes plus
favorablement, seule la **moyenne** des deux est retenue (les formulations valides non reconnues sont ainsi
prises en compte sans permettre de s'attribuer 100 %).

Le bouton « Je ne sais pas » montre directement la correction : la question reviendra dès le lendemain.

**Parcours** : pour chaque domaine, les six niveaux, leur objectif, l'état (validé / en cours / à venir) et
la condition de validation (nombre de questions maîtrisées).

**Lab** : scénarios pratiques (service en panne, permissions, plan d'adressage, DNS, scan Nmap de
laboratoire, investigation de journaux web, API REST, Docker, Modbus en station de déminéralisation).
Le terminal est **simulé** : il reconnaît des commandes prévues par le scénario et renvoie une sortie
enregistrée ; tape `aide` pour la liste. Les étapes sont corrigées comme les questions.

**Statistiques** : activité sur 30 jours, score moyen, temps moyen, maîtrise par domaine, score par niveau,
compétences acquises et à renforcer, succès.

**Historique** : toutes tes réponses, filtrables par domaine, résultat ou texte, avec la correction complète.

**Paramètres** : rythme, domaines actifs, mode adaptatif ou niveau fixé, prénom, thème, notifications,
démarrage automatique, sauvegardes (création, restauration), import de questions.

## Raccourcis

`Ctrl+1` … `Ctrl+7` : pages ; `Entrée` dans un champ de réponse courte : valider ; `↑`/`↓` dans le terminal
du Lab : historique des commandes.

## Zone de notification

Fermer la fenêtre la masque ; CyberMind continue d'écouter les déverrouillages. Clic sur l'icône : ouvrir ;
menu : « Mes questions », « Quitter ». Sous Ubuntu, l'icône apparaît grâce à l'extension AppIndicator,
activée par défaut. Sans zone de notification, relance simplement CyberMind depuis le menu : l'instance
existante se réaffiche (une seule instance à la fois).

## Ligne de commande

```bash
cybermind status                 # quota du jour
cybermind event unlock           # simuler un déverrouillage (test)
cybermind import mes_questions.json
cybermind backup                 # sauvegarde immédiate
cybermind backups                # lister
cybermind restore <fichier>      # restaurer (sauvegarde de sécurité préalable)
cybermind autostart on|off|status
cybermind --debug                # journal détaillé
```
