"""Paramètres : rythme, domaines, difficulté, intégration Ubuntu, données, sauvegardes, import."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Signal
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox)

from cybermind.core.catalog import DOMAINS, LEVELS
from cybermind.questions.loader import import_user_file
from cybermind.services import backup_service
from cybermind.ubuntu import autostart
from cybermind.ui.widgets.common import Card, Page, label

log = logging.getLogger(__name__)


class SettingsPage(Page):
    settings_changed = Signal()

    def __init__(self, ctx) -> None:
        super().__init__("Paramètres", "Tout reste local sur ton ordinateur. Aucune donnée n'est transmise.")
        self.ctx = ctx
        self._loading = False

        rhythm = Card("Rythme d'apprentissage")
        form = QFormLayout()
        self.daily = QSpinBox()
        self.daily.setRange(1, 30)
        self.per_event = QSpinBox()
        self.per_event.setRange(1, 5)
        self.debounce = QSpinBox()
        self.debounce.setRange(0, 3600)
        self.debounce.setSuffix(" s")
        form.addRow("Questions par jour (maximum)", self.daily)
        form.addRow("Questions par ouverture de session", self.per_event)
        form.addRow("Délai minimal entre deux séries", self.debounce)
        rhythm.body.addLayout(form)
        rhythm.body.addWidget(label("Par défaut : 10 questions par jour, 2 au démarrage puis 2 à chaque "
                                    "déverrouillage. Les questions ne s'affichent jamais sur l'écran de verrouillage.",
                                    "Muted"))
        self.layout_.addWidget(rhythm)

        diff = Card("Domaines et difficulté")
        grid = QGridLayout()
        self.domain_boxes: dict[str, QCheckBox] = {}
        for i, (code, d) in enumerate(DOMAINS.items()):
            cb = QCheckBox(f"{d.icon}  {d.name}")
            self.domain_boxes[code] = cb
            grid.addWidget(cb, i // 2, i % 2)
            cb.toggled.connect(self._save)
        diff.body.addLayout(grid)
        form2 = QFormLayout()
        self.mode = QComboBox()
        self.mode.addItem("Adaptatif (recommandé)", "adaptive")
        self.mode.addItem("Niveau fixé", "fixed")
        self.level = QComboBox()
        for lvl, name in LEVELS.items():
            self.level.addItem(f"{lvl}. {name}", lvl)
        form2.addRow("Mode de difficulté", self.mode)
        form2.addRow("Niveau de départ / niveau fixé", self.level)
        diff.body.addLayout(form2)
        self.layout_.addWidget(diff)

        ux = Card("Interface et intégration Ubuntu")
        form3 = QFormLayout()
        self.name = QLineEdit()
        self.name.setMaxLength(40)
        self.name.setPlaceholderText("Ton prénom (facultatif)")
        self.theme = QComboBox()
        self.theme.addItem("Sombre", "dark")
        self.theme.addItem("Minuit", "midnight")
        self.notif = QCheckBox("Notifications discrètes (sans contenu de question)")
        self.auto = QCheckBox("Lancer CyberMind à l'ouverture de session")
        form3.addRow("Prénom affiché", self.name)
        form3.addRow("Thème", self.theme)
        form3.addRow("", self.notif)
        form3.addRow("", self.auto)
        ux.body.addLayout(form3)
        self.auto_status = label("", "Muted")
        ux.body.addWidget(self.auto_status)
        self.layout_.addWidget(ux)

        ai = Card("Intelligence artificielle (optionnelle)")
        self.ai = QCheckBox("Autoriser un fournisseur d'IA externe")
        ai.body.addWidget(self.ai)
        ai.body.addWidget(label(
            "CyberMind fonctionne entièrement hors ligne. Aucun fournisseur d'IA n'est configuré : cette option "
            "n'envoie rien tant qu'un fournisseur n'est pas explicitement ajouté. Une réponse générée par IA serait "
            "toujours marquée comme telle et soumise à un contrôle de cohérence.", "Muted"))
        self.layout_.addWidget(ai)

        data = Card("Données et sauvegardes")
        data.body.addWidget(label(f"Base de données : {ctx.paths.database}\nSauvegardes : {ctx.paths.backups}\n"
                                  f"Journal : {ctx.paths.log_file}", "Muted"))
        form4 = QFormLayout()
        self.auto_backup = QCheckBox("Sauvegarde automatique quotidienne")
        self.keep = QSpinBox()
        self.keep.setRange(1, 365)
        form4.addRow("", self.auto_backup)
        form4.addRow("Sauvegardes conservées", self.keep)
        data.body.addLayout(form4)
        self.backups = QListWidget()
        self.backups.setMaximumHeight(160)
        data.body.addWidget(self.backups)
        btns = QHBoxLayout()
        b_new = QPushButton("Sauvegarder maintenant")
        b_new.clicked.connect(self._backup_now)
        b_restore = QPushButton("Restaurer la sauvegarde sélectionnée…")
        b_restore.setObjectName("Danger")
        b_restore.clicked.connect(self._restore)
        btns.addWidget(b_new)
        btns.addWidget(b_restore)
        btns.addStretch(1)
        data.body.addLayout(btns)
        self.layout_.addWidget(data)

        bank = Card("Banque de questions")
        self.bank_info = label("", "Muted")
        bank.body.addWidget(self.bank_info)
        b_import = QPushButton("Importer des questions (JSON)…")
        b_import.clicked.connect(self._import)
        bank.body.addWidget(b_import)
        bank.body.addWidget(label("Les questions importées sont validées (champs, format, explications) ; les "
                                  "doublons sont ignorés. Le format est décrit dans docs/BANQUE_DE_QUESTIONS.md.",
                                  "Muted"))
        self.layout_.addWidget(bank)
        self.layout_.addStretch(1)

        for w in (self.daily, self.per_event, self.debounce, self.keep):
            w.valueChanged.connect(self._save)
        for w in (self.mode, self.level, self.theme):
            w.currentIndexChanged.connect(self._save)
        for w in (self.notif, self.auto_backup, self.ai):
            w.toggled.connect(self._save)
        self.name.editingFinished.connect(self._save)
        self.auto.toggled.connect(self._toggle_autostart)

    # ------------------------------------------------------------------ état
    def refresh(self) -> None:
        self._loading = True
        cfg = self.ctx.settings.all()
        self.daily.setValue(cfg["daily_limit"])
        self.per_event.setValue(cfg["questions_per_event"])
        self.debounce.setValue(cfg["event_debounce_seconds"])
        for code, cb in self.domain_boxes.items():
            cb.setChecked(code in cfg["active_domains"])
        self.mode.setCurrentIndex(self.mode.findData(cfg["difficulty_mode"]))
        self.level.setCurrentIndex(self.level.findData(cfg["start_level"]))
        self.theme.setCurrentIndex(self.theme.findData(cfg["theme"]))
        self.name.setText(cfg["user_name"])
        self.notif.setChecked(cfg["notifications"])
        self.ai.setChecked(cfg["ai_enabled"])
        self.auto_backup.setChecked(cfg["auto_backup"])
        self.keep.setValue(cfg["backup_keep"])
        try:
            self.auto.setChecked(autostart.is_enabled())
            self.auto_status.setText(autostart.status())
        except Exception as exc:  # systemctl absent, etc.
            self.auto_status.setText(f"État du démarrage automatique indisponible : {exc}")
        self._loading = False
        self._list_backups()
        counts = self.ctx.stats.bank_counts()
        total = sum(sum(v.values()) for v in counts.values())
        self.bank_info.setText(f"{total} questions actives · " + " · ".join(
            f"{DOMAINS[c].short} {sum(v.values())}" for c, v in counts.items()))

    def _save(self, *_args) -> None:
        if self._loading:
            return
        domains = [c for c, cb in self.domain_boxes.items() if cb.isChecked()]
        if not domains:  # au moins un domaine actif
            self._loading = True
            self.domain_boxes["linux"].setChecked(True)
            self._loading = False
            domains = ["linux"]
        try:
            self.ctx.settings.update({
                "daily_limit": self.daily.value(), "questions_per_event": self.per_event.value(),
                "event_debounce_seconds": self.debounce.value(), "active_domains": domains,
                "difficulty_mode": self.mode.currentData(), "start_level": self.level.currentData(),
                "theme": self.theme.currentData(), "user_name": self.name.text().strip(),
                "notifications": self.notif.isChecked(), "ai_enabled": self.ai.isChecked(),
                "auto_backup": self.auto_backup.isChecked(), "backup_keep": self.keep.value(),
            })
        except ValueError as exc:
            QMessageBox.warning(self, "Paramètre invalide", str(exc))
            return
        self.settings_changed.emit()

    def _toggle_autostart(self, on: bool) -> None:
        if self._loading:
            return
        try:
            autostart.set_enabled(on)
            self.ctx.settings.set("autostart", on)
        except Exception as exc:
            QMessageBox.warning(self, "Démarrage automatique", f"Modification impossible : {exc}")
        self.auto_status.setText(autostart.status())

    # ------------------------------------------------------------ sauvegardes
    def _list_backups(self) -> None:
        self.backups.clear()
        for path in backup_service.list_backups(self.ctx.paths.backups):
            self.backups.addItem(path.name)

    def _backup_now(self) -> None:
        path = backup_service.create_backup(self.ctx.paths.database, self.ctx.paths.backups, "manual")
        backup_service.rotate(self.ctx.paths.backups, self.ctx.settings.get("backup_keep"))
        self._list_backups()
        QMessageBox.information(self, "Sauvegarde", f"Sauvegarde créée :\n{path.name}")

    def _restore(self) -> None:
        item = self.backups.currentItem()
        if item is None:
            QMessageBox.information(self, "Restauration", "Sélectionne d'abord une sauvegarde dans la liste.")
            return
        ok = QMessageBox.question(
            self, "Restaurer une sauvegarde",
            f"Remplacer les données actuelles par « {item.text()} » ?\n\nUne sauvegarde de sécurité de l'état "
            "actuel sera créée avant la restauration. CyberMind redémarrera ensuite.")
        if ok != QMessageBox.StandardButton.Yes:
            return
        try:
            self.ctx.db.dispose()
            backup_service.restore_backup(self.ctx.paths.backups / item.text(), self.ctx.paths.database,
                                          self.ctx.paths.backups)
        except Exception as exc:
            log.exception("Restauration échouée")
            QMessageBox.critical(self, "Restauration", f"Restauration impossible : {exc}")
            return
        QProcess.startDetached(sys.executable, ["-m", "cybermind"])
        QApplication.instance().setProperty("cm_force_quit", True)
        QApplication.quit()

    # ------------------------------------------------------------------ import
    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importer des questions", str(Path.home()), "JSON (*.json)")
        if not path:
            return
        with self.ctx.db.session() as s:
            report = import_user_file(s, Path(path))
        msg = report.summary()
        if report.errors:
            msg += "\n\nErreurs :\n" + "\n".join(report.errors[:15])
        QMessageBox.information(self, "Import de questions", msg)
        self.refresh()
