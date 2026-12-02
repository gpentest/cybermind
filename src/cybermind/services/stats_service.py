"""Statistiques et historique (lecture seule)."""
from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import selectinload

from cybermind.core.catalog import DOMAINS
from cybermind.database.engine import Database
from cybermind.database.models import Achievement, Attempt, Question, ReviewSchedule, SessionEvent
from cybermind.learning.levels import DomainLevel, global_level
from cybermind.learning.srs import ReviewState, is_acquired
from cybermind.services.achievements import ACHIEVEMENTS, streak


@dataclass
class Overview:
    answered: int = 0
    correct: int = 0
    partial: int = 0
    incorrect: int = 0
    success_rate: float = 0.0
    avg_time_s: float = 0.0
    streak: int = 0
    due_now: int = 0
    due_week: int = 0
    acquired: int = 0
    global_level: int = 0
    per_domain: dict[str, dict] = field(default_factory=dict)
    per_level: dict[int, dict] = field(default_factory=dict)
    strong_domains: list[str] = field(default_factory=list)
    weak_domains: list[str] = field(default_factory=list)
    skills_acquired: list[str] = field(default_factory=list)
    skills_to_improve: list[str] = field(default_factory=list)
    daily_series: list[tuple[dt.date, int, float]] = field(default_factory=list)  # (jour, réponses, score moyen)
    achievements: list[tuple[str, str, str, dt.datetime]] = field(default_factory=list)
    upcoming: list[tuple[dt.datetime, str, str]] = field(default_factory=list)  # (échéance, id, énoncé)


class StatsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def overview(self, now: dt.datetime, levels: dict[str, DomainLevel], active: list[str] | None = None,
                 days: int = 30) -> Overview:
        o = Overview()
        with self.db.session() as s:
            rows = s.execute(select(Attempt.verdict, Attempt.score, Attempt.elapsed_s, Question.category_code,
                                    Question.level, Attempt.day)
                             .join(Question, Question.id == Attempt.question_id)).all()
            o.answered = len(rows)
            verdicts = Counter(r[0] for r in rows)
            o.correct, o.partial, o.incorrect = verdicts["correct"], verdicts["partial"], verdicts["incorrect"]
            if rows:
                o.success_rate = round(sum(r[1] for r in rows) / len(rows), 3)
                o.avg_time_s = round(sum(r[2] for r in rows) / len(rows), 1)
            for code in DOMAINS:
                d_rows = [r for r in rows if r[3] == code]
                lv = levels.get(code)
                o.per_domain[code] = {
                    "answered": len(d_rows),
                    "rate": round(sum(r[1] for r in d_rows) / len(d_rows), 3) if d_rows else 0.0,
                    "achieved": lv.achieved if lv else 0, "working": lv.working if lv else 1,
                    "mastery": lv.mastery if lv else 0.0, "title": lv.title if lv else "Débutant",
                    "per_level": lv.per_level if lv else {},
                }
            for lvl in range(1, 7):
                l_rows = [r for r in rows if r[4] == lvl]
                o.per_level[lvl] = {"answered": len(l_rows),
                                    "rate": round(sum(r[1] for r in l_rows) / len(l_rows), 3) if l_rows else 0.0}
            active = active or list(DOMAINS)
            o.global_level = global_level([levels[d] for d in active if d in levels])
            seen = [d for d in active if o.per_domain[d]["answered"] >= 3]
            ranked = sorted(seen, key=lambda d: (o.per_domain[d]["mastery"], o.per_domain[d]["rate"]))
            o.weak_domains = [d for d in ranked if o.per_domain[d]["rate"] < 0.7][:3]
            o.strong_domains = [d for d in reversed(ranked) if o.per_domain[d]["rate"] >= 0.7][:3]

            day_set = set(s.scalars(select(distinct(Attempt.day))))
            o.streak = streak(day_set, now.date())

            schedules = s.scalars(select(ReviewSchedule).options(selectinload(ReviewSchedule.question))).all()
            o.due_now = sum(1 for r in schedules if r.due_at and r.due_at <= now)
            o.due_week = sum(1 for r in schedules if r.due_at and now < r.due_at <= now + dt.timedelta(days=7))
            acquired_skills: Counter = Counter()
            weak_skills: Counter = Counter()
            for r in schedules:
                st = ReviewState(r.ef, r.repetitions, r.interval_days, r.lapses, r.due_at, r.last_score, r.attempts)
                if is_acquired(st, r.question.level):
                    o.acquired += 1
                    acquired_skills.update(r.question.skills)
                elif r.last_score < 0.6 or r.lapses:
                    weak_skills.update(r.question.skills)
            o.skills_acquired = [k for k, _ in acquired_skills.most_common(8)]
            o.skills_to_improve = [k for k, _ in weak_skills.most_common(8)]
            o.upcoming = sorted(((r.due_at, r.question_id, r.question.prompt) for r in schedules
                                 if r.due_at and r.due_at > now), key=lambda t: t[0])[:8]

            start = now.date() - dt.timedelta(days=days - 1)
            per_day: dict[dt.date, list[float]] = {}
            for r in rows:
                if r[5] >= start:
                    per_day.setdefault(r[5], []).append(r[1])
            o.daily_series = [(start + dt.timedelta(days=i),
                               len(per_day.get(start + dt.timedelta(days=i), [])),
                               (sum(per_day[start + dt.timedelta(days=i)]) / len(per_day[start + dt.timedelta(days=i)]))
                               if per_day.get(start + dt.timedelta(days=i)) else 0.0) for i in range(days)]

            for a in s.scalars(select(Achievement).order_by(Achievement.unlocked_at.desc())):
                title, desc = ACHIEVEMENTS.get(a.code, (a.code, ""))
                o.achievements.append((a.code, title, desc, a.unlocked_at))
        return o

    def history(self, limit: int = 200, domain: str | None = None, verdict: str | None = None,
                search: str | None = None) -> list[Attempt]:
        with self.db.session() as s:
            q = (select(Attempt).join(Question, Question.id == Attempt.question_id)
                 .options(selectinload(Attempt.question).selectinload(Question.answers),
                          selectinload(Attempt.question).selectinload(Question.subcategory))
                 .order_by(Attempt.answered_at.desc()).limit(limit))
            if domain:
                q = q.where(Question.category_code == domain)
            if verdict:
                q = q.where(Attempt.verdict == verdict)
            if search:
                like = f"%{search.replace('%', '').replace('_', '')}%"
                q = q.where(Question.prompt.ilike(like))  # paramètre lié : pas d'injection SQL
            return list(s.scalars(q))

    def bank_counts(self) -> dict[str, dict[int, int]]:
        out: dict[str, dict[int, int]] = {d: {lvl: 0 for lvl in range(1, 7)} for d in DOMAINS}
        with self.db.session() as s:
            for dom, lvl, n in s.execute(select(Question.category_code, Question.level, func.count())
                                         .where(Question.status == "active")
                                         .group_by(Question.category_code, Question.level)):
                out[dom][lvl] = n
        return out

    def recent_events(self, limit: int = 20) -> list[SessionEvent]:
        with self.db.session() as s:
            return list(s.scalars(select(SessionEvent).order_by(SessionEvent.occurred_at.desc()).limit(limit)))
