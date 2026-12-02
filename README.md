<p align="center">
  <img src="src/cybermind/assets/logos/cybermind-logo.svg" alt="CyberMind" width="520">
</p>

<p align="center"><b>THINK. UNDERSTAND. MASTER.</b></p>

# CyberMind — Your Personal IT Trainer

CyberMind est une application de bureau native pour **Ubuntu 24.04 (GNOME)** qui t'entraîne chaque jour
en informatique, sans effort d'organisation :

- **2 questions à l'ouverture de session**, puis **2 à chaque déverrouillage**, jusqu'à **10 par jour** ;
- **6 domaines** : Linux, Réseaux, Cybersécurité/Pentest, Développement web, DevOps, Cybersécurité industrielle OT/ICS ;
- **6 niveaux** : Débutant → Initié → Intermédiaire → Avancé → Expert → Professionnel (missions réelles) ;
- **15 types de questions** (QCM, calcul réseau, analyse de commande, lecture de configuration, diagnostic,
  étude de cas, simulation professionnelle…) ;
- **correction détaillée** : verdict, réponse attendue, pourquoi, analyse de chaque proposition, exemple réel,
  commande, erreur fréquente, question pour aller plus loin ;
- **répétition espacée** (variante SM-2) et **progression adaptative** : un niveau se valide par la maîtrise
  démontrée dans le temps, pas par le nombre de bonnes réponses ;
- **CyberMind Lab** : scénarios pratiques avec un terminal **simulé** (aucune commande réelle n'est exécutée) ;
- **100 % local et hors ligne** : aucune donnée n'est transmise, aucun compte, aucune API payante.

## Installation rapide

```bash
cd cybermind
./scripts/install.sh
```

Le script vérifie Ubuntu et Python, propose d'installer les paquets système manquants (avec ta confirmation),
crée un environnement Python isolé, initialise la base, ajoute le lanceur et active le démarrage automatique
(service `systemd --user`). Aucun privilège root permanent n'est utilisé.

Détails : [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Utilisation

- Lance **CyberMind** depuis le menu des applications, ou `cybermind`.
- À chaque déverrouillage, la fenêtre s'ouvre sur tes nouvelles questions (jamais sur l'écran de verrouillage).
- Fermer la fenêtre ne quitte pas l'application : elle reste disponible dans la zone de notification.

Commandes utiles :

```bash
cybermind status            # quota du jour, état de la banque
cybermind validate          # contrôle de la banque de questions
cybermind import fichier.json
cybermind backup | backups | restore FICHIER
cybermind autostart on|off|status
```

Guide complet : [docs/UTILISATION.md](docs/UTILISATION.md).

## Documentation

| Document | Contenu |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | choix techniques, composants, plan de développement |
| [INSTALLATION](docs/INSTALLATION.md) | prérequis, installation, mise à jour, désinstallation |
| [UTILISATION](docs/UTILISATION.md) | écrans, rythme quotidien, Lab, paramètres |
| [BASE_DE_DONNEES](docs/BASE_DE_DONNEES.md) | schéma, migrations, sauvegardes |
| [MOTEUR_PEDAGOGIQUE](docs/MOTEUR_PEDAGOGIQUE.md) | correction, répétition espacée, niveaux, sélection adaptative |
| [BANQUE_DE_QUESTIONS](docs/BANQUE_DE_QUESTIONS.md) | format des questions, import, qualité |
| [INTEGRATION_UBUNTU](docs/INTEGRATION_UBUNTU.md) | systemd, D-Bus, verrouillage, notifications |
| [TESTS](docs/TESTS.md) | stratégie et exécution des tests |
| [DEPANNAGE](docs/DEPANNAGE.md) | problèmes fréquents et solutions |

## Sécurité et vie privée

- données stockées dans `~/.local/share/cybermind` (droits 700/600), journal dans `~/.local/state/cybermind` ;
- aucune question ni information personnelle sur l'écran de verrouillage ; notifications génériques ;
- aucune commande exécutée par les labs ; requêtes SQL paramétrées ; imports validés ;
- la désinstallation conserve tes données, sauf demande explicite confirmée.

Les exercices offensifs évoqués dans les questions ne doivent être pratiqués que dans des environnements
dont tu as l'autorisation (laboratoire personnel, plateforme d'entraînement, mission contractuelle).

## Licence

MIT — voir [LICENSE](LICENSE).
