import datetime as dt

from cybermind.learning.srs import ReviewState, is_acquired, mastery, quality_from, review

NOW = dt.datetime(2026, 1, 5, 9, 0)


def run(level, qualities, step_to_due=True):
    st, now = ReviewState(), NOW
    for q in qualities:
        st = review(st, q, level, now)
        if step_to_due:
            now = st.due
    return st, now


def test_quality_mapping_and_slowness():
    assert quality_from(1.0) == 5
    assert quality_from(0.0) == 0
    assert quality_from(0.5) == 2
    assert quality_from(1.0, elapsed_s=400, expected_s=60) == 4


def test_failure_comes_back_next_day():
    st = review(ReviewState(), 1, 3, NOW)
    assert st.repetitions == 0 and st.due == NOW + dt.timedelta(days=1)


def test_intervals_grow_when_mastered():
    st, _ = run(1, [5, 5, 5, 5])
    assert st.repetitions == 4
    assert st.interval_days > 10


def test_hard_question_not_acquired_after_one_success():
    st, _ = run(6, [5])
    assert not is_acquired(st, 6)
    assert mastery(st, 6) < 0.6


def test_early_success_does_not_count_as_repetition():
    st = review(ReviewState(), 5, 3, NOW)
    st2 = review(st, 5, 3, NOW + dt.timedelta(hours=2))  # même jour, avant l'échéance
    assert st2.repetitions == st.repetitions == 1
    assert st2.attempts == 2


def test_lapse_resets_and_reduces_mastery():
    st, now = run(3, [5, 5, 5])
    before = mastery(st, 3)
    st = review(st, 0, 3, now)
    assert st.repetitions == 0 and st.lapses == 1
    assert mastery(st, 3) < before


def test_acquired_requires_spaced_successes():
    st, _ = run(5, [5, 5, 5, 5])
    assert is_acquired(st, 5)
    st, _ = run(5, [5, 5])
    assert not is_acquired(st, 5)


def test_ef_bounds():
    st, _ = run(2, [0] * 20, step_to_due=True)
    assert st.ef >= 1.3
