"""Historique : toutes les réponses, filtrables, avec la correction de chacune."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from cybermind.core.catalog import DOMAINS, LEVELS, VERDICT_LABELS
from cybermind.evaluation.evaluator import CriterionResult, Evaluation
from cybermind.ui.theme import VERDICT_COLORS
from cybermind.ui.widgets.answer import correction_card
from cybermind.ui.widgets.common import Card, Page, clear_layout, code_block, label


class HistoryPage(Page):
    def __init__(self, ctx) -> None:
        super().__init__("Historique", "Retrouve chaque question, ta réponse et la correction complète.")
        self.ctx = ctx
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher dans les énoncés…")
        self.search.setMaxLength(100)
        self.search.returnPressed.connect(self.refresh)
        self.domain = QComboBox()
        self.domain.addItem("Tous les domaines", None)
        for code, d in DOMAINS.items():
            self.domain.addItem(f"{d.icon}  {d.short}", code)
        self.verdict = QComboBox()
        self.verdict.addItem("Tous les résultats", None)
        for k, v in VERDICT_LABELS.items():
            self.verdict.addItem(v, k)
        self.domain.currentIndexChanged.connect(self.refresh)
        self.verdict.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.search, 2)
        filters.addWidget(self.domain, 1)
        filters.addWidget(self.verdict, 1)
        self.layout_.addLayout(filters)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Date", "Domaine", "Niveau", "Question", "Résultat"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(280)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for c in (0, 1, 2, 4):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.table.currentCellChanged.connect(lambda r, *_: self._show(r))
        self.layout_.addWidget(self.table)
        self.detail_holder = QWidget()
        self.detail = QVBoxLayout(self.detail_holder)
        self.detail.setContentsMargins(0, 0, 0, 0)
        self.layout_.addWidget(self.detail_holder)
        self.layout_.addStretch(1)
        self.attempts = []

    def refresh(self) -> None:
        self.attempts = self.ctx.stats.history(limit=300, domain=self.domain.currentData(),
                                               verdict=self.verdict.currentData(),
                                               search=self.search.text().strip() or None)
        self.table.setRowCount(len(self.attempts))
        for r, a in enumerate(self.attempts):
            q = a.question
            cells = [f"{a.answered_at:%d/%m/%Y %H:%M}", DOMAINS[q.category_code].short, f"{q.level} · {LEVELS[q.level]}",
                     q.prompt.replace("\n", " "), f"{VERDICT_LABELS[a.verdict]} ({round(a.score * 100)} %)"]
            for c, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if c == 4:
                    it.setForeground(QColor(VERDICT_COLORS[a.verdict]))
                if c == 3:
                    it.setToolTip(q.prompt)
                self.table.setItem(r, c, it)
        clear_layout(self.detail)
        if not self.attempts:
            self.detail.addWidget(label("Aucune réponse ne correspond aux filtres.", "Muted"))

    def _show(self, r: int) -> None:
        clear_layout(self.detail)
        if r < 0 or r >= len(self.attempts):
            return
        a = self.attempts[r]
        q = a.question
        spec = q.evaluation_spec()
        card = Card()
        card.body.addWidget(label(q.prompt, "SectionTitle"))
        if q.context:
            card.body.addWidget(code_block(q.context))
        if isinstance(a.response, str) and a.response:
            card.body.addWidget(label("TA RÉPONSE", "Kicker"))
            card.body.addWidget(label(a.response))
        self.detail.addWidget(card)
        details = a.details or {}
        missing = set(details.get("missing", []))
        criteria = [CriterionResult(c["label"], float(c.get("weight", 1)), c["label"] not in missing)
                    for c in spec.get("rubric", [])]
        ev = Evaluation(a.score, a.verdict, list(details.get("feedback", [])), criteria)
        self.detail.addWidget(correction_card(
            ev, expected=q.expected, explanation=q.explanation, choices=spec.get("choices"), response=a.response,
            example=q.example, command=q.command, pitfall=q.pitfall, followup=q.followup, exercise=q.exercise,
            sources=q.sources, extra=f"Temps de réponse : {int(a.elapsed_s)} s"
            + (" · auto-évaluation prise en compte" if a.self_score is not None else "")))

