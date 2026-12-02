"""Modèle de données SQLAlchemy 2.0 (voir docs/DATABASE.md)."""
from __future__ import annotations

import datetime as dt
from typing import Any, Optional

from sqlalchemy import (
    JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Index,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


def _now() -> dt.datetime:
    return dt.datetime.now().replace(microsecond=0)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class Category(Base):
    __tablename__ = "categories"
    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    position: Mapped[int] = mapped_column(Integer, default=0)
    subcategories: Mapped[list["Subcategory"]] = relationship(back_populates="category")


class Subcategory(Base):
    __tablename__ = "subcategories"
    __table_args__ = (UniqueConstraint("category_code", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[Category] = relationship(back_populates="subcategories")


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (Index("ix_questions_cat_level", "category_code", "level"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))
    subcategory_id: Mapped[int] = mapped_column(ForeignKey("subcategories.id"))
    level: Mapped[int] = mapped_column(Integer)
    qtype: Mapped[str] = mapped_column(String(32))
    fmt: Mapped[str] = mapped_column(String(16))
    prompt: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text, default="")
    expected: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    example: Mapped[str] = mapped_column(Text, default="")
    command: Mapped[str] = mapped_column(Text, default="")
    pitfall: Mapped[str] = mapped_column(Text, default="")
    followup: Mapped[str] = mapped_column(Text, default="")
    exercise: Mapped[str] = mapped_column(Text, default="")
    time_s: Mapped[int] = mapped_column(Integer, default=60)
    skills: Mapped[list[Any]] = mapped_column(JSON, default=list)
    sources: Mapped[list[Any]] = mapped_column(JSON, default=list)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # règles de correction (hors choix)
    content_hash: Mapped[str] = mapped_column(String(32), index=True)
    origin: Mapped[str] = mapped_column(String(16), default="builtin")  # builtin|generated|user|ai
    status: Mapped[str] = mapped_column(String(16), default="active")  # active|draft|retired
    validated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    subcategory: Mapped[Subcategory] = relationship()
    answers: Mapped[list["Answer"]] = relationship(
        back_populates="question", order_by="Answer.position", cascade="all, delete-orphan")

    def evaluation_spec(self) -> dict[str, Any]:
        spec = dict(self.spec or {})
        if self.answers:
            spec["choices"] = [{"text": a.text, "correct": a.is_correct, "why": a.why} for a in self.answers]
        return spec


class Answer(Base):
    """Réponses proposées d'un QCM."""
    __tablename__ = "answers"
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    why: Mapped[str] = mapped_column(Text, default="")
    question: Mapped[Question] = relationship(back_populates="answers")


class SessionEvent(Base):
    """Événement de session (démarrage, déverrouillage, ouverture manuelle)."""
    __tablename__ = "session_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    occurred_at: Mapped[dt.datetime] = mapped_column(DateTime, index=True)
    day: Mapped[dt.date] = mapped_column(Date, index=True)
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str] = mapped_column(String(120), default="")
    granted: Mapped[int] = mapped_column(Integer, default=0)


class LearningSession(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    event_id: Mapped[Optional[int]] = mapped_column(ForeignKey("session_events.id"), nullable=True)
    day: Mapped[dt.date] = mapped_column(Date, index=True)
    started_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    completed_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    items: Mapped[list["SessionItem"]] = relationship(
        back_populates="session", order_by="SessionItem.position", cascade="all, delete-orphan")


class SessionItem(Base):
    """Question réservée dans le quota pour une session (en attente tant qu'elle n'est pas répondue)."""
    __tablename__ = "session_items"
    __table_args__ = (UniqueConstraint("session_id", "question_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"))
    position: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|answered
    session: Mapped[LearningSession] = relationship(back_populates="items")
    question: Mapped[Question] = relationship()


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_user_day", "user_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    session_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sessions.id"), nullable=True)
    answered_at: Mapped[dt.datetime] = mapped_column(DateTime)
    day: Mapped[dt.date] = mapped_column(Date)
    response: Mapped[Any] = mapped_column(JSON)
    auto_score: Mapped[float] = mapped_column(Float)
    self_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    score: Mapped[float] = mapped_column(Float)
    verdict: Mapped[str] = mapped_column(String(16))
    quality: Mapped[int] = mapped_column(Integer)
    elapsed_s: Mapped[float] = mapped_column(Float, default=0)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    question: Mapped[Question] = relationship()


class LearningProgress(Base):
    """Agrégat par domaine et niveau (mis à jour à chaque réponse)."""
    __tablename__ = "learning_progress"
    __table_args__ = (UniqueConstraint("user_id", "category_code", "level"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))
    level: Mapped[int] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    score_sum: Mapped[float] = mapped_column(Float, default=0)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class ReviewSchedule(Base):
    __tablename__ = "review_schedule"
    __table_args__ = (UniqueConstraint("user_id", "question_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"))
    ef: Mapped[float] = mapped_column(Float, default=2.5)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    due_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True, index=True)
    last_score: Mapped[float] = mapped_column(Float, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_attempt_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    question: Mapped[Question] = relationship()


class Achievement(Base):
    __tablename__ = "achievements"
    __table_args__ = (UniqueConstraint("user_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    code: Mapped[str] = mapped_column(String(40))
    unlocked_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class DailyLimit(Base):
    __tablename__ = "daily_limits"
    __table_args__ = (UniqueConstraint("user_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    day: Mapped[dt.date] = mapped_column(Date)
    limit: Mapped[int] = mapped_column(Integer, default=10)
    granted: Mapped[int] = mapped_column(Integer, default=0)
    answered: Mapped[int] = mapped_column(Integer, default=0)
    events: Mapped[int] = mapped_column(Integer, default=0)


class Lab(Base):
    __tablename__ = "labs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))
    title: Mapped[str] = mapped_column(String(120))
    level: Mapped[int] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict[str, Any]] = mapped_column(JSON)


class LabResult(Base):
    __tablename__ = "lab_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    lab_id: Mapped[str] = mapped_column(ForeignKey("labs.id"), index=True)
    started_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    completed_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    score: Mapped[float] = mapped_column(Float, default=0)
    steps: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
