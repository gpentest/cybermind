"""Widgets réutilisables : cartes, tuiles, graphiques QPainter (sans QtCharts)."""
from __future__ import annotations

import datetime as dt
import html

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from cybermind.ui.theme import palette

P = palette("dark")


def esc(text: object) -> str:
    """Échappe un texte destiné à un QLabel en RichText (le contenu n'est jamais interprété comme HTML)."""
    return html.escape(str(text or ""), quote=False).replace("\n", "<br>")


def label(text: str = "", name: str | None = None, wrap: bool = True, rich: bool = False) -> QLabel:
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    lab.setTextFormat(Qt.TextFormat.RichText if rich else Qt.TextFormat.PlainText)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lab


def code_block(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setObjectName("Code")
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.TextFormat.PlainText)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lab


def round_pen(color, width: float) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            w = item.widget()
            w.hide()  # masqué tout de suite : deleteLater n'agit qu'au prochain tour de boucle
            w.setParent(None)
            w.deleteLater()
        elif item.layout():
            clear_layout(item.layout())


class Card(QFrame):
    def __init__(self, title: str | None = None, highlight: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CardHighlight" if highlight else "Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 18, 20, 18)
        self.body.setSpacing(10)
        if title:
            self.body.addWidget(label(title, "SectionTitle"))


class Tile(Card):
    def __init__(self, caption: str, value: str = "—", color: str | None = None) -> None:
        super().__init__()
        self.value = label(value, "TileValue", wrap=False)
        if color:
            self.value.setStyleSheet(f"color: {color};")
        self.caption = label(caption, "TileLabel")
        self.body.addWidget(self.value)
        self.body.addWidget(self.caption)

    def set(self, value: str, caption: str | None = None) -> None:
        self.value.setText(value)
        if caption is not None:
            self.caption.setText(caption)


class Page(QScrollArea):
    """Page défilante avec en-tête titre + sous-titre."""

    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        inner.setObjectName("Root")
        self.setWidget(inner)
        self.layout_ = QVBoxLayout(inner)
        self.layout_.setContentsMargins(36, 28, 36, 28)
        self.layout_.setSpacing(18)
        self.title = label(title, "PageTitle")
        self.subtitle = label(subtitle, "PageSubtitle")
        self.layout_.addWidget(self.title)
        if subtitle:
            self.layout_.addWidget(self.subtitle)

    def refresh(self) -> None:  # surchargé par les pages
        pass


class ProgressRing(QWidget):
    """Anneau de progression (ex. questions du jour)."""

    def __init__(self, size: int = 120) -> None:
        super().__init__()
        self.setFixedSize(size, size)
        self.value, self.maximum, self.text, self.caption = 0, 10, "0/10", "aujourd'hui"

    def set(self, value: int, maximum: int, text: str | None = None, caption: str | None = None) -> None:
        self.value, self.maximum = value, max(1, maximum)
        self.text = text if text is not None else f"{value}/{maximum}"
        if caption is not None:
            self.caption = caption
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(8, 8, self.width() - 16, self.height() - 16)
        p.setPen(round_pen(QColor(P.border), 10))
        p.drawArc(r, 0, 360 * 16)
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        grad.setColorAt(0, QColor(P.accent))
        grad.setColorAt(1, QColor(P.violet))
        p.setPen(round_pen(QBrush(grad), 10))
        span = int(-360 * 16 * min(1.0, self.value / self.maximum))
        p.drawArc(r, 90 * 16, span)
        p.setPen(QColor(P.text))
        f = QFont(self.font())
        f.setPointSize(16)
        f.setBold(True)
        p.setFont(f)
        p.drawText(r.adjusted(0, -10, 0, -10), Qt.AlignmentFlag.AlignCenter, self.text)
        f.setPointSize(8)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(P.muted))
        p.drawText(r.adjusted(0, 26, 0, 26), Qt.AlignmentFlag.AlignCenter, self.caption)
        p.end()


class LevelMeter(QWidget):
    """Six segments : niveaux validés (pleins), niveau en cours (contour), niveaux à venir."""

    def __init__(self, color: str = P.accent) -> None:
        super().__init__()
        self.color = QColor(color)
        self.achieved, self.working, self.progress = 0, 1, 0.0
        self.setMinimumHeight(14)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set(self, achieved: int, working: int, progress: float = 0.0) -> None:
        self.achieved, self.working, self.progress = achieved, working, max(0.0, min(1.0, progress))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gap, n = 6, 6
        w = (self.width() - gap * (n - 1)) / n
        for i in range(n):
            lvl = i + 1
            r = QRectF(i * (w + gap), 2, w, self.height() - 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(P.border))
            p.drawRoundedRect(r, 4, 4)
            if lvl <= self.achieved:
                p.setBrush(self.color)
                p.drawRoundedRect(r, 4, 4)
            elif lvl == self.working:
                c = QColor(self.color)
                c.setAlphaF(0.85)
                p.setBrush(c)
                p.drawRoundedRect(QRectF(r.x(), r.y(), r.width() * self.progress, r.height()), 4, 4)
        p.end()


class HBarChart(QWidget):
    """Barres horizontales (maîtrise / réussite par domaine)."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[tuple[str, float, str, str]] = []  # (libellé, valeur 0..1, couleur, texte droite)
        self.setMinimumHeight(60)

    def set(self, rows: list[tuple[str, float, str, str]]) -> None:
        self.rows = rows
        self.setMinimumHeight(34 * max(1, len(rows)) + 8)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        lw, rw = 170, 70
        for i, (name, value, color, right) in enumerate(self.rows):
            y = 6 + i * 34
            p.setPen(QColor(P.text))
            p.drawText(QRectF(0, y, lw - 10, 22), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
            track = QRectF(lw, y + 6, max(10, self.width() - lw - rw), 10)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(P.border))
            p.drawRoundedRect(track, 5, 5)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(track.x(), track.y(), track.width() * max(0.0, min(1.0, value)), 10), 5, 5)
            p.setPen(QColor(P.muted))
            p.drawText(QRectF(self.width() - rw + 8, y, rw - 8, 22),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, right)
        p.end()


class DailyChart(QWidget):
    """Colonnes = nombre de réponses par jour ; courbe = score moyen."""

    def __init__(self) -> None:
        super().__init__()
        self.series: list[tuple[dt.date, int, float]] = []
        self.setMinimumHeight(200)

    def set(self, series: list[tuple[dt.date, int, float]]) -> None:
        self.series = series
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        left, bottom, top = 30, 24, 10
        h = self.height() - bottom - top
        w = self.width() - left - 10
        p.setPen(QPen(QColor(P.border), 1))
        for k in range(0, 11, 5):
            y = top + h - h * k / 10
            p.drawLine(QPointF(left, y), QPointF(left + w, y))
            p.setPen(QColor(P.muted))
            p.drawText(QRectF(0, y - 8, left - 6, 16), Qt.AlignmentFlag.AlignRight, str(k))
            p.setPen(QPen(QColor(P.border), 1))
        if not self.series:
            p.end()
            return
        n = len(self.series)
        step = w / n
        maxv = max(10, max(c for _, c, _ in self.series))
        path = QPainterPath()
        started = False
        for i, (day, count, score) in enumerate(self.series):
            x = left + i * step
            bh = h * count / maxv
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(8, 124, 255, 170))
            p.drawRoundedRect(QRectF(x + step * 0.18, top + h - bh, step * 0.64, bh), 3, 3)
            if count:
                pt = QPointF(x + step / 2, top + h - h * score)
                if started:
                    path.lineTo(pt)
                else:
                    path.moveTo(pt)
                    started = True
            if i % max(1, n // 6) == 0 or i == n - 1:
                p.setPen(QColor(P.muted))
                p.drawText(QRectF(x - 10, top + h + 4, step + 20, 16), Qt.AlignmentFlag.AlignCenter,
                           day.strftime("%d/%m"))
        p.setPen(QPen(QColor(P.accent), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.end()


def domain_badge(code: str) -> QLabel:
    from cybermind.core.catalog import DOMAINS
    d = DOMAINS[code]
    lab = QLabel(f"{d.icon}  {d.short}")
    lab.setStyleSheet(f"color: {d.color}; border: 1px solid {d.color}; border-radius: 10px; padding: 3px 10px;"
                      "font-weight: 600; font-size: 12px;")
    lab.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return lab


def pill(text: str, color: str = P.muted) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet(f"color: {color}; background: rgba(255,255,255,0.04); border-radius: 10px; padding: 3px 10px;"
                      "font-size: 12px;")
    lab.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return lab


def row(*widgets, stretch: bool = True) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(8)
    for w in widgets:
        lay.addWidget(w)
    if stretch:
        lay.addStretch(1)
    return lay
