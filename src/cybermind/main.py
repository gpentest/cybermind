"""Point d'entrée et interface en ligne de commande de CyberMind.

    cybermind                  ouvre l'application (ou la fenêtre de l'instance en cours)
    cybermind --background     mode service : démarrage de session, écoute du verrouillage
    cybermind status           quota du jour
    cybermind validate         vérifie la banque de questions
    cybermind import FICHIER   importe des questions personnelles (JSON)
    cybermind backup | backups | restore FICHIER
    cybermind event startup|unlock   simule un événement (diagnostic)
    cybermind autostart on|off
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from cybermind import SLOGAN, TAGLINE, __version__


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cybermind", description=f"CyberMind — {TAGLINE}. {SLOGAN}")
    p.add_argument("--version", action="version", version=f"CyberMind {__version__}")
    p.add_argument("--background", action="store_true", help="démarrer en arrière-plan (service de session)")
    p.add_argument("--debug", action="store_true", help="journalisation détaillée")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("status", help="afficher le quota du jour")
    sub.add_parser("validate", help="valider la banque de questions intégrée")
    imp = sub.add_parser("import", help="importer un fichier JSON de questions")
    imp.add_argument("file", type=Path)
    sub.add_parser("backup", help="créer une sauvegarde")
    sub.add_parser("backups", help="lister les sauvegardes")
    res = sub.add_parser("restore", help="restaurer une sauvegarde")
    res.add_argument("file", type=Path)
    ev = sub.add_parser("event", help="simuler un événement de session")
    ev.add_argument("kind", choices=["startup", "unlock"])
    au = sub.add_parser("autostart", help="activer/désactiver le démarrage automatique")
    au.add_argument("state", choices=["on", "off", "status"])
    return p


def _cli(args: argparse.Namespace) -> int:
    from cybermind.core.app_context import build_context
    from cybermind.core.paths import default_paths
    from cybermind.services import backup_service

    paths = default_paths().ensure()
    if args.command == "validate":
        from cybermind.questions.loader import builtin_questions
        questions, errors = builtin_questions()
        for e in errors:
            print("ERREUR", e)
        from collections import Counter
        c = Counter((q["domain"], q["level"]) for q in questions)
        for dom in sorted({d for d, _ in c}):
            print(f"{dom:9s}", " ".join(f"N{lvl}:{c[(dom, lvl)]:3d}" for lvl in range(1, 7)), f"= {sum(c[(dom, l)] for l in range(1, 7))}")
        print(f"Total : {len(questions)} questions valides, {len(errors)} erreur(s)")
        return 1 if errors else 0
    if args.command == "backups":
        for b in backup_service.list_backups(paths.backups):
            print(b)
        return 0
    if args.command == "restore":
        backup_service.restore_backup(args.file, paths.database, paths.backups)
        print("Restauration terminée. Redémarre CyberMind : systemctl --user restart cybermind")
        return 0
    if args.command == "autostart":
        from cybermind.ubuntu import autostart
        if args.state == "status":
            print(autostart.status())
        else:
            autostart.set_enabled(args.state == "on")
            print(autostart.status())
        return 0

    ctx = build_context(paths)
    try:
        if args.command == "status":
            st = ctx.learning.today_status()
            print(f"Aujourd'hui : {st['granted']}/{st['limit']} questions proposées, {st['answered']} répondues, "
                  f"{st['remaining']} restantes, {st['events']} événement(s).")
            print(f"Banque : {ctx.bank_report.summary()}")
        elif args.command == "import":
            from cybermind.questions.loader import import_user_file
            with ctx.db.session() as s:
                report = import_user_file(s, args.file)
            print(report.summary())
            for e in report.errors + report.duplicates:
                print(" -", e)
            return 1 if report.errors else 0
        elif args.command == "backup":
            print(backup_service.create_backup(paths.database, paths.backups, "manual"))
        elif args.command == "event":
            from cybermind.ubuntu.session_info import startup_key
            r = ctx.learning.handle_event(args.kind, startup_key() if args.kind == "startup" else None)
            print(f"accepté={r.accepted} raison={r.reason} accordées={r.granted} en attente={r.pending}")
        return 0
    finally:
        ctx.close()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    from cybermind.core.logging_setup import setup_logging
    from cybermind.core.paths import default_paths
    level = logging.DEBUG if args.debug else logging.INFO
    if args.command:
        setup_logging(default_paths().ensure().log_file, level, console=False)
        try:
            return _cli(args)
        except Exception as exc:  # message clair plutôt qu'une trace brute
            logging.getLogger("cybermind").exception("Commande en échec")
            print(f"Erreur : {exc}", file=sys.stderr)
            return 2
    setup_logging(default_paths().ensure().log_file, level, console=True)
    from cybermind.ui.application import run_gui
    return run_gui(background=args.background)


if __name__ == "__main__":
    sys.exit(main())
