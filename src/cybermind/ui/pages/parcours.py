"""Parcours : les 6 niveaux de chaque domaine, avec les conditions de validation."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QPushButton, QVBoxLayout, QWidget

from cybermind.core.app_context import AppContext
from cybermind.core.catalog import DOMAINS, LEVEL_GOALS, LEVELS
from cybermind.learning.levels import MASTERY_THRESHOLD
from cybermind.ui.widgets.common import Card, P, Page, clear_layout, label


class ParcoursPage(Page):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Parcours", "Un niveau se valide par la maîtrise démontrée dans le temps, pas par le "
                                     "nombre de bonnes réponses.")
        self.ctx = ctx
        self.selected = "linux"
        chips = QHBoxLayout()
        self.chips: dict[str, QPushButton] = {}
        for code, d in DOMAINS.items():
            b = QPushButton(f"{d.icon}  {d.short}")
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, c=code: self._select(c))
            chips.addWidget(b)
            self.chips[code] = b
        chips.addStretch(1)
        self.layout_.addLayout(chips)
        self.header = Card()
        self.layout_.addWidget(self.header)
        self.levels_box = QVBoxLayout()
        self.levels_box.setSpacing(12)
        holder = QWidget()
        holder.setLayout(self.levels_box)
        self.layout_.addWidget(holder)
        rules = Card("Comment fonctionne la progression ?")
        rules.body.addWidget(label(
            f"• Une question est considérée maîtrisée quand son indice de maîtrise dépasse {round(MASTERY_THRESHOLD * 100)} % : "
            "il combine les réussites espacées dans le temps, l'intervalle de révision atteint et la dernière note.\n"
            "• Une question difficile n'est jamais acquise après une seule réussite : plus le niveau est élevé, plus "
            "il faut de rappels réussis espacés.\n"
            "• Un niveau est validé quand assez de questions de ce niveau sont maîtrisées ET que les niveaux "
            "inférieurs sont validés.\n"
            "• Le moteur adaptatif propose surtout ton niveau de travail, parfois un niveau au-dessus si tu réussis "
            "très bien, ou en dessous en cas de difficulté.", "Muted"))
        self.layout_.addWidget(rules)
        self.layout_.addStretch(1)

    def _select(self, code: str) -> None:
        self.selected = code
        self.refresh()

    def refresh(self) -> None:
        for code, b in self.chips.items():
            b.setChecked(code == self.selected)
        d = DOMAINS[self.selected]
        levels = self.ctx.learning.domain_levels()
        lv = levels.get(self.selected)
        counts = self.ctx.stats.bank_counts()[self.selected]
        active = self.selected in self.ctx.settings.get("active_domains")
        clear_layout(self.header.body)
        t = label(f"{d.icon}  {d.name}", "SectionTitle")
        t.setStyleSheet(f"color: {d.color}; font-size: 20px;")
        self.header.body.addWidget(t)
        achieved = lv.achieved if lv else 0
        working = lv.working if lv else 1
        self.header.body.addWidget(label(
            (f"Niveau validé : {LEVELS[achieved]} ({achieved}/6)" if achieved else "Aucun niveau validé pour l'instant")
            + f" · niveau de travail : {LEVELS[working]}"
            + ("" if active else " · domaine désactivé dans les paramètres"), "Muted"))

        clear_layout(self.levels_box)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        for i, lvl in enumerate(range(1, 7)):
            done, need = lv.per_level.get(lvl, (0, 1)) if lv else (0, 1)
            card = Card()
            if lvl <= achieved:
                state, color = "✔ Validé", P.success
            elif lvl == working:
                state, color = "◐ En cours", P.accent
            else:
                state, color = "○ À venir", P.muted
            head = QHBoxLayout()
            name = label(f"{lvl}. {LEVELS[lvl]}", "SectionTitle", wrap=False)
            st = label(state, wrap=False)
            st.setStyleSheet(f"color: {color}; font-weight: 600;")
            head.addWidget(name)
            head.addStretch(1)
            head.addWidget(st)
            card.body.addLayout(head)
            card.body.addWidget(label(LEVEL_GOALS[lvl], "Muted"))
            bar = QProgressBar()
            bar.setRange(0, max(1, need))
            bar.setValue(min(done, need))
            bar.setTextVisible(False)
            card.body.addWidget(bar)
            card.body.addWidget(label(f"{done}/{need} question(s) maîtrisée(s) requise(s) · {counts.get(lvl, 0)} "
                                      "question(s) disponibles", "Muted"))
            if lvl == 6:
                card.body.addWidget(label("Missions professionnelles : analyse, méthode, priorisation et décision.",
                                          "Muted"))
            grid.addWidget(card, i // 3, i % 3)
        self.levels_box.addLayout(grid)
