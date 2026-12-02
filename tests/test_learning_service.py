"""Service d'apprentissage : correction, répétition espacée, niveaux, auto-évaluation, succès."""
import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import select  # noqa: E402

from conftest import answer_all  # noqa: E402
from cybermind.database.models import ReviewSchedule  # noqa: E402


def test_correct_answer_schedules_later_review(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    fbs = answer_all(ctx)
    assert fbs and all(fb.verdict == "correct" for fb in fbs)
    assert all(fb.next_review > clock.now() for fb in fbs)
    assert "first_answer" in fbs[0].achievements


def test_wrong_answer_comes_back_next_day(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    fbs = answer_all(ctx, correct=False)
    for fb in fbs:
        assert fb.verdict == "incorrect"
        assert (fb.next_review.date() - clock.now().date()).days == 1


def test_answer_twice_is_refused(ctx):
    ctx.learning.handle_event("startup", "k")
    item = ctx.learning.pending_items()[0]
    answer_all(ctx)
    with pytest.raises(ValueError):
        ctx.learning.submit(item.id, "x", 3)


def test_hard_question_not_acquired_after_one_success(ctx, clock):
    from cybermind.learning.srs import is_acquired, ReviewState
    ctx.learning.handle_event("startup", "k")
    answer_all(ctx)
    with ctx.db.session() as s:
        for row in s.scalars(select(ReviewSchedule)):
            st = ReviewState(row.ef, row.repetitions, row.interval_days, row.lapses, row.due_at, row.last_score,
                             row.attempts)
            assert not is_acquired(st, 1)


def test_levels_start_at_zero(ctx):
    levels = ctx.learning.domain_levels()
    assert set(levels) == {"linux", "network", "security", "dev", "devops", "ot"}
    assert all(lv.achieved == 0 and lv.working == 1 for lv in levels.values())


def test_self_assessment_cannot_inflate_score(ctx, clock):
    ctx.settings.set("difficulty_mode", "fixed")
    ctx.settings.set("start_level", 6)
    ctx.learning.handle_event("startup", "k")
    items = ctx.learning.pending_items()
    rubric = [i for i in items if i.question.fmt == "rubric"]
    assert rubric, "le niveau 6 doit proposer des missions ouvertes"
    fb = ctx.learning.submit(rubric[0].id, "je ne sais pas", 20)
    score = ctx.learning.self_assess(fb.attempt_id, "yes")
    assert score <= 0.5 * (fb.score + 1.0) + 1e-9
    assert ctx.learning.self_assess(fb.attempt_id, "no") <= fb.score


def test_only_active_domains_are_selected(ctx, clock):
    ctx.settings.set("active_domains", ["ot"])
    ctx.learning.handle_event("startup", "k")
    assert {i.question.category_code for i in ctx.learning.pending_items()} == {"ot"}


def test_stats_overview_after_answers(ctx, clock):
    ctx.learning.handle_event("startup", "k")
    answer_all(ctx)
    o = ctx.stats.overview(clock.now(), ctx.learning.domain_levels())
    assert o.answered == 2 and o.correct == 2 and o.streak == 1
    assert len(o.daily_series) == 30 and o.daily_series[-1][1] == 2
    assert ctx.stats.history(search="%' OR 1=1 --") == []  # recherche paramétrée
