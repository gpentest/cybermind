"""Démarrage de l'interface : instance unique, icône de notification, écoute du verrouillage.

Règle de confidentialité : aucune question ni information personnelle n'est
affichée tant que la session est verrouillée. Les séries de questions sont
présentées **après** le déverrouillage (avec un court délai pour laisser
GNOME terminer l'animation), et les notifications restent génériques.
"""
from __future__ import annotations

import logging
import os
import sys

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSplashScreen, QSystemTrayIcon

from cybermind import APP_ID
from cybermind.core.app_context import AppContext, build_context
from cybermind.core.paths import ASSETS_DIR
from cybermind.ubuntu.notifier import notify
from cybermind.ubuntu.session_info import startup_key
from cybermind.ubuntu.session_monitor import SessionMonitor
from cybermind.ui.main_window import MainWindow, app_icon
from cybermind.ui.theme import stylesheet

log = logging.getLogger(__name__)

UNLOCK_DELAY_MS = 1500     # laisse le shell terminer le déverrouillage
STARTUP_DELAY_MS = 4000    # laisse la session graphique s'installer
RESTART_EXIT_CODE = 75     # systemd : RestartForceExitStatus=75


def server_name() -> str:
    return f"{APP_ID}-{os.getuid()}"


def _ping_existing(message: bytes) -> bool:
    sock = QLocalSocket()
    sock.connectToServer(server_name())
    if not sock.waitForConnected(500):
        return False
    sock.write(message)
    sock.flush()
    sock.waitForBytesWritten(500)
    sock.disconnectFromServer()
    return True


def _splash_pixmap() -> QPixmap:
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPainter
        from PySide6.QtSvg import QSvgRenderer
        renderer = QSvgRenderer(str(ASSETS_DIR / "logos" / "cybermind-splash.svg"))
        ratio = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
        pix = QPixmap(int(640 * ratio), int(400 * ratio))
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        renderer.render(painter)
        painter.end()
        pix.setDevicePixelRatio(ratio)
        return pix
    except Exception as exc:  # QtSvg indisponible : pas d'écran de démarrage
        log.debug("Splash indisponible : %s", exc)
        return QPixmap()


class LockBridge(QObject):
    """Transmet au thread graphique les transitions détectées par les threads D-Bus."""
    transition = Signal(str)


class CyberMindApp(QObject):
    def __init__(self, app: QApplication, ctx: AppContext, background: bool) -> None:
        super().__init__()
        self.app = app
        self.ctx = ctx
        self.locked = False
        self.window = MainWindow(ctx)
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._on_connection)
        QLocalServer.removeServer(server_name())  # socket orpheline d'un arrêt brutal
        if not self.server.listen(server_name()):
            log.warning("Serveur d'instance unique indisponible : %s", self.server.errorString())

        self.tray: QSystemTrayIcon | None = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._build_tray()

        self.bridge = LockBridge()
        self.bridge.transition.connect(self._on_transition)
        self.monitor = SessionMonitor(lambda t: self.bridge.transition.emit(t))
        self.monitor.start()

        self.window.pages["settings"].settings_changed.connect(self._apply_settings)
        self.window.pages["settings"].restart_requested.connect(self.restart)
        self.window.progress_changed.connect(self._update_tray)

        if not background:
            self.window.show()
        QTimer.singleShot(STARTUP_DELAY_MS if background else 300, lambda: self.process_event("startup"))

    # ------------------------------------------------------------- interface
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip("CyberMind — Your Personal IT Trainer")
        menu = QMenu()
        self.act_questions = QAction("Mes questions", menu)
        self.act_questions.triggered.connect(self.window.present_questions)
        act_open = QAction("Ouvrir CyberMind", menu)
        act_open.triggered.connect(self.show_window)
        act_quit = QAction("Quitter", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_open)
        menu.addAction(self.act_questions)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger
                                    and self.show_window())
        self._tray_menu = menu
        self.tray.show()

    def _update_tray(self) -> None:
        if not self.tray:
            return
        pending = len(self.ctx.learning.pending_items())
        self.act_questions.setText(f"Mes questions ({pending})" if pending else "Mes questions")
        self.tray.setToolTip("CyberMind" + (f" — {pending} question(s) en attente" if pending else ""))

    def show_window(self) -> None:
        if self.locked:
            return
        self.window.show_page("dashboard" if not self.ctx.learning.pending_items() else "session")
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def _apply_settings(self) -> None:
        self.app.setStyleSheet(stylesheet(self.ctx.settings.get("theme")))

    # ------------------------------------------------------------- événements
    def _on_connection(self) -> None:
        sock = self.server.nextPendingConnection()
        if sock is None:
            return
        sock.waitForReadyRead(300)
        msg = bytes(sock.readAll()).strip()
        sock.disconnectFromServer()
        if msg == b"show":
            self.show_window()

    def _on_transition(self, transition: str) -> None:
        log.info("Session : %s", transition)
        if transition == "locked":
            self.locked = True
            return
        self.locked = False
        QTimer.singleShot(UNLOCK_DELAY_MS, lambda: self.process_event("unlock"))

    def process_event(self, kind: str) -> None:
        try:
            result = self.ctx.learning.handle_event(kind, startup_key() if kind == "startup" else None)
        except Exception:
            log.exception("Traitement de l'événement %s impossible", kind)
            return
        log.info("Événement %s : %s (attribuées=%s, à présenter=%s)", kind, result.reason, result.granted,
                 result.pending)
        self._update_tray()
        self.window.refresh_current()
        if result.accepted and result.pending and not self.locked:
            self._announce(result.pending)

    def _announce(self, n: int) -> None:
        if self.ctx.settings.get("notifications"):
            body = f"{n} question{'s' if n > 1 else ''} t'attend{'ent' if n > 1 else ''}."
            if not notify("CyberMind", body, icon="cybermind") and self.tray:
                self.tray.showMessage("CyberMind", body, app_icon(), 6000)
        self.window.present_questions()

    # ---------------------------------------------------------------- sortie
    def quit(self) -> None:
        self.monitor.stop()
        self.window.quitting = True
        self.window.close()
        if self.tray:
            self.tray.hide()
        self.server.close()
        self.ctx.close()
        self.app.exit(0)

    def restart(self) -> None:
        self.monitor.stop()
        self.server.close()
        self.window.quitting = True
        if os.environ.get("INVOCATION_ID"):  # lancé par systemd : il relance le service
            self.app.exit(RESTART_EXIT_CODE)
            return
        QProcess.startDetached(sys.executable, ["-m", "cybermind"])
        self.app.exit(0)


def run_gui(background: bool = False) -> int:
    if not os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY") \
            and os.environ.get("QT_QPA_PLATFORM") not in ("offscreen", "minimal"):
        print("CyberMind : aucune session graphique détectée (utilise « cybermind status » en console).",
              file=sys.stderr)
        return 1
    QGuiApplication.setDesktopFileName(APP_ID)  # associe la fenêtre au fichier .desktop (icône sous Wayland)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("CyberMind")
    app.setApplicationDisplayName("CyberMind")
    app.setOrganizationName("CyberMind")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())

    if _ping_existing(b"ping" if background else b"show"):
        log.info("CyberMind est déjà lancé : instance existante sollicitée.")
        return 0

    splash = None
    if not background:
        pix = _splash_pixmap()
        if not pix.isNull():
            splash = QSplashScreen(pix)
            splash.show()
            app.processEvents()
    try:
        ctx = build_context()
    except Exception as exc:
        log.exception("Initialisation impossible")
        if splash:
            splash.close()
        QMessageBox.critical(None, "CyberMind", f"Impossible d'initialiser CyberMind :\n{exc}\n\n"
                                                "Consulte le journal ~/.local/state/cybermind/cybermind.log")
        return 2
    app.setStyleSheet(stylesheet(ctx.settings.get("theme")))
    log.info("Banque de questions : %s", ctx.bank_report.summary())
    cm = CyberMindApp(app, ctx, background)
    if splash:
        QTimer.singleShot(900, lambda: splash.finish(cm.window))
    code = app.exec()
    try:
        ctx.close()
    except Exception:
        pass
    return code
