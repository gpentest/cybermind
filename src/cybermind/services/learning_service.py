"""Cœur fonctionnel : événements de session → questions → correction → progression.

Toutes les écritures liées à un événement se font sous un verrou de fichier
et dans une transaction unique, ce qui garantit qu'aucun scénario
(événements en rafale, deux processus lancés en même temps) ne dépasse le
quota quotidien.
"""
from __future__ import annotations

import datetime as dt
import logging
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from cybermind.core.clock import Clock, SystemClock
from cybermind.database.engine import Database
from cybermind.database.models import (
    Attempt, DailyLimit, LearningProgress, LearningSession, Question, ReviewSchedule, SessionEvent,
    SessionItem, User,
)
from cybermind.evaluation.evaluator import Evaluation, combine_with_self_assessment, evaluate, self_assessment_score
from cybermind.learning.levels import DomainLevel, domain_level
from cybermind.learning.selector import Candidate, SelectionContext, select_questions
from cybermind.learning.srs import ReviewState, mastery, quality_from, review
from cybermind.scheduler.event_lock import file_lock
from cybermind.scheduler.quota import QuotaPolicy, decide_event
from cybermind.services.settings_service import SettingsService

log = logging.getLogger(__name__)
USER_ID = 1


@dataclass
class EventResult:
    accepted: bool
    reason: str
    granted: int = 0
    pending: int = 0  # questions à présenter maintenant (nouvelles + en attente)
    session_id: int | None = None


@dataclass
class Feedback:
    attempt_id: int
    question: Question
    evaluation: Evaluation
    response: Any
    score: float
    verdict: str
    next_review: dt.datetime | None
    achievements: list[str] = field(default_factory=list)


def _state_from_row(row: ReviewSchedule | None) -> ReviewState:
    if row is None:
        return ReviewState()
    return ReviewState(row.ef, row.repetitions, row.interval_days, row.lapses, row.due_at, row.last_score, row.attempts)


def _state_to_dict(st: ReviewState) -> dict:
    return {"ef": st.ef, "repetitions": st.repetitions, "interval_days": st.interval_days, "lapses": st.lapses,
            "due": st.due.isoformat() if st.due else None, "last_score": st.last_score, "attempts": st.attempts}


def _state_from_dict(d: dict | None) -> ReviewState:
    if not d:
        return ReviewState()
    return ReviewState(d["ef"], d["repetitions"], d["interval_days"], d["lapses"],
                       dt.datetime.fromisoformat(d["due"]) if d.get("due") else None, d["last_score"], d["attempts"])


class LearningService:
    def __init__(self, db: Database, lock_path: Path, clock: Clock | None = None,
                 rng: random.Random | None = None) -> None:
        self.db = db
        self.lock_path = lock_path
        self.clock = clock or SystemClock()
        self.rng = rng or random.Random()
        self.settings = SettingsService(db)

    # ------------------------------------------------------------------ outils
    def ensure_user(self) -> None:
        with self.db.session() as s:
            if s.get(User, USER_ID) is None:
                s.add(User(id=USER_ID, name=""))

    def today(self) -> dt.date:
        return self.clock.now().date()

    def _daily(self, s: Session, day: dt.date, limit: int) -> DailyLimit:
        row = s.scalar(select(DailyLimit).where(DailyLimit.user_id == USER_ID, DailyLimit.day == day))
        if row is None:
            row = DailyLimit(user_id=USER_ID, day=day, limit=limit, granted=0, answered=0, events=0)
            s.add(row)
            s.flush()
        return row

    def _expire_old_pending(self, s: Session, day: dt.date) -> None:
        """Les questions réservées un jour précédent et jamais répondues expirent (pas de report de quota)."""
        old = s.scalars(select(SessionItem).join(LearningSession)
                        .where(SessionItem.status == "pending", LearningSession.day < day)).all()
        for item in old:
            item.status = "expired"

    # ------------------------------------------------------------- événements
    def handle_event(self, kind: str, dedupe_key: str | None = None) -> EventResult:
        cfg = self.settings.all()
        policy = QuotaPolicy(cfg["daily_limit"], cfg["questions_per_event"])
        with file_lock(self.lock_path), self.db.session() as s:
            now = self.clock.now()
            day = now.date()
            self._expire_old_pending(s, day)
            key_seen = bool(dedupe_key) and s.scalar(
                select(func.count()).select_from(SessionEvent).where(SessionEvent.dedupe_key == dedupe_key)) > 0
            last = s.scalar(select(func.max(SessionEvent.occurred_at)).where(SessionEvent.accepted.is_(True)))
            decision = decide_event(kind, now, last_accepted_at=last, debounce_seconds=cfg["event_debounce_seconds"],
                                    startup_key_seen=key_seen)
            daily = self._daily(s, day, policy.daily_limit)
            event = SessionEvent(kind=kind, occurred_at=now, day=day, accepted=decision.accepted,
                                 reason=decision.reason, dedupe_key=None if key_seen else dedupe_key)
            s.add(event)
            s.flush()
            result = EventResult(decision.accepted, decision.reason)
            if decision.accepted:
                daily.events += 1
                # Des questions encore en attente sont reproposées d'abord : on ne complète
                # que jusqu'à « per_event » pour ne pas empiler les questions non traitées.
                pending_now = s.scalar(select(func.count()).select_from(SessionItem).join(LearningSession)
                                       .where(SessionItem.status == "pending", LearningSession.day == day))
                granted = min(policy.grant(daily.granted), max(0, policy.per_event - pending_now))
                if granted == 0 and pending_now:
                    result.reason = "questions en attente reproposées"
                elif granted == 0:
                    result.reason = "quota quotidien atteint"
                else:
                    ids = self._select(s, cfg, granted, now)
                    if ids:
                        sess = LearningSession(user_id=USER_ID, event_id=event.id, day=day, started_at=now)
                        s.add(sess)
                        s.flush()
                        for pos, qid in enumerate(ids):
                            s.add(SessionItem(session_id=sess.id, question_id=qid, position=pos))
                        daily.granted += len(ids)
                        result.session_id = sess.id
                    else:
                        result.reason = "aucune question disponible pour les domaines actifs"
                    result.granted = len(ids)
                event.granted = result.granted
            result.pending = s.scalar(select(func.count()).select_from(SessionItem).join(LearningSession)
                                      .where(SessionItem.status == "pending", LearningSession.day == day))
            log.info("Événement %s : %s (accordées=%s, en attente=%s)", kind, result.reason, result.granted, result.pending)
            return result

    def _select(self, s: Session, cfg: dict, n: int, now: dt.datetime) -> list[str]:
        day = now.date()
        rows = s.execute(select(Question.id, Question.category_code, Question.level, Question.subcategory_id)
                         .where(Question.status == "active")).all()
        candidates = [Candidate(r[0], r[1], r[2], str(r[3])) for r in rows]
        states = {r.question_id: _state_from_row(r) for r in s.scalars(
            select(ReviewSchedule).where(ReviewSchedule.user_id == USER_ID))}
        answered_today = set(s.scalars(select(Attempt.question_id).where(Attempt.user_id == USER_ID, Attempt.day == day)))
        reserved_today = set(s.scalars(select(SessionItem.question_id).join(LearningSession)
                                       .where(LearningSession.day == day)))
        levels = self._domain_levels(s, candidates, states)
        ctx = SelectionContext(
            now=now, active_domains=cfg["active_domains"],
            targets={d: max(lv.working, cfg["start_level"]) for d, lv in levels.items()},
            states=states, domain_mastery={d: lv.mastery for d, lv in levels.items()},
            recent_accuracy=self._recent_accuracy(s), exclude=answered_today | reserved_today,
            fixed_level=cfg["start_level"] if cfg["difficulty_mode"] == "fixed" else None,
        )
        return select_questions(candidates, ctx, n, self.rng)

    def _domain_levels(self, s: Session, candidates: list[Candidate], states: dict[str, ReviewState]) -> dict[str, DomainLevel]:
        info = {c.id: c for c in candidates}
        available: dict[str, dict[int, int]] = {}
        for c in candidates:
            available.setdefault(c.domain, {}).setdefault(c.level, 0)
            available[c.domain][c.level] += 1
        masteries: dict[str, dict[int, list[float]]] = {}
        for qid, st in states.items():
            c = info.get(qid)
            if c:
                masteries.setdefault(c.domain, {}).setdefault(c.level, []).append(mastery(st, c.level))
        return {d: domain_level(d, masteries.get(d, {}), available.get(d, {})) for d in available}

    def domain_levels(self) -> dict[str, DomainLevel]:
        with self.db.session() as s:
            rows = s.execute(select(Question.id, Question.category_code, Question.level)
                             .where(Question.status == "active")).all()
            candidates = [Candidate(r[0], r[1], r[2]) for r in rows]
            states = {r.question_id: _state_from_row(r) for r in s.scalars(select(ReviewSchedule))}
            return self._domain_levels(s, candidates, states)

    def _recent_accuracy(self, s: Session, window: int = 6) -> dict[tuple[str, int], float]:
        rows = s.execute(select(Question.category_code, Question.level, Attempt.score)
                         .join(Question, Question.id == Attempt.question_id)
                         .where(Attempt.user_id == USER_ID).order_by(Attempt.answered_at.desc()).limit(400)).all()
        buckets: dict[tuple[str, int], list[float]] = {}
        for dom, lvl, score in rows:
            b = buckets.setdefault((dom, lvl), [])
            if len(b) < window:
                b.append(score)
        return {k: sum(v) / len(v) for k, v in buckets.items() if len(v) >= 3}

    # ---------------------------------------------------------- questions/réponses
    def pending_items(self) -> list[SessionItem]:
        day = self.today()
        with self.db.session() as s:
            self._expire_old_pending(s, day)
            return list(s.scalars(
                select(SessionItem).join(LearningSession)
                .where(SessionItem.status == "pending", LearningSession.day == day)
                .order_by(LearningSession.id, SessionItem.position)
                .options(selectinload(SessionItem.question).selectinload(Question.answers),
                         selectinload(SessionItem.question).selectinload(Question.subcategory))))

    def submit(self, item_id: int, response: Any, elapsed_s: float) -> Feedback:
        now = self.clock.now()
        with self.db.session() as s:
            item = s.get(SessionItem, item_id)
            if item is None or item.status != "pending":
                raise ValueError("Cette question n'est plus en attente.")
            q = s.scalar(select(Question).where(Question.id == item.question_id)
                         .options(selectinload(Question.answers), selectinload(Question.subcategory)))
            evaluation = evaluate(q.fmt, q.evaluation_spec(), response)
            row = s.scalar(select(ReviewSchedule).where(ReviewSchedule.user_id == USER_ID,
                                                        ReviewSchedule.question_id == q.id))
            prev = _state_from_row(row)
            quality = quality_from(evaluation.score, elapsed_s, q.time_s)
            new = review(prev, quality, q.level, now)
            if row is None:
                row = ReviewSchedule(user_id=USER_ID, question_id=q.id)
                s.add(row)
            self._store_state(row, new, now)
            attempt = Attempt(
                user_id=USER_ID, question_id=q.id, session_id=item.session_id, answered_at=now, day=now.date(),
                response=response, auto_score=evaluation.score, score=evaluation.score, verdict=evaluation.verdict,
                quality=quality, elapsed_s=round(float(elapsed_s), 1),
                details={"prev_state": _state_to_dict(prev), "feedback": evaluation.feedback,
                         "missing": [c.label for c in evaluation.missing]},
            )
            s.add(attempt)
            item.status = "answered"
            self._update_progress(s, q, evaluation.score, evaluation.verdict == "correct")
            daily = self._daily(s, now.date(), self.settings.get("daily_limit"))
            daily.answered += 1
            sess = item.session
            if all(i.status != "pending" for i in sess.items):
                sess.completed_at = now
            s.flush()
            from cybermind.services.achievements import check_achievements
            unlocked = check_achievements(s, USER_ID, now)
            return Feedback(attempt.id, q, evaluation, response, evaluation.score, evaluation.verdict, new.due, unlocked)

    def self_assess(self, attempt_id: int, level: str) -> float:
        """Auto-évaluation d'une question ouverte, après lecture de la correction."""
        with self.db.session() as s:
            attempt = s.get(Attempt, attempt_id)
            if attempt is None:
                raise ValueError("Tentative introuvable")
            q = s.get(Question, attempt.question_id)
            attempt.self_score = self_assessment_score(level)
            score = combine_with_self_assessment(attempt.auto_score, attempt.self_score)
            old_correct = attempt.verdict == "correct"
            attempt.score = score
            attempt.verdict = "correct" if score >= 0.7 else "partial" if score >= 0.4 else "incorrect"
            attempt.quality = quality_from(score, attempt.elapsed_s, q.time_s)
            prev = _state_from_dict(attempt.details.get("prev_state"))
            new = review(prev, attempt.quality, q.level, attempt.answered_at)
            row = s.scalar(select(ReviewSchedule).where(ReviewSchedule.user_id == USER_ID,
                                                        ReviewSchedule.question_id == q.id))
            self._store_state(row, new, attempt.answered_at)
            prog = s.scalar(select(LearningProgress).where(
                LearningProgress.user_id == USER_ID, LearningProgress.category_code == q.category_code,
                LearningProgress.level == q.level))
            if prog:
                prog.score_sum += score - attempt.auto_score
                prog.correct += int(attempt.verdict == "correct") - int(old_correct)
            return score

    @staticmethod
    def _store_state(row: ReviewSchedule, st: ReviewState, now: dt.datetime) -> None:
        row.ef, row.repetitions, row.interval_days, row.lapses = st.ef, st.repetitions, st.interval_days, st.lapses
        row.due_at, row.last_score, row.attempts, row.last_attempt_at = st.due, st.last_score, st.attempts, now

    def _update_progress(self, s: Session, q: Question, score: float, correct: bool) -> None:
        prog = s.scalar(select(LearningProgress).where(
            LearningProgress.user_id == USER_ID, LearningProgress.category_code == q.category_code,
            LearningProgress.level == q.level))
        if prog is None:
            prog = LearningProgress(user_id=USER_ID, category_code=q.category_code, level=q.level,
                                    attempts=0, correct=0, score_sum=0.0)
            s.add(prog)
        prog.attempts += 1
        prog.correct += int(correct)
        prog.score_sum += score

    # ------------------------------------------------------------------ état
    def today_status(self) -> dict[str, int]:
        cfg = self.settings.all()
        with self.db.session() as s:
            daily = self._daily(s, self.today(), cfg["daily_limit"])
            return {"limit": cfg["daily_limit"], "granted": daily.granted, "answered": daily.answered,
                    "remaining": max(0, cfg["daily_limit"] - daily.granted), "events": daily.events}
