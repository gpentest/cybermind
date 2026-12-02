"""Test de fumée de l'interface (Qt « offscreen ») : chaque page se construit et se rafraîchit,
une série de questions se déroule de bout en bout et un lab se termine."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("sqlalchemy")

from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp, ctx):
    from cybermind.ui.main_window import MainWindow
    from cybermind.ui.theme import stylesheet
    qapp.setStyleSheet(stylesheet("dark"))
    w = MainWindow(ctx)
    w.show()
    yield w
    w.quitting = True
    w.close()


def test_every_page_renders(window):
    for key in window.pages:
        window.show_page(key)
        window.grab()  # force le rendu (QPainter des graphiques compris)


def test_full_session_flow(window, ctx, qapp):
    ctx.learning.handle_event("startup", "k")
    window.present_questions()
    page = window.pages["session"]
    for _ in range(2):
        ans = page.answer
        if ans.buttons:
            ans.buttons[0].setChecked(True)
        else:
            ans.editor.setPlainText("réponse") if hasattr(ans.editor, "setPlainText") else ans.editor.setText("1")
        page._submit()
        assert page.feedback is not None
        qapp.processEvents()
        page._next()
    assert ctx.learning.today_status()["answered"] == 2
    assert not ctx.learning.pending_items()


def test_lab_runs_to_completion(window, ctx):
    window.show_page("lab")
    page = window.pages["lab"]
    assert page.lab is not None
    page.terminal.inp.setText("aide")
    page.terminal._run()
    assert "Commandes disponibles" in page.terminal.out.toPlainText()
    page.terminal.inp.setText("rm -rf /")
    page.terminal._run()
    assert "non simulée" in page.terminal.out.toPlainText()
    from PySide6.QtWidgets import QPushButton
    for _ in range(len(page.lab["steps"])):
        ans = page.answer
        if ans.buttons:
            ans.buttons[0].setChecked(True)
        else:
            ans.editor.setPlainText("x") if hasattr(ans.editor, "setPlainText") else ans.editor.setText("x")
        page._validate(QPushButton())
        page._next()
    assert ctx.labs.best_scores()


def test_answer_input_maps_shuffled_choices(qapp):
    import random
    from cybermind.ui.widgets.answer import AnswerInput
    choices = [{"text": t, "correct": t == "B"} for t in "ABCD"]
    w = AnswerInput("single", choices, rng=random.Random(3))
    pos = next(i for i, idx in enumerate(w.order) if choices[idx]["text"] == "B")
    w.buttons[pos].setChecked(True)
    assert w.response() == 1
