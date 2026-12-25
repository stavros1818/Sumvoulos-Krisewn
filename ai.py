"""
ai.py — Το κομμάτι της ΤΝ στον Σύμβουλο Κρίσης (ενότητα 5.4 της εργασίας).

Η ΤΝ ΔΕΝ αποφασίζει τη στρατηγική. Αυτό το κάνει η μηχανή κανόνων (engine.py).
Η ΤΝ βοηθά σε δύο σημεία:
  1. Διαβάζει το κείμενο της καταγγελίας και των σχολίων και προτείνει τιμές για τρία πεδία
     (θέμα, τεκμήρια, κλίμα). Καταγράφει επίσης τους ισχυρισμούς και τα σημεία που χρειάζονται
     επαλήθευση. Δεν κρίνει τη βασιμότητα: αυτή απαιτεί εσωτερικά στοιχεία της εταιρείας.
  2. Γράφει προσχέδιο δημόσιας απάντησης που ακολουθεί τη στρατηγική των κανόνων,
     χωρίς να επινοεί αριθμούς ή στοιχεία.

Χρησιμοποιεί το Claude API της Anthropic. Το κλειδί μπαίνει στα secrets του Streamlit
(ANTHROPIC_API_KEY) και δεν εμφανίζεται ποτέ στον κώδικα.
"""

import json
import re

import anthropic

from engine import OPTIONS, Result

DEFAULT_MODEL = "claude-haiku-5-5"  # φθηνό και γρήγορο, αρκεί για αυτή τη δουλειά

AI_FIELDS = ["topics", "evid", "sent"]   # πεδία της φόρμας που μπορεί να προτείνει η ΤΝ


def _client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key, timeout=30.0, max_retries=1)


def _opts(key: str) -> str:
    return ", ".join(f"{i}={o}" for i, o in enumerate(OPTIONS[key]))


def _json_from(raw: str) -> dict:
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise ValueError("Η ΤΝ δεν επέστρεψε έγκυρη απάντηση. Δοκίμασε ξανά.")
    return json.loads(match.group(0))


def analyze(text: str, api_key: str, model: str = DEFAULT_MODEL) -> dict:
    """Επιστρέφει {"topics": [int], "evid": int, "sent": int,
    "claims": [str], "to_verify": [str], "explanation": str}."""
    prompt = f"""Είσαι αναλυτής επικοινωνίας κρίσεων. Διάβασε την παρακάτω καταγγελία από τα social media
(και ό,τι σχόλια υπάρχουν) και κατάταξέ τη. Δώσε μόνο αριθμούς επιλογών.

- "topics" (Θέμα, ένα ή περισσότερα): {_opts("topic")}
- "evid" (Τεκμήρια που δημοσίευσε ο καταγγέλλων): {_opts("evid")}
- "sent" (Κλίμα των σχολίων): {_opts("sent")}

Επιπλέον γράψε:
- "claims": τους συγκεκριμένους ισχυρισμούς της καταγγελίας (έως 4, σύντομα)
- "to_verify": τι πρέπει να ελέγξει η εταιρεία εσωτερικά για να κρίνει αν ισχύουν (έως 4, σύντομα)
- "explanation": δύο-τρεις προτάσεις για το πώς κατέληξες στις τιμές

ΜΗΝ κρίνεις αν η καταγγελία είναι αληθινή· αυτό απαιτεί στοιχεία που δεν έχεις.
Λάβε υπόψη ότι η ειρωνεία και ο σαρκασμός αλλάζουν το νόημα.

Απάντησε ΜΟΝΟ με JSON, χωρίς άλλο κείμενο, στα ελληνικά, σε αυτή τη μορφή:
{{"topics": [1], "evid": 0, "sent": 0, "claims": ["..."], "to_verify": ["..."], "explanation": "..."}}

Κείμενο:
<<<
{text}
>>>"""
    msg = _client(api_key).messages.create(
        model=model, max_tokens=900, messages=[{"role": "user", "content": prompt}]
    )
    data = _json_from("".join(b.text for b in msg.content if b.type == "text"))

    out = {
        "explanation": str(data.get("explanation", "")),
        "claims": [str(c) for c in data.get("claims", [])][:4],
        "to_verify": [str(c) for c in data.get("to_verify", [])][:4],
    }
    topics = data.get("topics", [])
    if isinstance(topics, int):
        topics = [topics]
    topics = sorted({int(t) for t in topics if str(t).lstrip("-").isdigit() and 0 <= int(t) < len(OPTIONS["topic"])})
    if topics:
        out["topics"] = topics
    for f in ("evid", "sent"):
        try:
            i = int(data.get(f))
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(OPTIONS[f]):
            out[f] = i
    return out


def draft_reply(text: str, result: Result, company: str, api_key: str, model: str = DEFAULT_MODEL) -> str:
    """Γράφει προσχέδιο δημόσιας απάντησης που ακολουθεί τη στρατηγική των κανόνων."""
    extra = ""
    if result.strategy.startswith("Προσωρινή") or "Προσωρινή" in result.strategy:
        extra = ("Είναι ΠΡΟΣΩΡΙΝΗ ενημέρωση: αναγνώρισε την ανησυχία, πες ότι το θέμα ελέγχεται και πότε θα "
                 "υπάρξει νεότερη ενημέρωση. Ούτε παραδοχή ούτε διάψευση.\n")
    prompt = f"""Είσαι υπεύθυνος επικοινωνίας της εταιρείας «{company or 'η εταιρεία'}».
Γράψε ΠΡΟΣΧΕΔΙΟ δημόσιας απάντησης στα ελληνικά στην παρακάτω καταγγελία στα social media.

Η απάντηση ΠΡΕΠΕΙ να ακολουθεί αυτή τη στρατηγική: {result.strategy}
{extra}Βήματα που πρέπει να καλύπτει:
{chr(10).join('- ' + s for s in result.steps)}

Απαγορεύεται:
{chr(10).join('- ' + d for d in result.donts)}

Κανόνες ύφους: ήρεμο, ανθρώπινο, χωρίς εταιρική ορολογία, έως 80 λέξεις.
Μην επινοείς αριθμούς, ημερομηνίες ή στοιχεία· όπου χρειάζεται στοιχείο, γράψε [ΣΤΟΙΧΕΙΟ: ...]
για να το συμπληρώσει ο χρήστης.
Δώσε μόνο το κείμενο της απάντησης.

Καταγγελία:
<<<
{text}
>>>"""
    msg = _client(api_key).messages.create(
        model=model, max_tokens=500, messages=[{"role": "user", "content": prompt}]
    )
    return "".join(b.text for b in msg.content if b.type == "text").strip()
