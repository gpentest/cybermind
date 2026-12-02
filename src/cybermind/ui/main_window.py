"""Fenêtre principale : barre latérale + pages empilées."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from cybermind import __version__
from cybermind.core.app_context import AppContext
from cybermind.core.paths import ASSETS_DIR
from cybermind.ui.pages.dashboard import DashboardPage
from cybermind.ui.pages.history import HistoryPage
from cybermind.ui.pages.lab import LabPage
from cybermind.ui.pages.parcours import ParcoursPage
from cybermind.ui.pages.session import SessionPage
from cybermind.ui.pages.settings import SettingsPage
from cybermind.ui.pages.stats import StatsPage
from cybermind.ui.widgets.common import label

NAV = [
    ("dashboard", "◈  Tableau de bord"),
    ("session", "✦  Session"),
    ("parcours", "▤  Parcours"),
    ("lab", "❯_ Lab"),
    ("stats", "▦  Statistiques"),
    ("history", "↺  Historique"),
    ("settings", "⚙  Paramètres"),
]


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        path = ASSETS_DIR / "icons" / f"cybermind-{size}.png"
        if path.exists():
            icon.addFile(str(path), QSize(size, size))
    if icon.isNull():
        icon = QIcon(str(ASSETS_DIR / "icons" / "cybermind.svg"))
    return icon


class MainWindow(QMainWindow):
    progress_changed = Signal()

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.quitting = False
        self.setWindowTitle("CyberMind — Your Personal IT Trainer")
        self.setWindowIcon(app_icon())
        self.resize(1280, 840)
        self.setMinimumSize(980, 640)

        root = QWidget()
        root.setObjectName("Root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(236)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 22, 16, 18)
        sl.setSpacing(4)
        logo = QLabel()
        pix = QPixmap(str(ASSETS_DIR / "icons" / "cybermind-64.png"))
        if not pix.isNull():
            logo.setPixmap(pix.scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
        brand = QHBoxLayout()
        brand.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        title = QLabel("Cyber<span style='color:#00D9FF'>Mind</span>")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setStyleSheet("font-size: 20px; font-weight: 700;")
        names.addWidget(title)
        names.addWidget(label("Your Personal IT Trainer", "Muted", wrap=False))
        brand.addLayout(names)
        brand.addStretch(1)
        sl.addLayout(brand)
        sl.addSpacing(22)

        self.stack = QStackedWidget()
        self.pages = {
            "dashboard": DashboardPage(ctx), "session": SessionPage(ctx), "parcours": ParcoursPage(ctx),
            "lab": LabPage(ctx), "stats": StatsPage(ctx), "history": HistoryPage(ctx), "settings": SettingsPage(ctx),
        }
        self.buttons: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        for i, (key, text) in enumerate(NAV):
            self.stack.addWidget(self.pages[key])
            b = QPushButton(text)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.show_page(k))
            group.addButton(b)
            sl.addWidget(b)
            self.buttons[key] = b
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda k=key: self.show_page(k))
        sl.addStretch(1)
        self.quota = label("", "Muted")
        sl.addWidget(self.quota)
        sl.addSpacing(8)
        sl.addWidget(label("THINK. UNDERSTAND. MASTER.", "Slogan", wrap=False))
        sl.addWidget(label(f"v{__version__} · données locales", "Muted", wrap=False))
        lay.addWidget(side)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        dash: DashboardPage = self.pages["dashboard"]
        dash.start_session.connect(lambda: self.show_page("session"))
        dash.open_page.connect(self.show_page)
        sess: SessionPage = self.pages["session"]
        sess.progress_changed.connect(self._on_progress)
        sess.finished.connect(self._on_progress)
        self.show_page("dashboard")

    # ----------------------------------------------------------------- pages
    def show_page(self, key: str) -> None:
        self.buttons[key].setChecked(True)
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        page.refresh()
        self._update_quota()

    def refresh_current(self) -> None:
        self.stack.currentWidget().refresh()
        self._update_quota()

    def _on_progress(self) -> None:
        self._update_quota()
        self.progress_changed.emit()

    def _update_quota(self) -> None:
        st = self.ctx.learning.today_status()
        pending = len(self.ctx.learning.pending_items())
        self.quota.setText(f"Aujourd'hui : {st['answered']}/{st['limit']} répondues"
                           + (f"\n{pending} en attente" if pending else ""))
        self.buttons["session"].setText("✦  Session" + (f"  ({pending})" if pending else ""))

    def present_questions(self) -> None:
        """Affiche la fenêtre sur la session (appelé uniquement après un déverrouillage ou au démarrage)."""
        self.show_page("session")
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ----------------------------------------------------------- fermeture
    def closeEvent(self, event: QCloseEvent) -> None:
        if self.quitting:
            event.accept()
            return
        # Fermer la fenêtre ne quitte pas : CyberMind reste en arrière-plan (icône de notification).
        event.ignore()
        self.hide()
