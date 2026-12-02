from cybermind.evaluation.evaluator import (
    combine_with_self_assessment, evaluate, normalize,
)

CHOICES = [{"text": "A", "correct": True}, {"text": "B"}, {"text": "C", "correct": True}, {"text": "D"}]


def test_normalize_strips_accents_and_case():
    assert normalize("  Système   ÉLÉVÉ ") == "systeme eleve"


def test_single_choice():
    spec = {"choices": [{"text": "x"}, {"text": "y", "correct": True}]}
    assert evaluate("single", spec, 1).verdict == "correct"
    assert evaluate("single", spec, 0).verdict == "incorrect"
    assert evaluate("single", spec, None).score == 0


def test_multiple_choice_partial_scoring():
    spec = {"choices": CHOICES}
    assert evaluate("multiple", spec, [0, 2]).verdict == "correct"
    half = evaluate("multiple", spec, [0])
    assert half.score == 0.5 and half.verdict == "partial"
    # une bonne + une mauvaise = 0
    assert evaluate("multiple", spec, [0, 1]).score == 0
    # tout cocher n'est jamais « correct »
    assert evaluate("multiple", spec, [0, 1, 2, 3]).verdict != "correct"


def test_numeric_accepts_formatted_answers():
    spec = {"accept": [30], "tolerance": 0}
    assert evaluate("numeric", spec, "30").verdict == "correct"
    assert evaluate("numeric", spec, "32 - 2 = 30").verdict == "correct"
    assert evaluate("numeric", spec, "trente").verdict == "incorrect"
    assert evaluate("numeric", {"accept": [0.5], "tolerance": 0.01}, "0,5").verdict == "correct"


def test_text_patterns_and_partial():
    spec = {"accept": [r"\bls\b.*-\w*a"], "partial": [{"pattern": r"\bls\b", "hint": "il manque l'option"}]}
    assert evaluate("text", spec, "ls -la").verdict == "correct"
    r = evaluate("text", spec, "ls")
    assert r.verdict == "partial" and "option" in r.feedback[0]
    assert evaluate("text", spec, "").verdict == "incorrect"


def test_rubric_reports_missing_criteria_and_accepts_synonyms():
    spec = {"rubric": [
        {"label": "Vérifier le service", "weight": 2, "any": [r"systemctl status", r"etat du service"]},
        {"label": "Lire les journaux", "weight": 1, "any": [r"journalctl", r"logs?"]},
        {"label": "Vérifier l'écoute", "weight": 1, "any": [r"\bss\b", r"netstat"]},
    ]}
    r = evaluate("rubric", spec, "Je regarde l'état du service puis les logs")
    assert r.score == 0.75 and r.verdict == "correct"
    assert [c.label for c in r.missing] == ["Vérifier l'écoute"]
    r2 = evaluate("rubric", spec, "je redémarre")
    assert r2.verdict == "incorrect" and len(r2.missing) == 3


def test_rubric_penalises_dangerous_practice():
    spec = {"rubric": [{"label": "a", "any": ["chmod"]}, {"label": "b", "any": ["chown"]}],
            "penalties": [{"pattern": r"chmod\s+-?r?\s*777", "malus": 0.5, "hint": "777 est dangereux"}]}
    r = evaluate("rubric", spec, "chmod 777 puis chown")
    assert r.score == 0.5 and any("777" in f for f in r.feedback)


def test_invalid_regex_is_treated_literally():
    spec = {"accept": ["a[b"]}
    assert evaluate("text", spec, "a[b").verdict == "correct"


def test_self_assessment_combination():
    assert combine_with_self_assessment(0.8, 0.0) == 0.0
    assert combine_with_self_assessment(0.4, 1.0) == 0.7
