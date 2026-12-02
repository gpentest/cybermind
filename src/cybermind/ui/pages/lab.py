"""CyberMind Lab : scénarios pratiques avec terminal **simulé** (aucune commande réelle exécutée)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from cybermind.core.app_context import AppContext
from cybermind.core.catalog import DOMAINS, LEVELS
from cybermind.services.lab_engine import SimulatedTerminal
from cybermind.ui.widgets.answer import AnswerInput, correction_card
from cybermind.ui.widgets.common import Card, P, Page, clear_layout, domain_badge, label, pill

SAFETY_NOTE = ("Environnement 100 % simulé : les commandes saisies ne sont jamais exécutées sur ton ordinateur. "
               "Les techniques offensives ne se pratiquent que dans des environnements autorisés.")


class TerminalWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.out = QPlainTextEdit()
        self.out.setObjectName("Terminal")
        self.out.setReadOnly(True)
        self.out.setMinimumHeight(260)
        self.out.setMaximumBlockCount(2000)
        self.inp = QLineEdit()
        self.inp.setObjectName("TerminalInput")
        self.inp.setPlaceholderText("Tape une commande puis Entrée (« aide » pour la liste)")
        self.inp.setMaxLength(500)
        self.inp.returnPressed.connect(self._run)
        self.inp.installEventFilter(self)
        lay.addWidget(self.out, 1)
        lay.addWidget(self.inp)
        self.term: SimulatedTerminal | None = None
        self.history: list[str] = []
        self.hpos = 0

    def load(self, lab: dict) -> None:
        self.term = SimulatedTerminal(lab)
        self.history, self.hpos = [], 0
        self.out.setPlainText(f"# {lab['title']} — terminal simulé\n# {SAFETY_NOTE}\n")

    def _run(self) -> None:
        line = self.inp.text().strip()
        self.inp.clear()
        if not line or self.term is None:
            return
        self.history.append(line)
        self.hpos = len(self.history)
        reply = self.term.run(line)
        if reply.output == "\x0c":
            self.out.clear()
        else:
            self.out.appendPlainText(f"{self.term.prompt} {line}")
            if reply.output:
                self.out.appendPlainText(reply.output)
        self.out.moveCursor(QTextCursor.MoveOperation.End)

    def eventFilter(self, obj, event) -> bool:  # historique ↑ / ↓
        if obj is self.inp and event.type() == QEvent.Type.KeyPress and self.history:
            if event.key() == Qt.Key.Key_Up:
                self.hpos = max(0, self.hpos - 1)
                self.inp.setText(self.history[self.hpos])
                return True
            if event.key() == Qt.Key.Key_Down:
                self.hpos = min(len(self.history), self.hpos + 1)
                self.inp.setText(self.history[self.hpos] if self.hpos < len(self.history) else "")
                return True
        return super().eventFilter(obj, event)


class LabPage(Page):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__("CyberMind Lab", "Mets en pratique sur des scénarios réalistes. " + SAFETY_NOTE)
        self.ctx = ctx
        self.lab: dict | None = None
        self.step = 0
        self.scores: list[float] = []
        self.started = None
        self.answer: AnswerInput | None = None

        split = QSplitter(Qt.Orientation.Horizontal)
        self.listw = QListWidget()
        self.listw.setMinimumWidth(300)
        self.listw.setMaximumWidth(360)
        self.listw.setWordWrap(True)
        self.listw.currentItemChanged.connect(self._open)
        split.addWidget(self.listw)
        right = QWidget()
        self.right = QVBoxLayout(right)
        self.right.setContentsMargins(8, 0, 0, 0)
        self.right.setSpacing(14)
        self.scenario = Card()
        self.right.addWidget(self.scenario)
        term_card = Card("Terminal")
        self.terminal = TerminalWidget()
        term_card.body.addWidget(self.terminal)
        self.right.addWidget(term_card)
        self.steps_card = Card()
        self.right.addWidget(self.steps_card)
        self.right.addStretch(1)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        self.layout_.addWidget(split, 1)

    def refresh(self) -> None:
        best = self.ctx.labs.best_scores()
        current = self.lab["id"] if self.lab else None
        self.listw.blockSignals(True)
        self.listw.clear()
        for row in self.ctx.labs.labs():
            d = DOMAINS[row.category_code]
            score = best.get(row.id)
            suffix = f"  ·  ✔ {round(score * 100)} %" if score is not None else ""
            it = QListWidgetItem(f"{d.icon}  {row.title}\n{d.short} · niveau {row.level}{suffix}")
            it.setData(Qt.ItemDataRole.UserRole, row.data)
            self.listw.addItem(it)
            if row.id == current:
                self.listw.setCurrentItem(it)
        self.listw.blockSignals(False)
        if self.lab is None and self.listw.count():
            self.listw.setCurrentRow(0)

    def _open(self, item: QListWidgetItem | None, _prev=None) -> None:
        if item is None:
            return
        self.lab = item.data(Qt.ItemDataRole.UserRole)
        self.step, self.scores = 0, []
        self.started = self.ctx.learning.clock.now()
        clear_layout(self.scenario.body)
        head = QHBoxLayout()
        head.addWidget(domain_badge(self.lab["domain"]))
        head.addWidget(pill(f"Niveau {self.lab['level']} · {LEVELS[int(self.lab['level'])]}", P.accent))
        head.addStretch(1)
        self.scenario.body.addLayout(head)
        t = label(self.lab["title"], "SectionTitle")
        t.setStyleSheet("font-size: 20px;")
        self.scenario.body.addWidget(t)
        self.scenario.body.addWidget(label(self.lab["scenario"]))
        self.terminal.load(self.lab)
        self._show_step()

    def _show_step(self) -> None:
        clear_layout(self.steps_card.body)
        steps = self.lab["steps"]
        if self.step >= len(steps):
            score = self.ctx.labs.save_result(self.lab["id"], self.scores, self.started, self.ctx.learning.clock.now())
            done = label(f"Lab terminé · score {round(score * 100)} %", "SectionTitle")
            done.setStyleSheet(f"color: {P.success}; font-size: 20px;")
            self.steps_card.body.addWidget(done)
            self.steps_card.body.addWidget(label("Ton résultat est enregistré. Tu peux refaire le lab à tout moment.",
                                                 "Muted"))
            again = QPushButton("Recommencer ce lab")
            again.clicked.connect(lambda: self._open(self.listw.currentItem()))
            self.steps_card.body.addWidget(again, alignment=Qt.AlignmentFlag.AlignLeft)
            self.refresh()
            return
        st = steps[self.step]
        self.steps_card.body.addWidget(label(f"ÉTAPE {self.step + 1} / {len(steps)}", "Kicker"))
        p = label(st["prompt"])
        p.setStyleSheet("font-size: 16px; font-weight: 600;")
        self.steps_card.body.addWidget(p)
        self.answer = AnswerInput(st["format"], st.get("choices"), rng=self.ctx.learning.rng)
        self.steps_card.body.addWidget(self.answer)
        btn = QPushButton("Valider l'étape")
        btn.setObjectName("Primary")
        btn.setEnabled(False)
        self.answer.changed.connect(lambda: btn.setEnabled(self.answer.has_answer()))
        self.answer.submitted.connect(lambda: btn.isEnabled() and self._validate(btn))
        btn.clicked.connect(lambda: self._validate(btn))
        self.steps_card.body.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _validate(self, btn: QPushButton) -> None:
        st = self.lab["steps"][self.step]
        response = self.answer.response()
        ev = self.ctx.labs.evaluate_step(st, response)
        self.scores.append(ev.score)
        self.answer.lock()
        btn.hide()
        self.steps_card.body.addWidget(correction_card(ev, explanation=st.get("explanation", ""),
                                                       choices=st.get("choices"), order=self.answer.order,
                                                       response=response))
        nxt = QPushButton("Étape suivante →" if self.step + 1 < len(self.lab["steps"]) else "Terminer le lab")
        nxt.setObjectName("Primary")
        nxt.clicked.connect(self._next)
        self.steps_card.body.addWidget(nxt, alignment=Qt.AlignmentFlag.AlignRight)

    def _next(self) -> None:
        self.step += 1
        self._show_step()
