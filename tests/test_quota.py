"""Règle des 10 questions par jour, 2 par événement, anti-doublons, changement de jour."""
import datetime as dt
import threading

import pytest

pytest.importorskip("sqlalchemy")

from conftest import answer_all  # noqa: E402


def test_startup_gives_two_then_dedupes(ctx, clock):
    r = ctx.learning.handle_event("startup", "startup:boot:1000:s1")
    assert r.accepted and r.granted == 2 and r.pending == 2
    clock.advance(minutes=10)
    again = ctx.learning.handle_event("startup", "startup:boot:1000:s1")  # redémarrage du service
    assert not again.accepted and again.granted == 0


def test_unlock_events_reach_exactly_ten(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    answer_all(ctx)
    total = 2
    for _ in range(10):
        clock.advance(minutes=30)
        r = ctx.learning.handle_event("unlock")
        total += r.granted
        answer_all(ctx)
    st = ctx.learning.today_status()
    assert total == 10 and st["granted"] == 10 and st["answered"] == 10 and st["remaining"] == 0


def test_last_single_question_is_granted(ctx, clock):
    ctx.settings.set("daily_limit", 5)
    granted = []
    for i in range(4):
        clock.advance(minutes=30)
        r = ctx.learning.handle_event("startup" if i == 0 else "unlock", "k" if i == 0 else None)
        granted.append(r.granted)
        answer_all(ctx)
    assert granted == [2, 2, 1, 0]


def test_debounce_blocks_duplicate_unlock(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    answer_all(ctx)
    clock.advance(seconds=200)
    assert ctx.learning.handle_event("unlock").granted == 2
    answer_all(ctx)
    clock.advance(seconds=20)
    r = ctx.learning.handle_event("unlock")
    assert not r.accepted and r.granted == 0


def test_pending_questions_are_reoffered_not_stacked(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    clock.advance(minutes=30)
    r = ctx.learning.handle_event("unlock")  # 2 questions déjà en attente non répondues
    assert r.granted == 0 and r.pending == 2
    assert ctx.learning.today_status()["granted"] == 2


def test_manual_open_never_consumes_quota(ctx, clock):
    r = ctx.learning.handle_event("manual")
    assert not r.accepted and ctx.learning.today_status()["granted"] == 0


def test_new_day_resets_quota_and_expires_pending(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    assert len(ctx.learning.pending_items()) == 2
    clock.set(dt.datetime(2026, 3, 10, 9, 0))
    assert ctx.learning.pending_items() == []  # les questions d'hier ne s'accumulent pas
    r = ctx.learning.handle_event("unlock")
    assert r.granted == 2 and ctx.learning.today_status()["granted"] == 2


def test_concurrent_events_never_exceed_limit(ctx, clock):
    ctx.settings.set("event_debounce_seconds", 0)
    ctx.settings.set("questions_per_event", 5)
    results = []

    def fire():
        results.append(ctx.learning.handle_event("unlock"))

    for _ in range(4):
        threads = [threading.Thread(target=fire) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        answer_all(ctx)
        clock.advance(minutes=1)
    assert ctx.learning.today_status()["granted"] <= 10
    assert sum(r.granted for r in results) == ctx.learning.today_status()["granted"]
