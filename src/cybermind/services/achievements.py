"""Succès (badges) : récompensent la régularité et la maîtrise, jamais le simple volume."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from cybermind.database.models import Achievement, Attempt, Question, ReviewSchedule

ACHIEVEMENTS: dict[str, tuple[str, str]] = {
    "first_answer": ("Premier pas", "Répondre à sa première question"),
    "streak_3": ("Régulier", "3 jours consécutifs d'apprentissage"),
    "streak_7": ("Discipline", "7 jours consécutifs"),
    "streak_30": ("Habitude d'expert", "30 jours consécutifs"),
    "perfect_day": ("Journée parfaite", "10 réponses correctes dans la journée"),
    "all_domains": ("Polyvalent", "Avoir répondu dans les six domaines"),
    "mastered_25": ("Mémoire solide", "25 questions acquises (répétitions espacées)"),
    "mastered_100": ("Bibliothèque vivante", "100 questions acquises"),
    "pro_mission": ("Mission accomplie", "Réussir une mission de niveau Professionnel"),
}


def streak(days: set[dt.date], today: dt.date) -> int:
    """Jours consécutifs jusqu'à aujourd'hui (ou hier si rien n'est encore fait aujourd'hui)."""
    cur = today if today in days else today - dt.timedelta(days=1)
    n = 0
    while cur in days:
        n += 1
        cur -= dt.timedelta(days=1)
    return n


def check_achievements(s: Session, user_id: int, now: dt.datetime) -> list[str]:
    have = set(s.scalars(select(Achievement.code).where(Achievement.user_id == user_id)))
    earned: list[str] = []

    def grant(code: str, cond: bool) -> None:
        if cond and code not in have:
            s.add(Achievement(user_id=user_id, code=code, unlocked_at=now))
            earned.append(code)

    total = s.scalar(select(func.count()).select_from(Attempt).where(Attempt.user_id == user_id)) or 0
    grant("first_answer", total >= 1)
    days = set(s.scalars(select(Attempt.day).where(Attempt.user_id == user_id).distinct()))
    st = streak(days, now.date())
    grant("streak_3", st >= 3)
    grant("streak_7", st >= 7)
    grant("streak_30", st >= 30)
    ok_today = s.scalar(select(func.count()).select_from(Attempt).where(
        Attempt.user_id == user_id, Attempt.day == now.date(), Attempt.verdict == "correct")) or 0
    grant("perfect_day", ok_today >= 10)
    doms = s.scalar(select(func.count(distinct(Question.category_code))).join(Attempt, Attempt.question_id == Question.id)
                    .where(Attempt.user_id == user_id)) or 0
    grant("all_domains", doms >= 6)
    acquired = s.scalar(select(func.count()).select_from(ReviewSchedule).where(
        ReviewSchedule.user_id == user_id, ReviewSchedule.repetitions >= 3, ReviewSchedule.interval_days >= 6)) or 0
    grant("mastered_25", acquired >= 25)
    grant("mastered_100", acquired >= 100)
    pro = s.scalar(select(func.count()).select_from(Attempt).join(Question, Question.id == Attempt.question_id).where(
        Attempt.user_id == user_id, Question.level == 6, Attempt.verdict == "correct")) or 0
    grant("pro_mission", pro >= 1)
    s.flush()
    return earned
