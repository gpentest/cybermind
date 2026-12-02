import datetime as dt

from cybermind.scheduler.quota import QuotaPolicy, decide_event

T = dt.datetime(2026, 5, 4, 8, 0)


def test_grant_two_then_cap_at_ten():
    p = QuotaPolicy(10, 2)
    granted, total = [], 0
    for _ in range(7):
        g = p.grant(total)
        granted.append(g)
        total += g
    assert granted == [2, 2, 2, 2, 2, 0, 0] and total == 10


def test_last_question_alone():
    assert QuotaPolicy(10, 2).grant(9) == 1


def test_debounce_and_manual_and_startup():
    assert not decide_event("unlock", T, last_accepted_at=T - dt.timedelta(seconds=10), debounce_seconds=90).accepted
    assert decide_event("unlock", T, last_accepted_at=T - dt.timedelta(minutes=5), debounce_seconds=90).accepted
    assert not decide_event("manual", T, last_accepted_at=None, debounce_seconds=90).accepted
    assert not decide_event("startup", T, last_accepted_at=None, debounce_seconds=90, startup_key_seen=True).accepted
    assert not decide_event("bogus", T, last_accepted_at=None, debounce_seconds=0).accepted
