"""Idempotent clinical safety remediation for dawaa_en.db (DB v6)."""
import gzip
import html
import json
from pathlib import Path
import re
import shutil
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
RAW_DB = ROOT / "output/dawaa.db"
OUT_DB = ROOT / "output/dawaa_en.db"
ASSET_GZ = ROOT.parent / "dawaa_app/assets/db/dawaa_en.db.gz"
AUDIT_MD = ROOT.parent / "clinical_safety_audit.md"

# Load shared lexicon/helper definitions from 10_format_monographs_and_keywords without running its top-level script.
# Because script 10 executes at import time, we redefine the clean formatting/keyword helpers directly below.

AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")

BEHEADED_FIXES = [
    (re.compile(r"^he (following|most|recommended|safety|use|usual|initial|dosage|dose|risk|incidence|clinical|concomitant|majority|primary|long-term)\b", re.I), r"The \1"),
    (re.compile(r"^his (drug|medicine|medication|product|combination|warning|section)\b", re.I), r"This \1"),
    (re.compile(r"^hese (drugs|reactions|effects|events|patients|findings)\b", re.I), r"These \1"),
    (re.compile(r"^ost (common|frequently|patients|adverse)\b", re.I), r"Most \1"),
    (re.compile(r"^o not\b", re.I), "Do not"),
    (re.compile(r"^o (minimize|reduce|avoid|prevent|treat|maintain|achieve|improve|ensure|lower)\b", re.I), r"To \1"),
    (re.compile(r"^o[\-‑–]administration\b", re.I), "Co-administration"),
    (re.compile(r"^o[\-‑–]administer", re.I), "Co-administer"),
    (re.compile(r"^oadministration\b", re.I), "Coadministration"),
    (re.compile(r"^ee full\b", re.I), "See full"),
    (re.compile(r"^e the (lowest|recommended|usual)\b", re.I), r"Use the \1"),
    (re.compile(r"^ever share\b", re.I), "Never share"),
    (re.compile(r"^atal medication\b", re.I), "Fatal medication"),
    (re.compile(r"^astrointestinal\b", re.I), "Gastrointestinal"),
    (re.compile(r"^irrhosis\b", re.I), "Cirrhosis"),
    (re.compile(r"^pioid\b", re.I), "Opioid"),
    (re.compile(r"^ife[- ]threatening\b", re.I), "Life-threatening"),
    (re.compile(r"^utalbital\b", re.I), "Butalbital"),
    (re.compile(r"^alproic\b", re.I), "Valproic"),
    (re.compile(r"^alproate\b", re.I), "Valproate"),
    (re.compile(r"^ndividualize\b", re.I), "Individualize"),
    (re.compile(r"^dults?\b", re.I), "Adults"),
    (re.compile(r"^erious\b", re.I), "Serious"),
    (re.compile(r"^ymptomatic\b", re.I), "Symptomatic"),
    (re.compile(r"^ables?\s+\d", re.I), lambda m: "T" + m.group(0).lower()),
    (re.compile(r"^ake\b", re.I), "Take"),
    (re.compile(r"^ndications?\b", re.I), "Indication"),
    (re.compile(r"^astric\b", re.I), "Gastric"),
    (re.compile(r"^atients\b", re.I), "Patients"),
    (re.compile(r"^ediatric\b", re.I), "Pediatric"),
    (re.compile(r"^reatment\b", re.I), "Treatment"),
    (re.compile(r"^oncomitant\b", re.I), "Concomitant"),
    (re.compile(r"^onitor\b", re.I), "Monitor"),
    (re.compile(r"^iscontinue\b", re.I), "Discontinue"),
    (re.compile(r"^ontraindicated\b", re.I), "Contraindicated"),
    (re.compile(r"^ypersensitivity\b", re.I), "Hypersensitivity"),
    (re.compile(r"^ecommended\b", re.I), "Recommended"),
    (re.compile(r"^nitiate\b", re.I), "Initiate"),
    (re.compile(r"^epatic\b", re.I), "Hepatic"),
    (re.compile(r"^enal\b", re.I), "Renal"),
    (re.compile(r"^regnancy\b", re.I), "Pregnancy"),
    (re.compile(r"^actation\b", re.I), "Lactation"),
    (re.compile(r"^verdo", re.I), "Overdo"),
    (re.compile(r"^hronic\b", re.I), "Chronic"),
    (re.compile(r"^evere\b", re.I), "Severe"),
    (re.compile(r"^linical\b", re.I), "Clinical"),
    (re.compile(r"^dverse\b", re.I), "Adverse"),
    (re.compile(r"^ombination\b", re.I), "Combination"),
    (re.compile(r"^rior\b", re.I), "Prior"),
    (re.compile(r"^void\b", re.I), "Avoid"),
    (re.compile(r"^osage\b", re.I), "Dosage"),
    (re.compile(r"^ose\b", re.I), "Dose"),
    (re.compile(r"^se (with|of|in|only|the)\b", re.I), r"Use \1"),
    (re.compile(r"^n (adults|patients|children|pediatric|general|clinical|elderly)\b", re.I), r"In \1"),
    (re.compile(r"^f (a |the |signs|symptoms|rash|you|hypersensitivity)\b", re.I), r"If \1"),
    (re.compile(r"^or (the |patients|adults|children|pediatric|treatment|management|subcutaneous|status|intravenous|oral)\b", re.I), r"For \1"),
    (re.compile(r"^istory\b", re.I), "History"),
    (re.compile(r"^is (a combination|indicated|an? )\b", re.I), r"This medicine is \1"),
]

DROP_SENTENCE_RE = re.compile(
    r"("
    r"clinical trials are conducted under widely varying|"
    r"cannot be directly compared to rates|"
    r"may not reflect the rates observed in practice|"
    r"to report suspected adverse reactions|"
    r"1-800-fda|medwatch|www\.fda\.gov|"
    r"see full prescribing information|see medication guide|see patient information|"
    r"keep out of reach of children|rx only|store at \d+|controlled room temperature|"
    r"following (serious )?adverse reactions are (also )?(discussed|described)|"
    r"discussed in (greater|more) detail|elsewhere in (the )?(prescribing information|labeling)|"
    r"\btables?\s+\d+[\w\s,]{0,30}(summarizes?|lists?|presents?|shows?|includes?)|"
    r"\bfigures?\s+\d+[\w\s,]{0,20}(shows?|illustrates?)|"
    r"has been evaluated for safety in (more than )?[\d,]+|"
    r"the safety of .{1,45} was evaluated in [\d,]+|"
    r"in (randomized|double-blind|placebo-controlled|open-label|multicenter) (clinical )?(trials?|studies) (of|involving|in) [\d,]+|"
    r"consult the labeling of concomitantly used drugs|"
    r"the clinical importance and the mechanisms behind these interactions are not always known|"
    r"no information is available on the quantitative effects|"
    r"the estimated background risk of major birth defects|"
    r"all pregnancies have a background risk|"
    r"in the u\.s\. general population|"
    r"for additional information,? (see|refer)|"
    r"postmarketing experience: because these reactions are reported voluntarily|"
    r"not always possible to reliably estimate their frequency|"
    r"hyperlink reference not valid|"
    r"\berror!\s*$|"
    r"important administration instructions\b.*$|"
    r"\b(indicated for the|for the treatment of|in the conditions listed below)\.$"
    r")",
    re.IGNORECASE,
)

IUPAC_RE = re.compile(r"\d+-\[|\d+,\d+-[a-z]+|dihydro-\d+H-|piperidin-\d+-yl|pyrrolidin-\d+-yl", re.IGNORECASE)

STRIP_PATTERNS = [
    (re.compile(r"\[see [^\]]+\]", re.I), ""),
    (re.compile(r"\(see [^\)]+\)", re.I), ""),
    (re.compile(r"\(\s*Error![^\)]*\)", re.I), ""),
    (re.compile(r"Error!\s*Hyperlink reference not valid\.?", re.I), ""),
    (re.compile(r"\[\s*\d+(?:\.\d+)*\s*\]"), ""),
    (re.compile(r"\(\s*\d+(?:\.\d+)+\s*\)"), ""),
    (re.compile(r"\b\d+\.\d+\s+[A-Z][A-Za-z0-9\s/\-]{2,50}(?=\s+[A-Z][a-z])"), ""),
    (re.compile(r"^(?:\d+(?:\.\d+)*\s+)?(?:INDICATIONS AND USAGE|DOSAGE AND ADMINISTRATION|CONTRAINDICATIONS|WARNINGS AND PRECAUTIONS|ADVERSE REACTIONS|DRUG INTERACTIONS|USE IN SPECIFIC POPULATIONS|OVERDOSAGE|CLINICAL TRIALS EXPERIENCE|POSTMARKETING EXPERIENCE|RISK SUMMARY|CLINICAL CONSIDERATIONS|PREGNANCY|LACTATION|PEDIATRIC USE|GERIATRIC USE|RENAL IMPAIRMENT|HEPATIC IMPAIRMENT|INDICATIONS & THERAPEUTIC USES|PHARMACOLOGY & MECHANISM|INDICATION RECOMMENDED ADULT AND PEDIATRIC DOSAGE)\s*[:\-]?\s*", re.I), ""),
]

WORD_CORRECTIONS = [
    (re.compile(r"\bdirecte\b", re.I), "directed"),
    (re.compile(r"\bU\s+se\b"), "Use"),
    (re.compile(r"\bhydrocloride\b", re.I), "hydrochloride"),
    (re.compile(r"\bfamillar\b", re.I), "familiar"),
    (re.compile(r"\btrop\b", re.I), "drop"),
]

# Unit-count detection for dosing remediation.
COUNT_UNIT_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?(?:\s*(?:to|-)\s*\d+(?:\.\d+)?)?|one|two|three|four|five|six|eight|ten)\s+"
    r"(?:\(\s*\d+\s*\)\s+)?(?:tablet|tablets|caplet|caplets|capsule|capsules|pill|pills|"
    r"softgel|softgels|pellet|pellets|teaspoon|teaspoons|teaspoonful|teaspoonfuls|"
    r"tablespoon|tablespoons|tablespoonful|tablespoonfuls|sachet|sachets|"
    r"suppository|suppositories|lozenge|lozenges|drop|drops|dropper|dropperful|ml)\b",
    re.IGNORECASE,
)
STRICT_AMBIGUOUS_COUNT_RE = re.compile(
    r"\b(?:take|give|administer|exceed|maximum|max|more than|up to|repeat|dissolve|insert|place|chew|swallow|start with|initiate)\b[^.\n]{0,55}"
    r"\b(?:tablet|tablets|caplet|caplets|capsule|capsules|pill|pills|softgel|softgels|pellet|pellets|"
    r"teaspoon|teaspoons|teaspoonful|teaspoonfuls|tablespoon|tablespoons|tablespoonful|tablespoonfuls|"
    r"sachet|sachets|suppository|suppositories|lozenge|lozenges|drop|drops|dropper|dropperful)\b"
    r"|"
    r"\b(?:\d+(?:\.\d+)?(?:\s*(?:to|-)\s*\d+(?:\.\d+)?)?|one|two|three|four|five|six|eight|ten)\s+"
    r"(?:\(\s*\d+\s*\)\s+)?(?:tablet|tablets|caplet|caplets|capsule|capsules|pill|pills|softgel|softgels|"
    r"pellet|pellets|teaspoon|teaspoons|teaspoonful|teaspoonfuls|tablespoon|tablespoons|tablespoonful|"
    r"tablespoonfuls|sachet|sachets|suppository|suppositories|lozenge|lozenges)\b",
    re.IGNORECASE,
)
MASS_OR_CONC_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|gm|iu|units?|meq|mmol|pe|%)(?:\s*/\s*(?:\d+(?:\.\d+)?\s*)?(?:ml|kg|day|dose|l|g))?\b",
    re.IGNORECASE,
)
STRENGTH_VERIFY_LINE = (
    "Verify exact mg/mcg dose and maximum daily limit for this specific product "
    "strength against official prescribing guidelines (EDA / UK BNF)."
)

# Accurate pediatric classification rules (matching Dart monograph_keywords.dart).
ADULT_12_RE = re.compile(
    r"\b(?:adults?\s+and\s+(?:children|adolescents?|pediatric\s+patients?)\s+(?:aged\s+)?(?:12|ten|\d{2})\s+years?(?:\s+of\s+age)?\s+and\s+(?:over|older)|"
    r"(?:children|patients|adolescents?)\s+(?:aged\s+)?12\s+years?(?:\s+of\s+age)?\s+and\s+(?:over|older)|"
    r"aged?\s+12\s+years?\s+and\s+(?:over|older))\b",
    re.IGNORECASE,
)
PED_PROHIBIT_RE = re.compile(
    r"\b(?:do\s+not\s+use\s+in\s+(?:children|pediatric)|"
    r"not\s+(?:recommended|established|approved|indicated|studied|safe)\s+(?:in|for)\s+(?:children|pediatric)|"
    r"contraindicated\s+(?:in|for)\s+(?:all\s+)?(?:children|pediatric)|"
    r"children\s+(?:under|younger\s+than|less\s+than)\s+\d+\s+(?:years?|months?)\s*[:,\-]?\s*(?:ask|consult|do\s+not|contraindicated|avoid|not)|"
    r"under\s+\d+\s+years?\s*[:,\-]?\s*(?:ask|consult|do\s+not))\b",
    re.IGNORECASE,
)
PED_GENUINE_UNDER12_RE = re.compile(
    r"\b(?:"
    r"mg/kg(?:/day|/dose)?|"
    r"mcg/kg(?:/day|/dose)?|"
    r"neonat(?:e|es|al)|"
    r"infants?(?!\s+formula)|"
    r"(?:children|pediatric\s+patients?)\s+(?:aged\s+)?(?:\d+\s*(?:to|-)\s*(?:under\s+)?(?:1[01]|[1-9])\s*(?:years?|months?)|(?:[1-9]|1[01])\s+years?\s+(?:and\s+older|of\s+age|to\s+\d+)|over\s+\d+\s+months?)|"
    r"polyarticular\s+juvenile"
    r")\b",
    re.IGNORECASE,
)

SECTION_LIMITS = {
    "what_it_is_for": 5,
    "how_to_take": 6,
    "missed_dose": 3,
    "who_can_cannot_take": 5,
    "pregnancy_breastfeeding": 4,
    "common_side_effects": 6,
    "serious_side_effects": 6,
    "interactions": 6,
    "food_alcohol": 4,
    "overdose": 5,
}

# Verified targeted high-alert overrides (no fabricated dosages!).
PARACETAMOL_DOSAGE = "\n".join([
    "1. Adults and adolescents 12 years and older: 500 mg to 1,000 mg every 4 to 6 hours as needed; maximum 4,000 mg (4 g) in 24 hours.",
    "2. Use a lower maximum daily dose (typically <= 2,000-3,000 mg/day) or consult a specialist in hepatic impairment, chronic alcohol use, malnutrition, or low body weight (< 50 kg).",
    "3. Exceeding 4 g/day risks severe hepatotoxicity (liver injury).",
    "4. Do not use with any other product containing paracetamol (acetaminophen). Verify exact weight-based mg dosing for children under 12 years against official prescribing guidelines (EDA / UK BNF).",
])

PARACETAMOL_WARNINGS = "\n".join([
    "1. Liver warning: Severe liver damage (hepatotoxicity) may occur if an adult takes more than 4,000 mg (4 g) of paracetamol (acetaminophen) in 24 hours, takes it with other paracetamol-containing medicines, or consumes 3 or more alcoholic drinks daily.",
    "2. Allergy alert: Paracetamol (acetaminophen) may cause severe skin reactions (skin reddening, blisters, rash); discontinue immediately and seek urgent medical care if a skin reaction occurs.",
    "3. Do not use with any other prescription or nonprescription product containing paracetamol (acetaminophen).",
    "4. Use reduced maximum daily limits and medical supervision in hepatic impairment, chronic alcohol use, malnutrition, or body weight under 50 kg.",
])

VERIFIED_OVERRIDES = {
    684: {
        "how_to_take": PARACETAMOL_DOSAGE,
        "serious_side_effects": PARACETAMOL_WARNINGS,
    },
    348: {
        "how_to_take": "\n".join([
            "1. Use the lowest effective dose for the shortest duration consistent with clinical indication.",
            "2. " + STRENGTH_VERIFY_LINE,
            "3. Pediatric caution: Do not give aspirin to children or teenagers under 16 years (especially during or recovering from viral illness or chickenpox) due to the risk of Reye's syndrome, unless specifically prescribed by a specialist.",
            "4. To minimize gastrointestinal irritation, take oral formulations with water or food as directed by product labeling (completely dissolve effervescent/soluble forms in water before taking).",
        ]),
        "who_can_cannot_take": "\n".join([
            "1. Pediatric caution: Avoid in children and teenagers under 16 years unless specifically prescribed by a specialist, due to the risk of Reye's syndrome.",
            "2. Avoid in patients with known hypersensitivity to aspirin or NSAIDs, active peptic ulcer disease, or active bleeding disorders.",
            "3. Avoid at 20 weeks or later in pregnancy (especially third trimester) unless specifically directed by a specialist.",
        ]),
    },
    488: {
        "how_to_take": "\n".join([
            "1. Use the lowest effective mg dose for the shortest duration consistent with clinical indication; titrate individually based on pain severity, response, and respiratory depression risk.",
            "2. " + STRENGTH_VERIFY_LINE,
            "3. Contraindicated in all children younger than 12 years of age and for post-operative management in children younger than 18 years following tonsillectomy and/or adenoidectomy.",
            "4. Discuss naloxone availability where opioid overdose risk factors are present.",
        ]),
    },
    679: {
        "how_to_take": "\n".join([
            "1. Use the lowest effective dose for the shortest duration consistent with clinical indication; extended or repeated use increases dependence and bleeding risks.",
            "2. " + STRENGTH_VERIFY_LINE,
            "3. Avoid in children and teenagers under 16 years due to the risk of Reye's syndrome associated with aspirin.",
        ]),
    },
    2006: {
        "how_to_take": "\n".join([
            "1. Use the lowest effective mg dose for the shortest duration; drink a full glass of water with each oral dose.",
            "2. Adults and adolescents 12 years and older: " + STRENGTH_VERIFY_LINE,
            "3. Children under 12 years: consult a specialist before use.",
            "4. Avoid NSAIDs at 20 weeks or later in pregnancy (especially third trimester) due to fetal renal dysfunction and premature closure of the ductus arteriosus.",
        ]),
    },
}

# Targeted safety additions (append only if not already present).
SAFETY_APPENDS = {
    1354: (
        "how_to_take",
        "CRITICAL: For non-oncology indications (such as rheumatoid arthritis or psoriasis), methotrexate is taken ONCE WEEKLY — mistaken daily dosing has caused fatal toxicity. Verify exact indication-specific regimen against official prescribing guidelines (EDA / UK BNF).",
    ),
    762: (
        "pregnancy_breastfeeding",
        "WARNING: Valproate carries a high risk of serious teratogenicity (neural tube defects, major congenital malformations, and neurodevelopmental disorders). Avoid in pregnancy unless no safer effective alternative is available; follow pregnancy-prevention requirements.",
    ),
    598: (
        "pregnancy_breastfeeding",
        "WARNING: Valproate carries a high risk of serious teratogenicity (neural tube defects, major congenital malformations, and neurodevelopmental disorders). Avoid in pregnancy unless no safer effective alternative is available; follow pregnancy-prevention requirements.",
    ),
}

# Pull RAW_LEXICONS and extract_dosage_keywords from script 10 by reading source safely without running it.
def load_script10_lexicons():
    src = (ROOT / "scripts/10_format_monographs_and_keywords.py").read_text(encoding="utf-8")
    start = src.index("RAW_LEXICONS = {")
    end = src.index("SECTION_LIMITS = {")
    ns = {"re": re}
    exec(src[start:end], ns)
    return ns["LEXICONS"], ns["extract_dosage_keywords"]


def strip_arabic(val):
    if not val:
        return None
    s = AR_RE.sub(" ", str(val))
    return re.sub(r"[ \t]{2,}", " ", s).strip() or None


def repair_beheaded(s, drug_tokens):
    s = s.strip()
    if not s:
        return s
    m = re.match(r"^([A-Za-z][a-z]{3,})\b", s)
    if m:
        first_word_low = m.group(1).lower()
        for dt in drug_tokens:
            if len(dt) >= 5 and dt[1:] == first_word_low:
                return dt.capitalize() + s[len(m.group(1)):]
    for pat, repl in BEHEADED_FIXES:
        if pat.search(s):
            return pat.sub(repl, s, count=1)
    return s


def normalize_bullets(text):
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u2026", "...")
    text = re.sub(r"[•▪●■]", "\n", text)
    text = re.sub(r"(?:^|\s)\u043e\s+", "\n", text)
    text = re.sub(r"\r\n?", "\n", text)
    return text


def remove_trailing_ellipsis(s):
    s = s.strip().replace("\u2026", "...")
    s = re.sub(r"\.{3,}", "...", s)
    while s.endswith("...") or s.endswith("...)") or s.endswith("... ."):
        if s.endswith("...)") or s.endswith("... ."):
            s = s[:-1].rstrip()
            continue
        stem = s[:-3].rstrip()
        last_end = max(stem.rfind(". "), stem.rfind("! "), stem.rfind("? "))
        if last_end > 30:
            s = stem[:last_end + 1].strip()
            break
        last_sp = stem.rfind(" ")
        if last_sp > 20:
            stem = stem[:last_sp].rstrip(" ,;:-/(")
            stem = re.sub(r"\s+(?:and|or|the|of|to|in|for|with|by|a|an|as|at|from|such|including|that|which|when|where)$", "", stem, flags=re.I).rstrip(" ,;:-/(")
            if len(stem) >= 16:
                s = stem + "."
                break
        return ""
    s = re.sub(r"\.{2,}", ". ", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def clean_sentence_no_truncate(s, drug_tokens):
    s = s.strip()
    for pat, repl in STRIP_PATTERNS:
        s = pat.sub(repl, s).strip()
    for pat, repl in WORD_CORRECTIONS:
        s = pat.sub(repl, s)
    s = remove_trailing_ellipsis(s)
    if not s:
        return ""
    s = repair_beheaded(s, drug_tokens)
    s = re.sub(r"^(?:Inhibitors|Inducers|Substrates)\s+(?=[A-Z])", "", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = s.strip(" -•▪*;:,")
    # Strip trailing dangling hyphen or slash or open paren.
    s = re.sub(r"\s*\($", "", s).strip(" -•▪*;:,/")
    if not s:
        return ""
    if s[0].islower():
        s = s[0].upper() + s[1:]
    if s[-1] not in ".!?)":
        s += "."
    elif s.endswith(")") and not s[:-1].rstrip().endswith((".", "!", "?")):
        s += "."
    return s


def split_complete_points(raw_text, drug_tokens, max_points=6):
    if not raw_text:
        return None
    text = strip_arabic(raw_text)
    if not text:
        return None
    text = normalize_bullets(text)

    raw_chunks = []
    for block in text.split("\n"):
        block = block.strip()
        if not block:
            continue
        if len(block) < 44 and block.isupper():
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", block)
        raw_chunks.extend(parts)

    candidates = []
    seen = set()
    for ch in raw_chunks:
        # Discard raw chunks that were clearly truncated mid-sentence with trailing ellipsis unless a full sentence precedes it.
        c = clean_sentence_no_truncate(ch, drug_tokens)
        if len(c) < 18:
            continue
        if DROP_SENTENCE_RE.search(c):
            continue
        if IUPAC_RE.search(c) and len(c) > 70:
            continue
        if re.match(r"^(Tables?|Figures?|Sections?)\s+\d+", c, re.I):
            continue
        # Reject stub fragments produced by stripping dangling ellipsis clauses.
        if re.match(r"^(?:Also|However|Therefore|Additionally|In addition|See)\.$", c, re.I):
            continue
        key = re.sub(r"[^a-z0-9]", "", c.lower())[:60]
        if key in seen:
            continue
        seen.add(key)
        candidates.append(c)

    if not candidates:
        return None

    selected = candidates[:max_points]
    return "\n".join(f"{i}. {pt}" for i, pt in enumerate(selected, 1))


def clean_summary_no_truncate(raw_summary, raw_what_for, drug_tokens):
    for src in (raw_summary, raw_what_for):
        if not src:
            continue
        text = strip_arabic(src)
        if not text:
            continue
        text = normalize_bullets(text)
        chunks = []
        for blk in text.split("\n"):
            chunks.extend(re.split(r"(?<=[.!?])\s+(?=[A-Z])", blk.strip()))
        good = []
        for p in chunks:
            # Skip any summary chunk that ends with "..." with no full sentence before it.
            if p.strip().endswith(("...", "\u2026")):
                p = remove_trailing_ellipsis(p)
                if len(p) < 25:
                    continue
            c = clean_sentence_no_truncate(p, drug_tokens)
            if len(c) < 22 or DROP_SENTENCE_RE.search(c) or IUPAC_RE.search(c):
                continue
            good.append(c)
            if len(" ".join(good)) >= 145 or len(good) == 2:
                break
        if good:
            return " ".join(good)
    return None


def remediate_unit_counts(dosage_text):
    """Strip bare ambiguous unit-count clauses lacking mass/conc units; append verification directive."""
    if not dosage_text or not COUNT_UNIT_RE.search(dosage_text):
        return dosage_text, False

    raw_lines = [re.sub(r"^\d+\.\s*", "", ln).strip() for ln in dosage_text.split("\n") if ln.strip()]
    kept = []
    modified = False
    for line in raw_lines:
        if STRICT_AMBIGUOUS_COUNT_RE.search(line) and not MASS_OR_CONC_RE.search(line):
            modified = True
            continue
        kept.append(line)

    if not modified:
        return dosage_text, False

    if STRENGTH_VERIFY_LINE not in kept:
        kept.append(STRENGTH_VERIFY_LINE)
    return "\n".join(f"{i}. {ln}" for i, ln in enumerate(kept, 1)), True


def extract_dosage_keywords_safe(raw_text, orig_extractor):
    if not raw_text:
        return []
    plain = "\n".join(re.sub(r"^\d+\.\s*", "", ln).strip() for ln in raw_text.split("\n") if ln.strip())
    kws = [k for k in orig_extractor(plain) if k != "Pediatric Dose"]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", plain) if s.strip()]

    has_adult_12 = False
    has_ped_caution = False
    has_genuine_ped = False
    for s in sentences:
        is_prohibit = bool(PED_PROHIBIT_RE.search(s))
        is_adult12 = bool(ADULT_12_RE.search(s))
        is_under12 = bool(PED_GENUINE_UNDER12_RE.search(s))
        if is_adult12:
            has_adult_12 = True
        if is_prohibit:
            has_ped_caution = True
        if is_under12 and not is_prohibit and not is_adult12:
            has_genuine_ped = True

    def add(label):
        if label not in kws and len(kws) < 5:
            kws.append(label)

    if has_genuine_ped:
        add("Pediatric Dose")
    elif has_adult_12:
        add("Adults & 12+")
    if has_ped_caution:
        add("Pediatric Caution")

    return kws[:5]


def extract_keywords_safe(text, section_key, lexicons, orig_dose_extractor):
    if not text or not text.strip():
        return []
    if section_key == "how_to_take":
        return extract_dosage_keywords_safe(text, orig_dose_extractor)

    NEGATED_INDICATION_RE = re.compile(
        r"\b(not recommended|not indicated|not approved|not effective|should not be used|"
        r"do not use|does not treat|only to treat (or prevent )?bacterial|limitations? of use|"
        r"reduce the development of drug[- ]resistant|not been studied)\b",
        re.IGNORECASE,
    )
    scan_text = text
    if section_key == "what_it_is_for":
        kept = [
            sent for sent in re.split(r"(?<=[.!?])\s+|\n+", text)
            if sent.strip() and not NEGATED_INDICATION_RE.search(sent)
        ]
        scan_text = " ".join(kept)

    t = scan_text.lower()
    hits = []
    seen = set()
    for pat, label in lexicons.get(section_key, []):
        m = pat.search(t)
        if not m:
            continue
        if not label.startswith(("Avoid", "No ", "Not ", "Low ", "Limited")):
            prefix = t[max(0, m.start() - 50):m.start()]
            if re.search(r"\b(no|not|without|absent|unlikely to cause|does not cause|not recommended|not indicated)\b[^.;]{0,25}$", prefix):
                continue
        if label not in seen:
            seen.add(label)
            hits.append((m.start(), label))
    hits.sort(key=lambda x: x[0])
    return [label for _, label in hits[:5]]


def clean_product_name(name, pid):
    if not name:
        return name
    s = html.unescape(name)
    # Targeted bracket fixes identified by audit.
    if pid == 23583 and s == "Dicloflex 25mg gastro-resistant tablets Teva)":
        return "Dicloflex 25mg gastro-resistant tablets Teva"
    if pid == 13297 and s == "Kaliumjodid 65mg tablets (Imported (Germany)":
        return "Kaliumjodid 65mg tablets (Imported Germany)"
    s = re.sub(r"\(\s*n\s*/\s*a(?:\s+yet)?\s*\)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\bn\s*/\s*a\s+yet\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\(\s*\)|\[\s*\]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def main():
    lexicons, orig_dose_extractor = load_script10_lexicons()

    raw_conn = sqlite3.connect(RAW_DB)
    out_conn = sqlite3.connect(OUT_DB)
    out_conn.execute("PRAGMA journal_mode=OFF;")
    out_conn.execute("PRAGMA synchronous=OFF;")

    ing_tokens = {}
    for iid, disp, canon, base in out_conn.execute(
        "SELECT id, display_name, canonical_name, base_key FROM ingredients"
    ):
        ing_tokens[iid] = set(re.findall(r"[a-z]{5,}", f"{disp or ''} {canon or ''} {base or ''}".lower()))

    raw_monos = {
        row[0]: row[1:]
        for row in raw_conn.execute(
            """
            SELECT ingredient_id, summary, what_it_is_for, how_to_take, missed_dose, overdose,
                   common_side_effects, serious_side_effects, who_can_cannot_take,
                   pregnancy_breastfeeding, interactions, food_alcohol
            FROM ingredient_monographs WHERE lang = 'en'
            """
        )
    }

    target_ids = [r[0] for r in out_conn.execute("SELECT ingredient_id FROM monographs ORDER BY ingredient_id")]
    before_dosage = {
        r[0]: r[1] for r in out_conn.execute("SELECT ingredient_id, how_to_take FROM monographs")
    }

    modified_unit_count_ids = []
    override_diffs = []
    updates = []

    for iid in target_ids:
        if iid not in raw_monos:
            continue
        (summary, what_for, how, missed, over, comm_se, ser_se, who, preg, inter, food) = raw_monos[iid]
        dtoks = ing_tokens.get(iid, set())
        raw_map = {
            "what_it_is_for": what_for,
            "how_to_take": how,
            "missed_dose": missed,
            "who_can_cannot_take": who,
            "pregnancy_breastfeeding": preg,
            "common_side_effects": comm_se,
            "serious_side_effects": ser_se,
            "interactions": inter,
            "food_alcohol": food,
            "overdose": over,
        }

        fmt_summary = clean_summary_no_truncate(summary, what_for, dtoks)
        formatted = {}
        for k, max_pts in SECTION_LIMITS.items():
            formatted[k] = split_complete_points(raw_map[k], dtoks, max_pts)

        # Apply targeted verified high-alert overrides.
        if iid in VERIFIED_OVERRIDES:
            for col, new_val in VERIFIED_OVERRIDES[iid].items():
                old_val = before_dosage.get(iid, "") if col == "how_to_take" else ""
                formatted[col] = new_val
                if col == "how_to_take":
                    override_diffs.append((iid, col, old_val or "", new_val))
                    modified_unit_count_ids.append(iid)
        else:
            # Generic unit-count remediation (never invents dosages).
            new_dose, changed = remediate_unit_counts(formatted["how_to_take"])
            if changed:
                formatted["how_to_take"] = new_dose
                modified_unit_count_ids.append(iid)

        # Apply targeted high-alert safety additions.
        if iid in SAFETY_APPENDS:
            col, addition = SAFETY_APPENDS[iid]
            existing = formatted.get(col) or ""
            if addition[:24].lower() not in existing.lower():
                lines = [re.sub(r"^\d+\.\s*", "", ln).strip() for ln in existing.split("\n") if ln.strip()]
                lines.insert(0, addition)
                formatted[col] = "\n".join(f"{i}. {ln}" for i, ln in enumerate(lines, 1))
                override_diffs.append((iid, col, existing, formatted[col]))

        # Extract corrected keywords: use remediated text for how_to_take (so no
        # stale unit-count or false pediatric badges survive), and full raw text
        # for non-dosage sections where class terms may follow sentence 5.
        kw_map = {}
        for k in SECTION_LIMITS:
            val = formatted[k]
            if val:
                source_for_kw = val if k == "how_to_take" else (raw_map[k] or val)
                kws = extract_keywords_safe(source_for_kw, k, lexicons, orig_dose_extractor)
                if kws:
                    kw_map[k] = kws

        updates.append((
            fmt_summary,
            formatted["what_it_is_for"],
            formatted["how_to_take"],
            formatted["missed_dose"],
            formatted["overdose"],
            formatted["common_side_effects"],
            formatted["serious_side_effects"],
            formatted["who_can_cannot_take"],
            formatted["pregnancy_breastfeeding"],
            formatted["interactions"],
            formatted["food_alcohol"],
            json.dumps(kw_map, ensure_ascii=True),
            iid,
        ))

    out_conn.executemany(
        """
        UPDATE monographs SET
            summary = ?,
            what_it_is_for = ?,
            how_to_take = ?,
            missed_dose = ?,
            overdose = ?,
            common_side_effects = ?,
            serious_side_effects = ?,
            who_can_cannot_take = ?,
            pregnancy_breastfeeding = ?,
            interactions = ?,
            food_alcohol = ?,
            keywords_json = ?
        WHERE ingredient_id = ?
        """,
        updates,
    )

    # Clean dirty scraped product names across all 51,021 products.
    prod_updates = []
    cleaned_na_yet = 0
    cleaned_na = 0
    cleaned_other = 0
    for pid, tn in out_conn.execute("SELECT id, trade_name FROM products"):
        new_tn = clean_product_name(tn, pid)
        if new_tn != tn:
            if re.search(r"n\s*/\s*a\s+yet", tn or "", re.I):
                cleaned_na_yet += 1
            elif re.search(r"\(\s*n\s*/\s*a\s*\)", tn or "", re.I):
                cleaned_na += 1
            else:
                cleaned_other += 1
            prod_updates.append((new_tn, new_tn.lower().strip(), pid))

    out_conn.executemany(
        "UPDATE products SET trade_name = ?, trade_name_lc = ? WHERE id = ?",
        prod_updates,
    )

    out_conn.commit()
    out_conn.execute("ANALYZE;")
    out_conn.execute("VACUUM;")
    raw_conn.close()
    out_conn.close()

    # Re-compress atomically into Flutter asset.
    temp = ASSET_GZ.with_suffix(".tmp")
    with OUT_DB.open("rb") as src, gzip.open(temp, "wb", compresslevel=9) as dst:
        shutil.copyfileobj(src, dst)
    temp.replace(ASSET_GZ)

    # Append remediation log to clinical_safety_audit.md.
    log_lines = [
        "",
        "---",
        "",
        "## Remediation Log (`15_clinical_safety_remediation.py`)",
        "",
        f"- Total monographs re-formatted without mid-word `...` truncation: **{len(updates):,}**",
        f"- Total monographs with unit-count dosing hazards remediated: **{len(modified_unit_count_ids):,}**",
        f"- Product names cleaned: **{len(prod_updates):,}** total (`(N/A YET)`: {cleaned_na_yet}, `(N/A)`: {cleaned_na}, whitespace/brackets: {cleaned_other})",
        "",
        "### Targeted High-Alert Diffs",
        "",
    ]
    for iid, col, old, new in override_diffs:
        old_s = (old or "(empty)").replace("\n", " / ")[:260]
        new_s = (new or "").replace("\n", " / ")[:380]
        log_lines.append(f"- **`[{iid}]` (`{col}`)**")
        log_lines.append(f"  - Before: {old_s}")
        log_lines.append(f"  - After: {new_s}")

    existing_md = AUDIT_MD.read_text(encoding="utf-8") if AUDIT_MD.exists() else ""
    marker = "## Remediation Log (`15_clinical_safety_remediation.py`)"
    if marker in existing_md:
        existing_md = existing_md[:existing_md.index("---\n\n" + marker)].rstrip() + "\n"
    AUDIT_MD.write_text(existing_md + "\n".join(log_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
