"""University entry points (μόρια) for the Panhellenic exams.

The numbers live in data/moria.json, one school per line. They come from the
Ministry of Education and change every year:

* weights       ΓΕΛ: decision Φ.253/174569/Α5/22-12-2026.
                ΕΠΑΛ: ΦΕΚ Β' 1123/2025 as amended by 6885/2025 and 7239/2026.
* ebe, base     the 2026 tables: minimum entry mark, and the points of the
                last student admitted (day schools, general series).
* special       which special subjects: ΦΕΚ Β' 7261/2024.

"changed" marks the fields whose weights differ from the year the base comes
from, where the comparison is only indicative.
"""

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "moria.json"

# How far below last year's base still counts as "close".
CLOSE_POINTS = 500

LANGUAGE = "Νεοελληνική Γλώσσα και Λογοτεχνία"
ALGEBRA = "Μαθηματικά (Άλγεβρα)"
GREEK = "Νέα Ελληνικά"

# The order of the subjects is the order of the weights in the data file.
# ΕΠΑΛ specialty subjects 1 and 2 are ordered as in ΦΕΚ Β' 2374/2025.
GROUPS = {
    "epal": {
        "11": ("Μηχανολογίας", [
            ALGEBRA, GREEK, "Στοιχεία Μηχανών",
            "2ο μάθημα ειδικότητας (ΜΕΚ ΙΙ, Ψύξη – Κλιματισμός, "
            "Κεντρικές Θερμάνσεις ή Κινητήρες Αεροσκαφών)",
        ]),
        "12": ("Ηλεκτρολογίας, Ηλεκτρονικής και Αυτοματισμού", [
            ALGEBRA, GREEK, "Ηλεκτροτεχνία 2 ή Δίκτυα Υπολογιστών",
            "Ηλεκτρικές Μηχανές ή Ψηφιακά Συστήματα",
        ]),
        "24": ("Γεωπονίας, Τροφίμων και Περιβάλλοντος", [
            ALGEBRA, GREEK, "Σύγχρονες Γεωργικές Επιχειρήσεις",
            "Αρχές Βιολογικής Γεωργίας",
        ]),
        "22": ("Διοίκησης και Οικονομίας", [
            ALGEBRA, GREEK, "Αρχές Οικονομικής Θεωρίας",
            "Αρχές Οργάνωσης και Διοίκησης",
        ]),
        "14": ("Δομικών Έργων και Αρχιτεκτονικού Σχεδιασμού", [
            ALGEBRA, GREEK, "Αρχιτεκτονικό Σχέδιο", "Οικοδομική",
        ]),
        "16": ("Εφαρμοσμένων Τεχνών", [
            ALGEBRA, GREEK, "Ιστορία Σύγχρονης Τέχνης", "Τεχνολογία Υλικών",
        ]),
        "31": ("Ναυτιλιακών Επαγγελμάτων", [
            ALGEBRA, GREEK, "Ναυτικές Μηχανές ή Ναυσιπλοΐα ΙΙ", "Ναυτικό Δίκαιο",
        ]),
        "21": ("Πληροφορικής", [
            ALGEBRA, GREEK, "Προγραμματισμός Υπολογιστών", "Δίκτυα Υπολογιστών",
        ]),
        "23": ("Υγείας – Πρόνοιας – Ευεξίας", [
            ALGEBRA, GREEK, "Ανατομία – Φυσιολογία ΙΙ", "Υγιεινή",
        ]),
    },
    "gel": {
        "1": ("1ο πεδίο – Ανθρωπιστικές, Νομικές και Κοινωνικές Επιστήμες", [
            LANGUAGE, "Αρχαία Ελληνικά", "Ιστορία", "Λατινικά",
        ]),
        "2": ("2ο πεδίο – Θετικές και Τεχνολογικές Επιστήμες", [
            LANGUAGE, "Φυσική", "Χημεία", "Μαθηματικά",
        ]),
        "3": ("3ο πεδίο – Επιστήμες Υγείας και Ζωής", [
            LANGUAGE, "Φυσική", "Χημεία", "Βιολογία",
        ]),
        "4": ("4ο πεδίο – Επιστήμες Οικονομίας και Πληροφορικής", [
            LANGUAGE, "Μαθηματικά", "Πληροφορική", "Οικονομία",
        ]),
    },
}

SPECIAL_SUBJECTS = {
    "en": "Αγγλικά",
    "fr": "Γαλλικά",
    "de": "Γερμανικά",
    "it": "Ιταλικά",
    "es": "Ισπανικά",
    "fs": "Ελεύθερο Σχέδιο",
    "gs": "Γραμμικό Σχέδιο",
    "mt": "Μουσική Αντίληψη, Θεωρία και Αρμονία",
    "mp": "Μουσική Εκτέλεση και Ερμηνεία",
    "pe": "Αγωνίσματα (ΤΕΦΑΑ)",
}

PASS, CLOSE, SPECIAL, FAIL, UNKNOWN = "pass", "close", "special", "fail", "unknown"
STATUS_LABELS = {
    PASS: "Περνάς",
    CLOSE: "Για λίγο",
    SPECIAL: "Θέλει ειδικό μάθημα",
    FAIL: "Δεν περνάς",
    UNKNOWN: "Χωρίς βάση 2026",
}

GRADE = re.compile(r"[0-9]{1,2}(?:[.,][0-9]{1,2})?")


@lru_cache(maxsize=1)
def data():
    # Decimal, not float: a mean of exactly 8.26 has to equal a limit of 8.26.
    with DATA_FILE.open(encoding="utf-8") as handle:
        return json.load(handle, parse_float=Decimal)


@lru_cache(maxsize=None)
def special_for(kind, group):
    """Special subjects that some school open to this group asks for."""
    wanted = {
        subject
        for school in data()[kind]
        if group in school["weights"]
        for need in school.get("special", [])
        for subject in need["any"]
    }
    return [key for key in SPECIAL_SUBJECTS if key in wanted]


def parse_grade(text):
    """'17,5' or '17.5' as a Decimal between 0 and 20; None when it is neither."""
    text = text.strip()
    if not GRADE.fullmatch(text):
        return None
    grade = Decimal(text.replace(",", "."))
    return grade if grade <= 20 else None


def _round(value, step):
    return value.quantize(Decimal(step), rounding=ROUND_HALF_UP)


def _greek(number):
    return str(number).replace(".", ",")


def _special(school, grades):
    """Points from special subjects, the ones missing, the ones below the limit."""
    points, missing, below = Decimal(0), [], []
    for need in school.get("special", []):
        take = need.get("take", 1)
        # Where the student may choose the language, the best grade counts.
        given = sorted(
            ((grades[s], s) for s in need["any"] if s in grades), reverse=True
        )[:take]
        if len(given) < take:
            names = " ή ".join(SPECIAL_SUBJECTS[s] for s in need["any"])
            missing.append(f"δύο από: {names}" if take == 2 else names)
        for grade, subject in given:
            points += grade * need["w"] * 10
            if need["e"] is not None and grade < need["e"]:
                below.append(f"{SPECIAL_SUBJECTS[subject]} ({_greek(need['e'])})")
    return points, missing, below


def evaluate(kind, group, grades, specials):
    """Every school open to this group, with the student's points and chances."""
    mean = _round(sum(grades) / 4, "0.01")
    results = []
    for school in data()[kind]:
        weights = school["weights"].get(group)
        if not weights:
            continue
        extra, missing, below = _special(school, specials)
        points = sum((g * w * 10 for g, w in zip(grades, weights)), extra)
        points = int(_round(points, "1"))
        base, ebe = school["base"], school["ebe"]
        diff = None if base is None else points - base

        reasons = []
        if ebe is not None and mean < ebe:
            reasons.append(f"Μ.Ο. κάτω από την ΕΒΕ ({_greek(ebe)})")
        reasons += [f"Κάτω από την ΕΒΕ του ειδικού: {item}" for item in below]
        if missing:
            status = FAIL if reasons else SPECIAL
        elif reasons:
            status = FAIL
        elif diff is None:
            status = UNKNOWN
        elif diff >= 0:
            status = PASS
        else:
            status = CLOSE if diff >= -CLOSE_POINTS else FAIL
        results.append({
            "code": school["code"],
            "name": school["name"],
            "uni": school["uni"],
            "weights": weights,
            # Points without the special subject would only mislead.
            "points": None if missing else points,
            "base": base,
            "ebe": ebe,
            "diff": None if missing else diff,
            "missing": missing,
            "reasons": reasons,
            "changed": group in school.get("changed", []),
            "status": status,
            "status_label": STATUS_LABELS[status],
        })

    order = list(STATUS_LABELS)
    results.sort(key=lambda r: (
        order.index(r["status"]),
        # Passed: the hardest school first. The rest: the nearest miss first.
        -(r["base"] or 0) if r["status"] in (PASS, SPECIAL) else -(
            r["diff"] if r["diff"] is not None else -99999
        ),
        r["name"],
    ))
    return mean, results
