"""Fixtures communes : instance CyberMind isolée dans un dossier temporaire, horloge contrôlée."""
import datetime as dt
import random

import pytest

START = dt.datetime(2026, 3, 9, 8, 0, 0)  # un lundi matin


@pytest.fixture
def paths(tmp_path):
    from cybermind.core.paths import AppPaths
    return AppPaths(data=tmp_path / "data", state=tmp_path / "state", config=tmp_path / "config",
                    runtime=tmp_path / "run").ensure()


@pytest.fixture
def clock():
    from cybermind.core.clock import FixedClock
    return FixedClock(START)


@pytest.fixture
def ctx(paths, clock):
    pytest.importorskip("sqlalchemy")
    from cybermind.core.app_context import build_context
    context = build_context(paths, clock)
    context.learning.rng = random.Random(7)
    yield context
    context.close()


def answer_all(ctx, correct=True):
    """Répond à toutes les questions en attente (bonne réponse modèle ou réponse vide)."""
    out = []
    for item in ctx.learning.pending_items():
        q = item.question
        spec = q.evaluation_spec()
        if not correct:
            resp = None if q.fmt == "single" else [] if q.fmt == "multiple" else "je ne sais pas"
        elif q.fmt == "single":
            resp = next(i for i, c in enumerate(spec["choices"]) if c["correct"])
        elif q.fmt == "multiple":
            resp = [i for i, c in enumerate(spec["choices"]) if c["correct"]]
        elif q.fmt == "numeric":
            resp = str(spec["accept"][0]) if spec.get("accept") else spec["accept_text"][0]
        else:
            resp = q.expected
        out.append(ctx.learning.submit(item.id, resp, elapsed_s=30))
    return out
