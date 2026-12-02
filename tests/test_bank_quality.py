"""Contrôle qualité de la banque : chaque réponse modèle doit être reconnue par sa propre correction."""
import re
from collections import Counter

from cybermind.evaluation.evaluator import evaluate
from cybermind.questions.bank import builtin_questions
from cybermind.questions.schema import answer_spec, content_hash

QUESTIONS, ERRORS = builtin_questions()


def _model_text(q):
    first = q["expected"].split(" (")[0].split(" ou ")[0].split(" ; ")[0]
    return first.strip().rstrip(".")


def test_bank_has_no_errors():
    assert ERRORS == []


def test_ids_and_contents_unique():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    hashes = Counter(content_hash(q) for q in QUESTIONS)
    assert [h for h, n in hashes.items() if n > 1] == []


def test_every_domain_and_level_is_covered():
    cover = Counter((q["domain"], q["level"]) for q in QUESTIONS)
    for d in ("linux", "network", "security", "dev", "devops", "ot"):
        for lvl in range(1, 7):
            assert cover[(d, lvl)] >= 4, f"{d} niveau {lvl} : {cover[(d, lvl)]} question(s)"


def test_model_answers_are_accepted():
    failures = []
    for q in QUESTIONS:
        spec = answer_spec(q)
        if q["format"] == "text":
            r = evaluate("text", spec, _model_text(q))
        elif q["format"] == "rubric":
            r = evaluate("rubric", spec, q["expected"])
        elif q["format"] == "numeric":
            r = evaluate("numeric", spec, str(q["accept"][0]))
        elif q["format"] == "single":
            r = evaluate("single", spec, next(i for i, c in enumerate(q["choices"]) if c["correct"]))
        else:
            r = evaluate("multiple", spec, [i for i, c in enumerate(q["choices"]) if c["correct"]])
        if r.verdict != "correct":
            failures.append((q["id"], r.score, [c.label for c in r.missing]))
    assert failures == []


def test_pedagogical_fields_present():
    missing = [q["id"] for q in QUESTIONS if not q.get("generated")
               and not (q.get("pitfall") and q.get("followup") and (q.get("command") or q.get("example")))]
    assert missing == []


def test_wrong_choices_explained():
    bad = [q["id"] for q in QUESTIONS if q["format"] in ("single", "multiple") and not q.get("generated")
           and any(not c.get("why") for c in q["choices"])]
    assert bad == []


def test_trivial_answers_do_not_pass_rubrics():
    for q in QUESTIONS:
        if q["format"] == "rubric":
            assert evaluate("rubric", answer_spec(q), "je ne sais pas").verdict == "incorrect", q["id"]
