"""Session de questions : énoncé → réponse → correction détaillée."""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from cybermind.core.app_context import AppContext
from cybermind.core.catalog import LEVELS, QUESTION_TYPES
from cybermind.services.achievements import ACHIEVEMENTS
from cybermind.ui.widgets.answer import AnswerInput, correction_card, self_assessment_bar
from cybermind.ui.widgets.common import Card, P, Page, clear_layout, code_block, domain_badge, label, pill

log = logging.getLogger(__name__)


class SessionPage(Page):
    finished = Signal()       # plus aucune question en attente
    progress_changed = Signal()

    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Session", "Tes questions du jour. Prends le temps de raisonner : la compréhension prime.")
        self.ctx = ctx
        self.items = []
        self.index = 0
        self.answer: AnswerInput | None = None
        self.started = 0.0
        self.feedback = None
        self.content = QWidget()
        self.content_lay = QVBoxLayout(self.content)
        self.content_lay.setContentsMargins(0, 0, 0, 0)
        self.content_lay.setSpacing(16)
        self.layout_.addWidget(self.content)
        self.layout_.addStretch(1)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.clock_label = label("", "Muted", wrap=False)

    # -------------------------------------------------------------- chargement
    def refresh(self) -> None:
        if self.feedback is not None:
            return  # une correction est affichée : on ne l'efface pas
        self.items = self.ctx.learning.pending_items()
        self.index = 0
        self._show_current()

    def has_pending(self) -> bool:
        return bool(self.ctx.learning.pending_items())

    def _show_current(self) -> None:
        clear_layout(self.content_lay)
        self.timer.stop()
        self.feedback = None
        if self.index >= len(self.items):
            self._show_empty()
            return
        item = self.items[self.index]
        q = item.question
        st = self.ctx.learning.today_status()

        head = QHBoxLayout()
        head.addWidget(domain_badge(q.category_code))
        head.addWidget(pill(f"Niveau {q.level} · {LEVELS[q.level]}", P.accent))
        head.addWidget(pill(QUESTION_TYPES.get(q.qtype, q.qtype)))
        if q.subcategory:
            head.addWidget(pill(q.subcategory.name))
        head.addStretch(1)
        self.clock_label = label("", "Muted", wrap=False)
        self.clock_label.setMinimumWidth(70)
        head.addWidget(self.clock_label)
        self.content_lay.addLayout(head)
        self.content_lay.addWidget(label(
            f"Question {self.index + 1} sur {len(self.items)} de cette série · "
            f"{st['answered']} répondue(s) aujourd'hui sur {st['limit']} · temps conseillé ≈ {round(q.time_s / 60, 1)} min",
            "Muted"))

        card = Card()
        prompt = label(q.prompt)
        prompt.setStyleSheet("font-size: 17px; font-weight: 600; line-height: 140%;")
        card.body.addWidget(prompt)
        if q.context:
            card.body.addWidget(code_block(q.context))
        spec = q.evaluation_spec()
        self.answer = AnswerInput(q.fmt, spec.get("choices"), rng=self.ctx.learning.rng)
        self.answer.changed.connect(self._update_submit)
        self.answer.submitted.connect(self._submit)
        card.body.addWidget(self.answer)
        self.content_lay.addWidget(card)

        actions = QHBoxLayout()
        skip = QPushButton("Je ne sais pas")
        skip.setToolTip("Voir la correction : la question sera reproposée bientôt.")
        skip.clicked.connect(lambda: self._submit(force=True))
        self.submit_btn = QPushButton("Valider ma réponse")
        self.submit_btn.setObjectName("Primary")
        self.submit_btn.setEnabled(False)
        self.submit_btn.clicked.connect(self._submit)
        actions.addWidget(skip)
        actions.addStretch(1)
        actions.addWidget(self.submit_btn)
        self.content_lay.addLayout(actions)
        self.started = time.monotonic()
        self._tick()
        self.timer.start()
        QTimer.singleShot(50, self.answer.focus)
        self.verticalScrollBar().setValue(0)

    def _show_empty(self) -> None:
        st = self.ctx.learning.today_status()
        card = Card(highlight=True)
        if st["remaining"] == 0:
            title = "Objectif du jour atteint ✔"
            text = (f"Tu as reçu tes {st['limit']} questions du jour. Les révisions programmées reviendront "
                    "au bon moment : la répétition espacée fait le reste. À demain !")
        else:
            title = "Aucune question en attente"
            text = (f"Il te reste {st['remaining']} question(s) aujourd'hui. Elles arriveront par séries de "
                    f"{self.ctx.settings.get('questions_per_event')} au prochain déverrouillage de ta session. "
                    "En attendant, tu peux t'entraîner dans le Lab ou relire ton historique.")
        t = label(title, "SectionTitle")
        t.setStyleSheet("font-size: 20px;")
        card.body.addWidget(t)
        card.body.addWidget(label(text, "Muted"))
        self.content_lay.addWidget(card)

    # ---------------------------------------------------------------- réponse
    def _tick(self) -> None:
        sec = int(time.monotonic() - self.started)
        self.clock_label.setText(f"⏱ {sec // 60:02d}:{sec % 60:02d}")

    def _update_submit(self) -> None:
        self.submit_btn.setEnabled(bool(self.answer and self.answer.has_answer()))

    def _submit(self, force: bool = False) -> None:
        if self.answer is None or self.feedback is not None:
            return
        if not force and not self.answer.has_answer():
            return
        self.timer.stop()
        item = self.items[self.index]
        elapsed = time.monotonic() - self.started
        response = self.answer.response() if not force else ([] if self.answer.fmt == "multiple" else
                                                              None if self.answer.fmt == "single" else "")
        try:
            fb = self.ctx.learning.submit(item.id, response, elapsed)
        except ValueError as exc:  # déjà répondue (ex. autre fenêtre) : on recharge
            log.warning("Soumission refusée : %s", exc)
            self.feedback = None
            self.refresh()
            return
        self.feedback = fb
        self.answer.lock()
        self._show_correction(fb)
        self.progress_changed.emit()

    def _show_correction(self, fb) -> None:
        # Retirer la barre d'actions (dernier élément), garder l'énoncé visible.
        last = self.content_lay.takeAt(self.content_lay.count() - 1)
        if last and last.layout():
            clear_layout(last.layout())
        q = fb.question
        spec = q.evaluation_spec()
        next_txt = ""
        if fb.next_review:
            days = (fb.next_review.date() - self.ctx.learning.today()).days
            next_txt = ("Prochaine révision : demain." if days <= 1 else
                        f"Prochaine révision dans {days} jours ({fb.next_review:%d/%m}).")
        self.correction = correction_card(
            fb.evaluation, expected=q.expected, explanation=q.explanation, choices=spec.get("choices"),
            order=self.answer.order, response=fb.response, example=q.example, command=q.command,
            pitfall=q.pitfall, followup=q.followup, exercise=q.exercise, sources=q.sources, extra=next_txt)
        if q.fmt == "rubric":
            self.correction.body.addWidget(self_assessment_bar(self._self_assess))
        self.content_lay.addWidget(self.correction)
        for code in fb.achievements:
            title, desc = ACHIEVEMENTS.get(code, (code, ""))
            badge = Card(highlight=True)
            badge.body.addWidget(label(f"🏆 Succès débloqué : {title}", "SectionTitle"))
            badge.body.addWidget(label(desc, "Muted"))
            self.content_lay.addWidget(badge)
        actions = QHBoxLayout()
        actions.addStretch(1)
        remaining = len(self.items) - self.index - 1
        nxt = QPushButton("Question suivante →" if remaining else "Terminer la série")
        nxt.setObjectName("Primary")
        nxt.clicked.connect(self._next)
        actions.addWidget(nxt)
        self.content_lay.addLayout(actions)
        QTimer.singleShot(80, lambda: self.ensureWidgetVisible(self.correction, 0, 40))
        nxt.setFocus()

    def _self_assess(self, level: str) -> None:
        if self.feedback is None:
            return
        score = self.ctx.learning.self_assess(self.feedback.attempt_id, level)
        self.correction.body.addWidget(label(
            f"Note retenue après auto-évaluation : {round(score * 100)} %. "
            "Le calendrier de révision a été ajusté.", "Muted"))
        self.progress_changed.emit()

    def _next(self) -> None:
        self.feedback = None
        self.index += 1
        if self.index >= len(self.items):
            # D'autres questions ont pu être attribuées entre-temps (déverrouillage).
            self.items = self.ctx.learning.pending_items()
            self.index = 0
            if not self.items:
                self._show_current()
                self.finished.emit()
                return
        self._show_current()

