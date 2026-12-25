"""
test_engine.py — Σενάρια ελέγχου της μηχανής κανόνων.

Τρέξιμο:   python -m pytest -q      (ή απλώς: python test_engine.py)

Κάθε σενάριο ελέγχει ότι η εφαρμογή κάνει ό,τι περιγράφει το κεφάλαιο 5,
και ότι η περίπτωση του κεφαλαίου 6 δίνει τους ίδιους αριθμούς με την εργασία.
"""

from engine import (PRESETS, evaluate, DOC_UNVERIFIED, DOC_INVESTIGATING, DOC_PARTIAL,
                    DOC_CONFIRMED, DOC_INACCURATE, NAT_UNKNOWN, NAT_EXTERNAL, NAT_ACCIDENTAL,
                    NAT_PREVENTABLE)

PLAISIO = PRESETS["Πλαίσιο (κεφ. 6)"]


def run(**changes):
    return evaluate({**PLAISIO, **changes})


# --- Κεφάλαιο 6: οι αριθμοί της εργασίας -------------------------------------

def test_plaisio_index_67():
    r = run()
    assert r.score == 67 and r.level_name == "Υψηλός"
    assert [p for _, p, _ in r.parts] == [9, 10, 35, 13]


def test_plaisio_scenarios_of_chapter_6():
    assert run(media=2).score == 79 and run(media=2).level_name == "Κρίσιμος"
    assert run(prior=2).score == 73
    assert run(eng=2, vel=1).score == 54
    assert run(topics=[4]).score == 74
    assert run(rep=0).score == 66


def test_plaisio_strategy_is_provisional_then_depends_on_check():
    r = run()
    assert r.strategy == "Προσωρινή ενημέρωση και διερεύνηση"
    assert r.cluster.startswith("Ακούσια")
    assert r.next_step
    # μετά τον έλεγχο (Πίνακας εκδοχών του 6.6)
    assert run(doc=DOC_PARTIAL).strategy == "Διευκρίνιση με μερική παραδοχή"
    assert run(doc=DOC_CONFIRMED, nature=NAT_PREVENTABLE).strategy.startswith("Αναγνώριση ευθύνης")


def test_plaisio_after_denial_corrects_course():
    r = run(prior=2)
    assert r.steps[0].startswith("Διόρθωσε πορεία")


# --- Κεφάλαιο 5: κανόνες -----------------------------------------------------

def test_group_caps():
    r = evaluate({"eng": 3, "vel": 2, "who": 3, "media": 2, "pub": True, "sent": 3,
                  "prior": 2, "hist": True, "rep": 2, "evid": 3, "topics": [3]})
    assert [p for _, p, _ in r.parts] == [20, 20, 35, 25] and r.score == 100


def test_multiple_topics_take_the_most_serious():
    assert evaluate({"topics": [0, 4]}).parts[0][1] == 16


def test_nature_not_truth_sets_cluster():
    # επιβεβαιωμένη καταγγελία αλλά ακούσιο σφάλμα: όχι αποτρέψιμη
    r = evaluate({"doc": DOC_CONFIRMED, "nature": NAT_ACCIDENTAL, "eng": 2})
    assert r.cluster.startswith("Ακούσια")
    assert r.strategy == "Εξήγηση και διορθωτική ενέργεια"


def test_unknown_nature_gives_no_cluster_and_provisional():
    r = evaluate({"doc": DOC_CONFIRMED, "nature": NAT_UNKNOWN, "eng": 2})
    assert "Δεν έχει προσδιοριστεί" in r.cluster
    assert r.strategy == "Προσωρινή ενημέρωση και διερεύνηση"


def test_intensifiers_move_one_cluster_up():
    r = evaluate({"doc": DOC_CONFIRMED, "nature": NAT_ACCIDENTAL, "hist": True, "eng": 2})
    assert r.cluster.startswith("Αποτρέψιμη")
    assert any("Coombs, 2007" in x for x in r.reasons)


def test_denial_only_when_false_and_data():
    r = evaluate({"doc": DOC_INACCURATE, "nature": NAT_EXTERNAL, "data": 0, "eng": 2})
    assert r.strategy == "Τεκμηριωμένη διευκρίνιση ή διάψευση"
    r = evaluate({"doc": DOC_INACCURATE, "nature": NAT_EXTERNAL, "data": 2, "eng": 2})
    assert r.strategy == "Διόρθωση της πληροφορίας"


def test_unverified_gives_provisional():
    r = evaluate({"doc": DOC_UNVERIFIED, "nature": NAT_ACCIDENTAL, "eng": 2})
    assert r.strategy == "Προσωρινή ενημέρωση και διερεύνηση"


def test_safety_overrides_low_score():
    r = evaluate({"topics": [3], "eng": 0, "evid": 1, "doc": DOC_UNVERIFIED})
    assert r.level_name == "Μέτριος" or r.level_name == "Χαμηλός"
    assert r.safety_alert
    assert r.strategy.startswith("Προτεραιότητα προστατευτικών ενεργειών")
    assert r.steps[0].startswith("Πρώτα η ασφάλεια")
    assert r.timing == "Εντός 3 ωρών"


def test_safety_step_in_every_strategy():
    for doc, nat in [(DOC_CONFIRMED, NAT_ACCIDENTAL), (DOC_CONFIRMED, NAT_PREVENTABLE),
                     (DOC_INACCURATE, NAT_EXTERNAL), (DOC_INVESTIGATING, NAT_UNKNOWN)]:
        r = evaluate({"topics": [3], "doc": doc, "nature": nat, "eng": 2, "data": 0})
        assert r.steps[0].startswith("Πρώτα η ασφάλεια"), (doc, nat)


def test_low_risk_monitoring():
    r = PRESETS["Μεμονωμένο παράπονο"]
    res = evaluate(r)
    assert res.level_name == "Χαμηλός"
    assert res.strategy == "Παρακολούθηση και ιδιωτική επικοινωνία"


def test_estimated_fields_are_reported():
    r = run()
    assert "Κάλυψη ΜΜΕ" in r.estimated and "Προηγούμενη φήμη" in r.estimated


if __name__ == "__main__":
    import sys
    tests = [(n, f) for n, f in globals().items() if n.startswith("test_")]
    failed = 0
    for name, f in tests:
        try:
            f(); print("OK  ", name)
        except AssertionError as e:
            failed += 1; print("FAIL", name, e)
    print(f"\n{len(tests) - failed}/{len(tests)} σενάρια πέτυχαν")
    sys.exit(1 if failed else 0)
