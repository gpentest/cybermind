"""Base de données : migrations, droits du fichier, synchronisation de la banque, import."""
import json
import stat

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import func, select  # noqa: E402

from cybermind.database import migrations  # noqa: E402
from cybermind.database.models import Question  # noqa: E402
from cybermind.questions.bank import builtin_questions  # noqa: E402
from cybermind.questions.loader import import_user_file, sync_builtin  # noqa: E402


def test_schema_created_at_latest_version(ctx):
    assert migrations.current_version(ctx.db.engine) == migrations.LATEST
    assert not migrations.pending(ctx.db.engine)


def test_database_file_is_private(ctx):
    mode = stat.S_IMODE(ctx.paths.database.stat().st_mode)
    assert mode & 0o077 == 0


def test_builtin_bank_loaded(ctx):
    expected, _ = builtin_questions()
    with ctx.db.session() as s:
        n = s.scalar(select(func.count()).select_from(Question).where(Question.status == "active"))
    assert n == len(expected) >= 200


def test_sync_is_idempotent(ctx):
    with ctx.db.session() as s:
        report = sync_builtin(s)
    assert report.added == 0 and report.updated == 0


def _user_question(**over):
    q = {"id": "usr-1", "domain": "linux", "subdomain": "Perso", "level": 1, "type": "single_choice",
         "format": "single", "prompt": "Quelle commande affiche le répertoire courant ?",
         "choices": [{"text": "pwd", "correct": True, "why": "print working directory"},
                     {"text": "cwd", "why": "n'existe pas en commande standard"}],
         "expected": "pwd", "explanation": "pwd affiche le chemin absolu du répertoire courant."}
    q.update(over)
    return q


def test_import_validates_and_skips_duplicates(ctx, tmp_path):
    f = tmp_path / "mes_questions.json"
    f.write_text(json.dumps({"questions": [_user_question(), _user_question(id="usr-2"),
                                           _user_question(id="usr-3", format="bogus")]}), encoding="utf-8")
    with ctx.db.session() as s:
        report = import_user_file(s, f)
    assert report.added == 1
    assert report.duplicates and report.errors


def test_import_rejects_invalid_json(ctx, tmp_path):
    f = tmp_path / "x.json"
    f.write_text("{pas du json", encoding="utf-8")
    with ctx.db.session() as s:
        report = import_user_file(s, f)
    assert report.added == 0 and report.errors


def test_builtin_questions_cannot_be_overwritten_by_import(ctx, tmp_path):
    q = _user_question(id="lin-1-01", prompt="Énoncé modifié par un import malveillant ou erroné")
    f = tmp_path / "y.json"
    f.write_text(json.dumps({"questions": [q]}), encoding="utf-8")
    with ctx.db.session() as s:
        import_user_file(s, f)
        row = s.get(Question, "lin-1-01")
        assert row.origin == "builtin" and "malveillant" not in row.prompt
