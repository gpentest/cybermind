from cybermind.learning.levels import domain_level, global_level


def test_level_requires_mastery_not_volume():
    # 50 questions vues au niveau 1, mais mal maîtrisées : rien n'est validé
    d = domain_level("linux", {1: [0.3] * 50}, {1: 60, 2: 60})
    assert d.achieved == 0 and d.working == 1 and d.title == "Débutant"


def test_levels_validate_in_order():
    m = {1: [0.9] * 4, 2: [0.8] * 4, 3: [0.9] * 10}
    d = domain_level("net", m, {1: 10, 2: 10, 3: 10, 4: 10})
    assert d.achieved == 3 and d.working == 4 and d.title == "Intermédiaire"
    # Un niveau 3 parfait ne valide rien si le niveau 2 manque
    d = domain_level("net", {1: [0.9] * 4, 3: [0.9] * 10}, {1: 10, 2: 10, 3: 10})
    assert d.achieved == 1


def test_small_levels_require_all_available():
    d = domain_level("ot", {1: [0.9, 0.9]}, {1: 2})
    assert d.achieved == 1


def test_global_level_is_floor_of_mean():
    a = domain_level("a", {1: [0.9] * 4, 2: [0.9] * 4}, {1: 4, 2: 4})
    b = domain_level("b", {1: [0.9] * 4}, {1: 4})
    assert global_level([a, b]) == 1
