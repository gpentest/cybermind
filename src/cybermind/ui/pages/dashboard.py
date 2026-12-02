"""Tableau de bord : progression du jour, niveaux, points forts/faibles, révisions."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from cybermind.core.app_context import AppContext
from cybermind.core.catalog import DOMAINS, LEVELS
from cybermind.ui.widgets.common import Card, LevelMeter, P, Page, ProgressRing, Tile, clear_layout, label


def _greeting(hour: int) -> str:
    return "Bonjour" if 5 <= hour < 18 else "Bonsoir"


class DashboardPage(Page):
    start_session = Signal()
    open_page = Signal(str)

    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Tableau de bord")
        self.ctx = ctx
        self.title.hide()

        banner = Card(highlight=True)
        top = QHBoxLayout()
        left = QVBoxLayout()
        self.hello = label("", "PageTitle")
        self.hello_sub = label("", "PageSubtitle")
        left.addWidget(label("THINK. UNDERSTAND. MASTER.", "Kicker"))
        left.addWidget(self.hello)
        left.addWidget(self.hello_sub)
        btns = QHBoxLayout()
        self.go = QPushButton("Commencer mes questions")
        self.go.setObjectName("Primary")
        self.go.clicked.connect(self.start_session.emit)
        lab_btn = QPushButton("Ouvrir le Lab")
        lab_btn.clicked.connect(lambda: self.open_page.emit("lab"))
        btns.addWidget(self.go)
        btns.addWidget(lab_btn)
        btns.addStretch(1)
        left.addSpacing(6)
        left.addLayout(btns)
        top.addLayout(left, 1)
        self.ring = ProgressRing(130)
        top.addWidget(self.ring)
        banner.body.addLayout(top)
        self.layout_.addWidget(banner)

        tiles = QHBoxLayout()
        self.t_level = Tile("Niveau global", color=P.accent)
        self.t_streak = Tile("Série de jours actifs", color=P.warning)
        self.t_rate = Tile("Taux de réussite", color=P.success)
        self.t_due = Tile("Révisions dues", color=P.violet)
        self.t_acq = Tile("Notions acquises")
        for t in (self.t_level, self.t_streak, self.t_rate, self.t_due, self.t_acq):
            tiles.addWidget(t)
        self.layout_.addLayout(tiles)

        mid = QHBoxLayout()
        self.domains_card = Card("Progression par domaine")
        self.domains_grid = QGridLayout()
        self.domains_grid.setHorizontalSpacing(14)
        self.domains_grid.setVerticalSpacing(10)
        self.domains_card.body.addLayout(self.domains_grid)
        self.domains_card.body.addStretch(1)
        mid.addWidget(self.domains_card, 3)
        side = QVBoxLayout()
        self.focus_card = Card("Points forts / à travailler")
        self.focus_body = QVBoxLayout()
        self.focus_card.body.addLayout(self.focus_body)
        self.next_card = Card("Prochaines révisions")
        self.next_body = QVBoxLayout()
        self.next_card.body.addLayout(self.next_body)
        side.addWidget(self.focus_card)
        side.addWidget(self.next_card)
        side.addStretch(1)
        holder = QWidget()
        holder.setLayout(side)
        mid.addWidget(holder, 2)
        self.layout_.addLayout(mid)
        self.layout_.addStretch(1)

    def refresh(self) -> None:
        now = self.ctx.learning.clock.now()
        st = self.ctx.learning.today_status()
        pending = len(self.ctx.learning.pending_items())
        cfg = self.ctx.settings.all()
        name = cfg.get("user_name") or ""
        self.hello.setText(f"{_greeting(now.hour)}{' ' + name if name else ''} 👋")
        if pending:
            self.hello_sub.setText(f"{pending} question(s) t'attendent. Prends quelques minutes pour progresser.")
            self.go.setEnabled(True)
            self.go.setText(f"Répondre ({pending})")
        elif st["remaining"]:
            self.hello_sub.setText(f"Encore {st['remaining']} question(s) possibles aujourd'hui : elles arriveront "
                                   "à ton prochain déverrouillage.")
            self.go.setEnabled(False)
            self.go.setText("Aucune question en attente")
        else:
            self.hello_sub.setText("Objectif quotidien atteint. Bravo, la régularité est la clé de la maîtrise.")
            self.go.setEnabled(False)
            self.go.setText("Objectif atteint ✔")
        self.ring.set(st["answered"], st["limit"], caption="aujourd'hui")

        levels = self.ctx.learning.domain_levels()
        active = cfg["active_domains"]
        o = self.ctx.stats.overview(now, levels, active, days=14)
        self.t_level.set(f"{o.global_level}/6", f"Niveau global · {LEVELS.get(max(1, o.global_level), '')}"
                         if o.global_level else "Niveau global · en cours d'évaluation")
        self.t_streak.set(f"{o.streak} j", "Série de jours actifs")
        self.t_rate.set(f"{round(o.success_rate * 100)} %" if o.answered else "—", f"Taux de réussite ({o.answered} réponses)")
        self.t_due.set(str(o.due_now), f"Révisions dues · {o.due_week} cette semaine")
        self.t_acq.set(str(o.acquired), "Notions acquises (mémorisées durablement)")

        clear_layout(self.domains_grid)
        for r, code in enumerate(c for c in DOMAINS if c in active):
            d = DOMAINS[code]
            info = o.per_domain[code]
            name_lab = label(f"{d.icon}  {d.short}", wrap=False)
            name_lab.setStyleSheet(f"color: {d.color}; font-weight: 600;")
            meter = LevelMeter(d.color)
            lv = levels.get(code)
            done, need = lv.per_level.get(lv.working, (0, 1)) if lv else (0, 1)
            prog = done / max(1, need)
            meter.set(info["achieved"], info["working"], prog)
            status = label(f"Niv. {info['achieved']} validé · travaille le niv. {info['working']}"
                           if info["achieved"] else f"Travaille le niveau {info['working']}", "Muted", wrap=False)
            self.domains_grid.addWidget(name_lab, r, 0)
            self.domains_grid.addWidget(meter, r, 1)
            self.domains_grid.addWidget(status, r, 2)
        self.domains_grid.setColumnStretch(1, 1)

        clear_layout(self.focus_body)
        if o.strong_domains or o.weak_domains:
            for code in o.strong_domains:
                self.focus_body.addWidget(label(f"▲ {DOMAINS[code].short} — {round(o.per_domain[code]['rate'] * 100)} %",
                                                wrap=False))
            for code in o.weak_domains:
                w = label(f"▼ {DOMAINS[code].short} — {round(o.per_domain[code]['rate'] * 100)} %", wrap=False)
                w.setStyleSheet(f"color: {P.warning};")
                self.focus_body.addWidget(w)
        else:
            self.focus_body.addWidget(label("Réponds à quelques questions par domaine pour voir apparaître "
                                            "tes points forts et tes axes de progrès.", "Muted"))
        if o.skills_to_improve:
            self.focus_body.addWidget(label("À renforcer : " + ", ".join(o.skills_to_improve[:4]), "Muted"))

        clear_layout(self.next_body)
        if o.upcoming:
            for due, _qid, prompt in o.upcoming[:5]:
                short = prompt if len(prompt) < 70 else prompt[:67] + "…"
                self.next_body.addWidget(label(f"{due:%d/%m} · {short}", "Muted"))
        else:
            self.next_body.addWidget(label("Aucune révision programmée pour l'instant.", "Muted"))
