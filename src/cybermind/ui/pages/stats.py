"""Statistiques détaillées : réussite, temps, maîtrise par domaine et par niveau, compétences, succès."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout

from cybermind.core.catalog import DOMAINS, LEVELS
from cybermind.services.achievements import ACHIEVEMENTS
from cybermind.ui.widgets.common import Card, DailyChart, HBarChart, P, Page, Tile, clear_layout, label


class StatsPage(Page):
    def __init__(self, ctx) -> None:
        super().__init__("Statistiques", "Tes progrès mesurés dans le temps.")
        self.ctx = ctx
        tiles = QHBoxLayout()
        self.t_answered = Tile("Questions répondues")
        self.t_rate = Tile("Score moyen", color=P.success)
        self.t_split = Tile("Correct / partiel / incorrect")
        self.t_time = Tile("Temps moyen par question")
        self.t_streak = Tile("Série actuelle", color=P.warning)
        for t in (self.t_answered, self.t_rate, self.t_split, self.t_time, self.t_streak):
            tiles.addWidget(t)
        self.layout_.addLayout(tiles)

        daily = Card("Activité des 30 derniers jours")
        daily.body.addWidget(label("Colonnes : réponses par jour · courbe : score moyen du jour", "Muted"))
        self.daily = DailyChart()
        daily.body.addWidget(self.daily)
        self.layout_.addWidget(daily)

        mid = QHBoxLayout()
        dom = Card("Maîtrise par domaine")
        self.dom_chart = HBarChart()
        dom.body.addWidget(self.dom_chart)
        lvl = Card("Score moyen par niveau")
        self.lvl_chart = HBarChart()
        lvl.body.addWidget(self.lvl_chart)
        mid.addWidget(dom, 1)
        mid.addWidget(lvl, 1)
        self.layout_.addLayout(mid)

        low = QHBoxLayout()
        self.skills = Card("Compétences")
        self.skills_body = QVBoxLayout()
        self.skills.body.addLayout(self.skills_body)
        self.ach = Card("Succès")
        self.ach_grid = QGridLayout()
        self.ach.body.addLayout(self.ach_grid)
        low.addWidget(self.skills, 1)
        low.addWidget(self.ach, 1)
        self.layout_.addLayout(low)
        self.layout_.addStretch(1)

    def refresh(self) -> None:
        now = self.ctx.learning.clock.now()
        levels = self.ctx.learning.domain_levels()
        o = self.ctx.stats.overview(now, levels, self.ctx.settings.get("active_domains"), days=30)
        self.t_answered.set(str(o.answered))
        self.t_rate.set(f"{round(o.success_rate * 100)} %" if o.answered else "—")
        self.t_split.set(f"{o.correct} / {o.partial} / {o.incorrect}")
        self.t_time.set(f"{int(o.avg_time_s // 60)} min {int(o.avg_time_s % 60):02d}" if o.answered else "—")
        self.t_streak.set(f"{o.streak} j")
        self.daily.set(o.daily_series)
        self.dom_chart.set([
            (f"{DOMAINS[c].icon}  {DOMAINS[c].short}", info["mastery"], DOMAINS[c].color,
             f"{round(info['mastery'] * 100)} %") for c, info in o.per_domain.items()])
        self.lvl_chart.set([
            (f"{lvl}. {LEVELS[lvl]}", info["rate"], P.violet,
             f"{round(info['rate'] * 100)} % · {info['answered']}") for lvl, info in o.per_level.items()])

        clear_layout(self.skills_body)
        self.skills_body.addWidget(label("ACQUISES", "Kicker"))
        self.skills_body.addWidget(label(", ".join(o.skills_acquired) or "Pas encore : il faut des rappels réussis "
                                         "espacés dans le temps.", "Muted"))
        self.skills_body.addWidget(label("À RENFORCER", "Kicker"))
        self.skills_body.addWidget(label(", ".join(o.skills_to_improve) or "Rien à signaler.", "Muted"))
        self.skills_body.addWidget(label(f"Révisions dues : {o.due_now} maintenant · {o.due_week} dans les 7 jours · "
                                         f"{o.acquired} notion(s) acquise(s)", "Muted"))

        clear_layout(self.ach_grid)
        unlocked = {code: when for code, _t, _d, when in o.achievements}
        for i, (code, (title, desc)) in enumerate(ACHIEVEMENTS.items()):
            got = code in unlocked
            txt = label(f"{'🏆' if got else '🔒'}  {title}", wrap=False)
            txt.setStyleSheet(f"color: {P.text if got else P.muted}; font-weight: 600;")
            sub = label(desc + (f" · {unlocked[code]:%d/%m/%Y}" if got else ""), "Muted")
            box = QVBoxLayout()
            box.addWidget(txt)
            box.addWidget(sub)
            self.ach_grid.addLayout(box, i // 2, i % 2)
