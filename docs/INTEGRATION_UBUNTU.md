# Intégration Ubuntu 24.04 / GNOME

## Démarrage automatique

Méthode principale : service utilisateur `~/.config/systemd/user/cybermind.service`.

```ini
[Unit]
PartOf=graphical-session.target
After=graphical-session.target
Requisite=graphical-session.target
[Service]
ExecStart=%h/.local/bin/cybermind --background
Restart=on-failure
RestartForceExitStatus=75
NoNewPrivileges=yes
[Install]
WantedBy=graphical-session.target
```

- démarre avec la session graphique, s'arrête avec elle, redémarre en cas de plantage ;
- aucun privilège : service de l'utilisateur, aucun fichier système modifié ;
- code de sortie 75 = redémarrage volontaire (après restauration d'une sauvegarde).

Secours (sans `systemd --user`) : `~/.config/autostart/cybermind.desktop`.
Commandes : `cybermind autostart on|off|status`, `systemctl --user status cybermind`.

## Détection du verrouillage

`ubuntu/session_monitor.py` écoute deux sources indépendantes (bibliothèque `jeepney`, D-Bus pur Python) :

| Bus | Source |
|---|---|
| session | `org.gnome.ScreenSaver.ActiveChanged(b)` (GNOME Shell) |
| système | `org.freedesktop.login1` : signaux `Lock`/`Unlock` et propriété `LockedHint` de la session graphique de l'utilisateur (trouvée via `User.Display`) |

Les signaux passent par une **machine à états** : une transition n'est émise que lors d'un changement réel.
Les doublons (deux sources pour un même verrouillage) et un « déverrouillage » sans verrouillage observé
sont ignorés.

Déroulement d'un déverrouillage :

1. transition `unlocked` reçue dans un thread D-Bus, transmise au thread graphique par un signal Qt ;
2. attente de 1,5 s (fin de l'animation de déverrouillage de GNOME Shell) ;
3. `handle_event("unlock")` : verrou de fichier + transaction, anti-rebond, quota ;
4. si des questions sont attribuées et que la session n'est **pas** verrouillée : notification générique
   (« 2 questions t'attendent », jamais le contenu) et ouverture de la fenêtre sur la session.

Pendant le verrouillage, aucune fenêtre n'est ouverte et aucune notification n'est émise ; GNOME n'affiche
de toute façon pas les fenêtres d'applications sur l'écran de verrouillage.

## Instance unique

Un `QLocalServer` nommé `cybermind-<uid>` : relancer CyberMind (menu, terminal) réaffiche la fenêtre de
l'instance existante au lieu d'en créer une seconde. Le lancement `--background` d'une instance déjà
présente ne fait rien.

## Notifications et zone de notification

- notifications via `org.freedesktop.Notifications` (repli : `QSystemTrayIcon.showMessage`) ;
- icône de zone de notification (extension « Ubuntu AppIndicators », activée par défaut) ;
- fenêtre associée au lanceur par `setDesktopFileName("cybermind")` (bonne icône sous Wayland).

## Fichiers installés (tous dans le dossier personnel)

| Fichier | Rôle |
|---|---|
| `~/.local/share/cybermind/venv/` | environnement Python |
| `~/.local/bin/cybermind` | commande (lien) |
| `~/.local/share/applications/cybermind.desktop` | lanceur |
| `~/.local/share/icons/hicolor/*/apps/cybermind.*` | icônes |
| `~/.config/systemd/user/cybermind.service` | service |
| `~/.local/share/cybermind/cybermind.db`, `backups/` | données |
| `~/.local/state/cybermind/cybermind.log` | journal (rotation 3 × 1 Mo) |
| `$XDG_RUNTIME_DIR/cybermind/` | verrou des événements |
