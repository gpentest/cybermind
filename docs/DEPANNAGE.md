# Dépannage

Le journal est la première source d'information :

```bash
tail -n 100 ~/.local/state/cybermind/cybermind.log
journalctl --user -u cybermind -n 100
cybermind --debug          # lancement au premier plan avec journal détaillé
```

| Symptôme | Cause probable | Solution |
|---|---|---|
| `qt.qpa.plugin: Could not load the Qt platform plugin "xcb"` | bibliothèque manquante | `sudo apt install libxcb-cursor0 libxkbcommon-x11-0` |
| `No module named venv` / `ensurepip` à l'installation | paquet absent | `sudo apt install python3-venv python3-pip` |
| la commande `cybermind` est introuvable | `~/.local/bin` pas encore dans le PATH | se déconnecter/reconnecter, ou utiliser `~/.local/bin/cybermind` |
| aucune question après un déverrouillage | anti-rebond (< 90 s), quota atteint, questions précédentes encore en attente | `cybermind status` ; voir la raison dans le journal (« anti-rebond », « quota quotidien atteint ») |
| aucune question au démarrage après un redémarrage du service | normal : un démarrage n'est compté qu'une fois par session | — |
| le verrouillage n'est pas détecté | D-Bus indisponible dans l'environnement du service | `systemctl --user show-environment | grep -E 'DBUS|WAYLAND'` ; le journal indique « Source … indisponible » |
| le service ne démarre pas | session graphique pas encore prête, ou PATH | `systemctl --user status cybermind` ; `systemctl --user restart cybermind` |
| pas d'icône dans la barre du haut | extension AppIndicator désactivée | l'activer dans « Extensions », ou ouvrir CyberMind depuis le menu |
| « CyberMind est déjà lancé » | instance unique | la fenêtre existante est réaffichée ; sinon `systemctl --user restart cybermind` |
| base corrompue | arrêt brutal pendant une écriture (rare avec WAL) | `cybermind backups` puis `cybermind restore <fichier>` |
| import refusé | champ manquant, format, doublon | le rapport liste chaque erreur ; voir `docs/BANQUE_DE_QUESTIONS.md` |

## Repartir de zéro sans perdre l'historique

```bash
systemctl --user stop cybermind
cybermind backup
mv ~/.local/share/cybermind/cybermind.db ~/cybermind-ancienne.db
systemctl --user start cybermind
```

## Signaler un problème

Joindre la version (`cybermind --version`), la sortie de `cybermind status` et les dernières lignes du journal.
Le journal ne contient ni tes réponses ni le contenu des questions.
