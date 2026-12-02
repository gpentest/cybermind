from cybermind.ubuntu.lock_state import LockStateMachine
from cybermind.ubuntu.session_monitor import SessionMonitor


def test_transitions_only_on_real_change():
    m = LockStateMachine()
    assert m.feed(False) is None          # état initial déverrouillé : rien
    assert m.feed(True, "gnome") == "locked"
    assert m.feed(True, "logind") is None  # doublon d'une autre source
    assert m.feed(False, "gnome") == "unlocked"
    assert m.feed(False, "logind") is None
    assert m.feed(False, "logind-hint") is None


def test_monitor_deduplicates_sources():
    seen = []
    mon = SessionMonitor(seen.append)
    for locked, src in [(False, "g"), (True, "g"), (True, "l"), (True, "h"), (False, "l"), (False, "g"), (False, "h")]:
        mon.report(locked, src)
    assert seen == ["locked", "unlocked"]
