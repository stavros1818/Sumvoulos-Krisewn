"""
app.py — Σύμβουλος απόφασης σε εταιρική κρίση (Streamlit).

Τρέξιμο τοπικά:   streamlit run app.py
"""

import datetime as dt

import streamlit as st

from engine import DEFAULTS, LABELS, OPTIONS, PRESETS, evaluate, report_text

st.set_page_config(page_title="Σύμβουλος Κρίσης", page_icon="🛡️", layout="wide")

FIELDS = [k for k in DEFAULTS if k != "estimated"]

# ---------------------------------------------------------------------------
# Ρυθμίσεις ΤΝ (από τα secrets· αν λείπει το κλειδί, η ΤΝ απλώς δεν εμφανίζεται)
# ---------------------------------------------------------------------------

def secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default

API_KEY = secret("ANTHROPIC_API_KEY")
MODEL = secret("MODEL", "claude-haiku-5-5")
DAILY_LIMIT = int(secret("DAILY_AI_LIMIT", 50))     # συνολικά για όλους τους επισκέπτες
SESSION_LIMIT = int(secret("SESSION_AI_LIMIT", 10))  # ανά επισκέπτη


@st.cache_resource
def usage_counter():
    return {"day": dt.date.today(), "count": 0}


def ai_allowed() -> tuple[bool, str]:
    c = usage_counter()
    if c["day"] != dt.date.today():
        c["day"], c["count"] = dt.date.today(), 0
    if c["count"] >= DAILY_LIMIT:
        return False, "Συμπληρώθηκε το ημερήσιο όριο χρήσης της ΤΝ. Δοκίμασε ξανά αύριο."
    if st.session_state.get("ai_used", 0) >= SESSION_LIMIT:
        return False, "Έφτασες το όριο χρήσεων της ΤΝ για αυτή την επίσκεψη."
    return True, ""


def ai_count():
    usage_counter()["count"] += 1
    st.session_state["ai_used"] = st.session_state.get("ai_used", 0) + 1


# ---------------------------------------------------------------------------
# Κατάσταση πεδίων
# ---------------------------------------------------------------------------

if "init" not in st.session_state:
    st.session_state.update({**DEFAULTS, **PRESETS["Πλαίσιο (κεφ. 6)"]})
    st.session_state["ai_fields"] = set()
    st.session_state["init"] = True


def apply_preset(name):
    st.session_state.update(PRESETS[name])
    st.session_state["ai_fields"] = set()
    st.session_state.pop("ai_info", None)
    st.session_state.pop("draft", None)


def apply_ai(suggestion):
    for k, val in suggestion.items():
        if k in FIELDS:
            st.session_state[k] = val
            st.session_state["ai_fields"].add(k)


def user_changed(key):
    st.session_state["ai_fields"].discard(key)


def label(key, text):
    return text + ("  ·  🤖 πρόταση ΤΝ" if key in st.session_state["ai_fields"] else "")


def seg(key, text, help=None):
    st.radio(label(key, text), options=list(range(len(OPTIONS[key]))),
             format_func=lambda i, k=key: OPTIONS[k][i], key=key, horizontal=True, help=help,
             on_change=user_changed, args=(key,))


# ---------------------------------------------------------------------------
# Κεφαλίδα
# ---------------------------------------------------------------------------

st.title("Σύμβουλος απόφασης σε εταιρική κρίση")
st.write("Καταχώρισε τα δεδομένα της καταγγελίας στα social media. Το εργαλείο υπολογίζει τον κίνδυνο "
         "και προτείνει στρατηγική απάντησης με βάση τη θεωρία SCCT (Coombs). "
         "**Η τελική απόφαση μένει πάντα στον άνθρωπο.**")

pcols = st.columns(len(PRESETS) + 1)
pcols[0].markdown("**Έτοιμα σενάρια:**")
for col, name in zip(pcols[1:], PRESETS):
    col.button(name, on_click=apply_preset, args=(name,), use_container_width=True)

left, right = st.columns([1.05, 1], gap="large")

# ---------------------------------------------------------------------------
# Φόρμα
# ---------------------------------------------------------------------------

with left:
    with st.expander("Ανάλυση κειμένου με ΤΝ (προαιρετικό)", expanded=False):
        st.caption("Συμβουλή: συμπλήρωσε πρώτα μόνος σου τα πεδία και ζήτα την ανάλυση μετά, για σύγκριση.")
        complaint = st.text_area("Επικόλλησε το κείμενο της καταγγελίας και, αν θες, μερικά σχόλια",
                                 key="complaint", height=140)
        company = st.text_input("Όνομα εταιρείας (για το προσχέδιο απάντησης)", key="company")
        if not API_KEY:
            st.info("Η ΤΝ δεν είναι ενεργή σε αυτή την εγκατάσταση (λείπει το κλειδί API). "
                    "Η αξιολόγηση με κανόνες λειτουργεί κανονικά.")
        elif st.button("Πρότεινε τιμές για τα πεδία", disabled=not complaint.strip()):
            ok, why = ai_allowed()
            if not ok:
                st.warning(why)
            else:
                from ai import analyze
                try:
                    with st.spinner("Η ΤΝ διαβάζει το κείμενο…"):
                        sug = analyze(complaint, API_KEY, MODEL)
                    ai_count()
                    st.session_state["ai_info"] = sug
                except Exception as e:
                    st.error(f"Η ανάλυση απέτυχε: {e}")

        sug = st.session_state.get("ai_info")
        if sug:
            parts = []
            if "topics" in sug:
                parts.append("Θέμα: " + ", ".join(OPTIONS["topic"][t] for t in sug["topics"]))
            if "evid" in sug:
                parts.append("Τεκμήρια: " + OPTIONS["evid"][sug["evid"]])
            if "sent" in sug:
                parts.append("Κλίμα: " + OPTIONS["sent"][sug["sent"]])
            st.markdown("**Πρόταση ΤΝ:** " + " · ".join(parts))
            if sug.get("claims"):
                st.markdown("**Ισχυρισμοί:**\n" + "\n".join(f"- {c}" for c in sug["claims"]))
            if sug.get("to_verify"):
                st.markdown("**Προς επαλήθευση εσωτερικά:**\n" + "\n".join(f"- {c}" for c in sug["to_verify"]))
            if sug.get("explanation"):
                st.caption(sug["explanation"])
            b1, b2 = st.columns(2)
            b1.button("Εφάρμοσε την πρόταση στα πεδία", on_click=apply_ai,
                      args=({k: v for k, v in sug.items() if k in FIELDS},))
            b2.button("Απόρριψη", on_click=lambda: st.session_state.pop("ai_info", None))
            st.caption("Η ΤΝ δεν κρίνει τη βασιμότητα. Έλεγξε τις τιμές πριν βασιστείς σε αυτές.")

    st.subheader("1. Η καταγγελία")
    st.multiselect(label("topics", "Τι αφορά; (μπορείς να επιλέξεις περισσότερα)"),
                   options=list(range(len(OPTIONS["topic"]))),
                   format_func=lambda i: OPTIONS["topic"][i], key="topics",
                   on_change=user_changed, args=("topics",),
                   help="Στον δείκτη μετράει το σοβαρότερο θέμα. Η «Ασφάλεια ή υγεία» ενεργοποιεί πάντα προειδοποίηση.")
    seg("evid", "Τι τεκμήρια δημοσίευσε ο καταγγέλλων;")
    seg("who", "Ποιος είναι ο καταγγέλλων;")

    st.subheader("2. Απήχηση")
    seg("eng", "Αλληλεπιδράσεις στις πρώτες ώρες", help="Likes, αναδημοσιεύσεις, σχόλια, συνολικά")
    seg("vel", "Ταχύτητα διάδοσης")
    seg("sent", "Κλίμα στα σχόλια")

    st.subheader("3. Πλαίσιο")
    seg("media", "Έχει περάσει στα ΜΜΕ;")
    st.checkbox(label("pub", "Αφορά δημόσιο χρήμα (επιδότηση, δημόσια σύμβαση)"), key="pub",
                on_change=user_changed, args=("pub",))
    st.checkbox(label("hist", "Η εταιρεία έχει περάσει παρόμοια κρίση στο παρελθόν"), key="hist",
                on_change=user_changed, args=("hist",))
    seg("rep", "Φήμη της εταιρείας πριν από την κρίση")
    seg("prior", "Έχει ήδη απαντήσει δημόσια η εταιρεία;")

    st.subheader("4. Ευθύνη (εσωτερική εκτίμηση)")
    seg("doc", "Τεκμηρίωση: τι γνωρίζετε για τα γεγονότα;",
        help="Η κατάσταση των στοιχείων που έχει η εταιρεία, όχι αυτών του καταγγέλλοντα.")
    seg("nature", "Φύση του περιστατικού: πώς προέκυψε;",
        help="Αυτό ορίζει την κατηγορία ευθύνης της SCCT. Μια αληθής καταγγελία δεν σημαίνει "
             "απαραίτητα αποτρέψιμη κρίση.")
    seg("attr", "Πόση ευθύνη αποδίδει το κοινό;",
        help="Κρίνεται από το περιεχόμενο των σχολίων, όχι μόνο από τον αριθμό ή το συναίσθημά τους.")
    seg("data", "Έχετε στοιχεία που μπορείτε να δημοσιοποιήσετε;")

    st.subheader("5. Αβεβαιότητα")
    st.multiselect("Ποια πεδία βασίζονται σε εκτίμηση και όχι σε επιβεβαιωμένα στοιχεία;",
                   options=FIELDS, format_func=lambda k: LABELS[k], key="estimated")

# ---------------------------------------------------------------------------
# Αποτέλεσμα
# ---------------------------------------------------------------------------

values = {k: st.session_state[k] for k in DEFAULTS}
if not values["topics"]:
    values["topics"] = DEFAULTS["topics"]
r = evaluate(values)

with right:
    if r.safety_alert:
        st.error("**⚠️ Πιθανός κίνδυνος για την ασφάλεια ή την υγεία.** Άμεση διερεύνηση και "
                 "προστατευτική ενημέρωση, ανεξάρτητα από τον δείκτη.")

    with st.container(border=True):
        c1, c2 = st.columns([1, 2])
        c1.metric("Δείκτης κινδύνου", f"{r.score}/100")
        icon = ["⚪", "🔵", "🟠", "🔴"][r.level]
        c2.markdown(f"### {icon} Κίνδυνος: {r.level_name}")
        c2.progress(r.score / 100)
        c2.caption(f"Κατηγορία SCCT: {r.cluster}")

        st.markdown("**Προτεινόμενη στρατηγική**")
        st.markdown(f"## {r.strategy}")
        f1, f2, f3 = st.columns(3)
        f1.markdown(f"**Χρόνος**  \n{r.timing}")
        f2.markdown(f"**Ποιος μιλά**  \n{r.spokesperson}")
        f3.markdown(f"**Κανάλι**  \n{r.channel}")

        st.markdown("#### Βήματα")
        st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(r.steps, 1)))
        if r.next_step:
            st.info("**Επόμενο βήμα:** " + r.next_step)

    st.error("**Τι να μην κάνεις**\n\n" + "\n".join(f"- {d}" for d in r.donts))

    with st.container(border=True):
        st.markdown("#### Από τι προκύπτει ο δείκτης")
        for name, pts, mx in r.parts:
            st.progress(pts / mx, text=f"{name}: {pts}/{mx}")
        with st.expander("Μονάδες ανά παράγοντα"):
            st.table([{"Ομάδα": g, "Παράγοντας": f, "Τιμή": v, "Μονάδες": p} for g, f, v, p in r.breakdown])
            st.caption("Κάθε ομάδα μετρά έως το μέγιστό της: Σοβαρότητα 20, Αξιοπιστία 20, "
                       "Απήχηση 35, Πλαίσιο 25.")
        for reason in r.reasons:
            st.caption("• " + reason)
        if r.estimated:
            st.warning("**Πεδία με εκτίμηση:** " + ", ".join(r.estimated) +
                       ". Η βαθμολογία είναι τόσο αξιόπιστη όσο αυτές οι εκτιμήσεις.")
        if st.session_state["ai_fields"]:
            st.caption("🤖 Πεδία με τιμή από την ΤΝ: " +
                       ", ".join(LABELS[k] for k in sorted(st.session_state["ai_fields"])))
        st.markdown("**Επανεκτίμηση αν** " + ", ".join(r.reassess) + ".")

    if API_KEY:
        with st.container(border=True):
            st.markdown("#### Προσχέδιο απάντησης (ΤΝ)")
            if st.button("Γράψε προσχέδιο με βάση τη στρατηγική",
                         disabled=not st.session_state.get("complaint", "").strip()):
                ok, why = ai_allowed()
                if not ok:
                    st.warning(why)
                else:
                    from ai import draft_reply
                    try:
                        with st.spinner("Η ΤΝ γράφει…"):
                            st.session_state["draft"] = draft_reply(
                                st.session_state["complaint"], r, st.session_state.get("company", ""),
                                API_KEY, MODEL)
                        ai_count()
                    except Exception as e:
                        st.error(f"Η σύνταξη απέτυχε: {e}")
            if st.session_state.get("draft"):
                st.text_area("Προσχέδιο (επεξεργάσιμο)", st.session_state["draft"], height=160)
                st.caption("Είναι προσχέδιο. Συμπλήρωσε όσα σημεία γράφουν [ΣΤΟΙΧΕΙΟ], έλεγξέ το και "
                           "δημοσίευσέ το μόνο με την έγκριση υπεύθυνου.")
            elif not st.session_state.get("complaint", "").strip():
                st.caption("Επικόλλησε πρώτα το κείμενο της καταγγελίας στην ενότητα «Ανάλυση κειμένου με ΤΝ».")

    st.download_button("Λήψη αναφοράς (.txt)", report_text(r), file_name="axiologisi-krisis.txt")

st.divider()
st.caption("Πώς υπολογίζεται: ο δείκτης κινδύνου (0–100) αθροίζει σοβαρότητα (έως 20), αξιοπιστία "
           "(έως 20), απήχηση (έως 35) και πλαίσιο (έως 25). Η κατηγορία ευθύνης της SCCT προκύπτει από τη "
           "φύση του περιστατικού και ανεβαίνει κατά ένα επίπεδο με ιστορικό κρίσεων ή κακή φήμη. Η στρατηγική "
           "προκύπτει από την τεκμηρίωση και την κατηγορία ευθύνης. Πρωτότυπο για ακαδημαϊκή χρήση· τα βάρη και "
           "τα χρονικά όρια είναι αρχικές εκτιμήσεις και χρειάζονται επικύρωση από επαγγελματίες επικοινωνίας.")
