"""Saisie d'une réponse (tous formats) et affichage de la correction détaillée."""
from __future__ import annotations

import random
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QRadioButton, QVBoxLayout, QWidget)

from cybermind.core.catalog import VERDICT_LABELS
from cybermind.evaluation.evaluator import Evaluation
from cybermind.ui.theme import VERDICT_COLORS
from cybermind.ui.widgets.common import Card, P, code_block, esc, label

PLACEHOLDERS = {
    "text": "Ta réponse (commande, mot-clé, valeur…)",
    "numeric": "Ta réponse (nombre)",
    "rubric": "Rédige ta réponse : démarche, justification, précautions…",
}


class ChoiceRow(QWidget):
    """Bouton + libellé qui passe à la ligne (QRadioButton ne sait pas renvoyer le texte à la ligne)."""

    def __init__(self, button, text: str) -> None:
        super().__init__()
        self.button = button
        self.setObjectName("ChoiceRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(6)
        lay.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        self.text = QLabel(text)
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.TextFormat.PlainText)
        lay.addWidget(self.text, 1)

    def mousePressEvent(self, event) -> None:
        if self.button.isEnabled():
            if isinstance(self.button, QRadioButton):
                self.button.setChecked(True)
            else:
                self.button.toggle()
        super().mousePressEvent(event)


class AnswerInput(QWidget):
    """Widget de saisie. Les choix des QCM sont **mélangés** à l'affichage ; ``response()``
    renvoie toujours les indices d'origine attendus par le moteur de correction."""

    changed = Signal()
    submitted = Signal()

    def __init__(self, fmt: str, choices: list[dict] | None = None, rng: random.Random | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.fmt = fmt
        self.choices = choices or []
        self.order = list(range(len(self.choices)))
        (rng or random.Random()).shuffle(self.order)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.buttons: list[QRadioButton | QCheckBox] = []
        self.editor: QLineEdit | QPlainTextEdit | None = None
        if fmt in ("single", "multiple"):
            group = QButtonGroup(self)
            group.setExclusive(fmt == "single")
            for pos, idx in enumerate(self.order):
                btn: QRadioButton | QCheckBox = QRadioButton() if fmt == "single" else QCheckBox()
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.toggled.connect(lambda _=False: self.changed.emit())
                group.addButton(btn, pos)
                lay.addWidget(ChoiceRow(btn, f"{chr(65 + pos)}.  {self.choices[idx]['text']}"))
                self.buttons.append(btn)
            if fmt == "multiple":
                lay.addWidget(label("Plusieurs réponses possibles.", "Muted"))
        elif fmt == "rubric":
            self.editor = QPlainTextEdit()
            self.editor.setPlaceholderText(PLACEHOLDERS["rubric"])
            self.editor.setMinimumHeight(180)
            self.editor.textChanged.connect(self._count)
            self.counter = label("0 mot", "Muted")
            lay.addWidget(self.editor)
            lay.addWidget(self.counter, alignment=Qt.AlignmentFlag.AlignRight)
        else:
            self.editor = QLineEdit()
            self.editor.setPlaceholderText(PLACEHOLDERS.get(fmt, ""))
            self.editor.setMaxLength(2000)
            self.editor.textChanged.connect(lambda _: self.changed.emit())
            self.editor.returnPressed.connect(self.submitted.emit)
            lay.addWidget(self.editor)

    def _count(self) -> None:
        n = len(self.editor.toPlainText().split())
        self.counter.setText(f"{n} mot{'s' if n > 1 else ''}")
        self.changed.emit()

    def has_answer(self) -> bool:
        if self.buttons:
            return any(b.isChecked() for b in self.buttons)
        text = self.editor.toPlainText() if isinstance(self.editor, QPlainTextEdit) else self.editor.text()
        return bool(text.strip())

    def response(self) -> Any:
        if self.fmt == "single":
            for pos, b in enumerate(self.buttons):
                if b.isChecked():
                    return self.order[pos]
            return None
        if self.fmt == "multiple":
            return sorted(self.order[pos] for pos, b in enumerate(self.buttons) if b.isChecked())
        text = self.editor.toPlainText() if isinstance(self.editor, QPlainTextEdit) else self.editor.text()
        return text.strip()[:20000]

    def lock(self) -> None:
        for b in self.buttons:
            b.setEnabled(False)
        if self.editor:
            self.editor.setReadOnly(True)

    def focus(self) -> None:
        if self.editor:
            self.editor.setFocus()
        elif self.buttons:
            self.buttons[0].setFocus()


def verdict_banner(evaluation: Evaluation, score: float | None = None) -> QLabel:
    color = VERDICT_COLORS[evaluation.verdict]
    icon = {"correct": "✔", "partial": "◐", "incorrect": "✘"}[evaluation.verdict]
    pct = round(100 * (evaluation.score if score is None else score))
    lab = QLabel(f"{icon}  {VERDICT_LABELS[evaluation.verdict]}  ·  {pct} %")
    lab.setStyleSheet(f"color: {color}; font-size: 20px; font-weight: 700; padding: 6px 0;")
    return lab


def section(title: str, body: str, color: str | None = None) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 4, 0, 4)
    lay.setSpacing(4)
    head = label(title.upper(), "Kicker")
    if color:
        head.setStyleSheet(f"color: {color};")
    lay.addWidget(head)
    lay.addWidget(label(body))
    return w


def choices_review(choices: list[dict], order: list[int], response: Any) -> QWidget:
    """Chaque proposition : bonne/mauvaise, cochée ou non, et pourquoi."""
    selected = set(response if isinstance(response, list) else [response] if response is not None else [])
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lay.addWidget(label("ANALYSE DES PROPOSITIONS", "Kicker"))
    for pos, idx in enumerate(order):
        c = choices[idx]
        good = bool(c.get("correct"))
        picked = idx in selected
        mark = "✔" if good else "✘"
        color = VERDICT_COLORS["correct"] if good else (VERDICT_COLORS["incorrect"] if picked else P.muted)
        tag = "  · ta réponse" if picked else ""
        text = (f"<span style='color:{color}; font-weight:600'>{mark} {chr(65 + pos)}. {esc(c['text'])}</span>"
                f"<span style='color:{P.accent}'>{tag}</span>")
        if c.get("why"):
            text += f"<br><span style='color:{P.muted}'>{esc(c['why'])}</span>"
        lay.addWidget(label(text, rich=True))
    return w


def correction_card(evaluation: Evaluation, *, expected: str = "", explanation: str = "", choices: list[dict] | None = None,
                    order: list[int] | None = None, response: Any = None, example: str = "", command: str = "",
                    pitfall: str = "", followup: str = "", exercise: str = "", sources: list[str] | None = None,
                    score: float | None = None, extra: str = "") -> Card:
    card = Card()
    card.body.addWidget(verdict_banner(evaluation, score))
    for fb in evaluation.feedback:
        card.body.addWidget(label(fb, "Muted"))
    if evaluation.criteria:
        crit = QWidget()
        cl = QVBoxLayout(crit)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addWidget(label("CRITÈRES D'ÉVALUATION", "Kicker"))
        for c in evaluation.criteria:
            color = VERDICT_COLORS["correct"] if c.met else VERDICT_COLORS["incorrect"]
            txt = f"<span style='color:{color}'>{'✔' if c.met else '✘'}</span> {esc(c.label)}"
            if not c.met:
                txt += f" <span style='color:{P.muted}'>— élément manquant</span>"
            cl.addWidget(label(txt, rich=True))
        card.body.addWidget(crit)
    if expected:
        card.body.addWidget(section("Réponse attendue" if not evaluation.criteria else "Exemple de réponse complète",
                                    expected, VERDICT_COLORS["correct"]))
    if choices:
        card.body.addWidget(choices_review(choices, order or list(range(len(choices))), response))
    if explanation:
        card.body.addWidget(section("Pourquoi — détail technique", explanation))
    if example:
        card.body.addWidget(section("Exemple réel", example))
    if command:
        card.body.addWidget(label("COMMANDE / CONFIGURATION", "Kicker"))
        card.body.addWidget(code_block(command))
    if pitfall:
        card.body.addWidget(section("Erreur fréquente", pitfall, P.warning))
    if exercise:
        card.body.addWidget(section("Exercice complémentaire", exercise, P.violet))
    if followup:
        card.body.addWidget(section("Pour aller plus loin", followup, P.accent))
    if sources:
        card.body.addWidget(section("Sources", " · ".join(sources)))
    if extra:
        card.body.addWidget(label(extra, "Muted"))
    return card


def self_assessment_bar(callback) -> QWidget:
    """Après lecture de la correction d'une question ouverte, l'utilisateur s'auto-évalue."""
    from PySide6.QtWidgets import QPushButton
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.addWidget(label("Après lecture de la correction, ta réponse contenait l'essentiel ?", "Muted"), 1)
    buttons = []
    for key, text in (("yes", "Oui"), ("partly", "En partie"), ("no", "Non")):
        b = QPushButton(text)
        b.setObjectName("Chip")
        b.clicked.connect(lambda _=False, k=key: (callback(k), [x.setEnabled(False) for x in buttons]))
        buttons.append(b)
        lay.addWidget(b)
    return w
