import datetime as dt
import random

from cybermind.learning.selector import Candidate, SelectionContext, select_questions
from cybermind.learning.srs import ReviewState

NOW = dt.datetime(2026, 3, 1, 10, 0)
DOMAINS = ["linux", "network", "security"]
CANDS = [Candidate(f"{d}-{lvl}-{i}", d, lvl) for d in DOMAINS for lvl in range(1, 7) for i in range(5)]


def ctx(**kw):
    base = dict(now=NOW, active_domains=DOMAINS, targets={d: 1 for d in DOMAINS})
    base.update(kw)
    return SelectionContext(**base)


def test_returns_requested_count_without_duplicates():
    ids = select_questions(CANDS, ctx(), 2, random.Random(1))
    assert len(ids) == 2 and len(set(ids)) == 2


def test_new_questions_are_at_working_level_and_different_domains():
    ids = select_questions(CANDS, ctx(targets={"linux": 3, "network": 3, "security": 3}), 3, random.Random(2))
    levels = {i.split("-")[1] for i in ids}
    domains = {i.split("-")[0] for i in ids}
    assert levels == {"3"} and len(domains) == 3


def test_due_reviews_first_but_keep_room_for_new():
    states = {f"linux-1-{i}": ReviewState(due=NOW - dt.timedelta(days=i + 1), attempts=1) for i in range(5)}
    ids = select_questions(CANDS, ctx(states=states), 2, random.Random(3))
    assert ids[0] == "linux-1-4"  # la plus en retard
    assert ids[1] not in states


def test_excluded_and_inactive_domains_are_skipped():
    exclude = {c.id for c in CANDS if c.domain == "linux"}
    ids = select_questions(CANDS, ctx(exclude=exclude, active_domains=["linux", "network"]), 4, random.Random(4))
    assert all(i.startswith("network") for i in ids)


def test_weakest_domain_first():
    ids = select_questions(CANDS, ctx(domain_mastery={"linux": 0.9, "network": 0.1, "security": 0.5}), 1, random.Random(5))
    assert ids[0].startswith("network")


def test_consolidate_when_struggling():
    c = ctx(active_domains=["linux"], targets={"linux": 4}, recent_accuracy={("linux", 4): 0.1})
    ids = select_questions(CANDS, c, 1, random.Random(6))
    assert ids[0].startswith("linux-3")


def test_fixed_level():
    ids = select_questions(CANDS, ctx(fixed_level=5), 3, random.Random(7))
    assert all(i.split("-")[1] == "5" for i in ids)
