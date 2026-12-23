"""Read-only deep clinical audit for Dawaa v1.0.2+3 (dawaa_en.db vs dawaa.db).

Writes:
  - ~/dawaa/deep_medical_audit.md
  - ~/dawaa/top_drugs_full_review.md

Strictly read-only: opens SQLite databases via URI mode=ro.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[2]
EN_DB = ROOT / "data_pipeline/output/dawaa_en.db"
RAW_DB = ROOT / "data_pipeline/output/dawaa.db"
OUT_AUDIT = ROOT / "deep_medical_audit.md"
OUT_TOP60 = ROOT / "top_drugs_full_review.md"

TEXT_FIELDS = [
    "summary",
    "what_it_is_for",
    "how_to_take",
    "missed_dose",
    "overdose",
    "common_side_effects",
    "serious_side_effects",
    "who_can_cannot_take",
    "pregnancy_breastfeeding",
    "interactions",
    "food_alcohol",
]

PART_B_FIELDS = [
    "summary",
    "what_it_is_for",
    "how_to_take",
    "who_can_cannot_take",
    "serious_side_effects",
    "pregnancy_breastfeeding",
    "interactions",
    "overdose",
]

BRAND_ORDER_SQL = (
    "p.popularity_score DESC, CASE WHEN p.price_egp IS NULL THEN 1 ELSE 0 END, "
    "p.price_egp ASC, p.trade_name ASC, p.id ASC"
)

HIJACK_NAMES = [
    "caffeine",
    "ascorbic acid",
    "vitamin c",
    "menthol",
    "lidocaine",
    "lignocaine",
    "sodium",
    "potassium chloride",
    "chlorphenamine",
    "chlorpheniramine",
    "brompheniramine",
    "phenylephrine",
    "phenylepherine",
    "pseudoephedrine",
    "clavulanic acid",
    "hydrochlorothiazide",
    "bendroflumethiazide",
    "pyridoxine",
    "vitamin b",
    "calcium",
    "magnesium",
    "zinc",
    "dextromethorphan",
    "guaifenesin",
    "diphenhydramine",
    "glucose",
    "benzyl alcohol",
    "alcohol",
    "citric acid",
    "camphor",
    "eucalyptus",
    "simethicone",
    "aluminum",
    "aluminium",
    "domperidone",
    "saline",
    "glycerol",
]

SECONDARY_EXACT_TOKENS = {
    "caffeine",
    "ascorbic acid",
    "vitamin c",
    "menthol",
    "levomenthol",
    "lidocaine",
    "lidocaine hydrochloride",
    "sodium",
    "sodium chloride",
    "chlorphenamine",
    "chlorphenamine maleate",
    "chlorpheniramine",
    "brompheniramine",
    "brompheniramine maleate",
    "phenylephrine",
    "phenylephrine hydrochloride",
    "phenylepherine",
    "pseudoephedrine",
    "pseudoephedrine hydrochloride",
    "clavulanic acid",
    "hydrochlorothiazide",
    "chlorthalidone",
    "pyridoxine",
    "pyridoxine hydrochloride",
    "diphenhydramine",
    "dextromethorphan",
    "dextromethorphan hydrobromide",
    "guaifenesin",
    "camphor",
    "citric acid",
    "simethicone",
    "benzocaine",
    "benzyl alcohol",
}


def open_ro(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)


def md_cell(val) -> str:
    if val is None:
        return ""
    return str(val).replace("|", "\\|").replace("\n", " / ").strip()


def classify_form(route: str, trade_name: str) -> str:
    """Bucket a product into a clinical route/form group for mismatch audits."""
    r = (route or "").lower()
    t = (trade_name or "").lower()

    if any(k in r for k in ("ophthalmic", "eye")) or re.search(
        r"\b(eye\s*drops?|eye\s*oint|ophth\w*|ocul\w*)\b", t
    ):
        return "ophthalmic_otic"
    if any(k in r for k in ("otic", "ear")) or re.search(r"\b(ear\s*drops?|otic)\b", t):
        return "ophthalmic_otic"
    if "nasal" in r or re.search(r"\b(nasal\s+spray|nasal\s+drops?|rhin\w+\s+spray)\b", t):
        return "inhaled_nasal"
    if any(k in r for k in ("inhal", "nebul")) or re.search(
        r"\b(inhaler|mdi|dpi|evohaler|turbuhaler|diskus|accuhaler|respimat|nebul\w*|aerolizer)\b",
        t,
    ):
        return "inhaled_nasal"
    if any(k in r for k in ("rectal", "vaginal", "pessar")) or re.search(
        r"\b(supp\w*|enema|pessar\w*|vaginal)\b", t
    ):
        return "rectal_vaginal"
    if any(k in r for k in ("topical", "soap", "mouth")) or re.search(
        r"\b(cream|oint\w*|gel\b|lotion|shampoo|emulgel|patch|foam|paste|mouthwash|gargle|spray\b)\b",
        t,
    ):
        if "nasal" in t or "oral spray" in t:
            return "inhaled_nasal"
        return "topical"
    if any(k in r for k in ("inject", "parenteral")) or re.search(
        r"\b(inj\w*|vial|amps?\b|ampoule|syringe|pref\.\s*syr|i\.?v\.?|i\.?m\.?|s\.?c\.?|infusion|cartridge|flexpen|solostar|kwikpen|penfill)\b",
        t,
    ):
        return "injectable"
    if any(k in r for k in ("syrup", "liquid", "oral drop", "suspension", "elixir", "linctus")) or re.search(
        r"\b(syrup|susp\w*|oral\s+sol\w*|oral\s+drops?|elixir|linctus|emulsion)\b", t
    ):
        return "oral_liquid"
    if any(k in r for k in ("oral", "effervescent")) or re.search(
        r"\b(tab\w*|caps?\b|caplet|sachet|lozenge|effervesc\w*|f\.?c\.?t|odt|subling\w*)\b", t
    ):
        return "oral_solid"
    return "other"


def extract_strength_signature(trade_name: str):
    """Extract normalized numeric strength tokens (e.g., ('500', 'mg')) for coherence check."""
    hits = re.findall(r"(\d+(?:\.\d+)?)\s*(mg|mcg|ug|g|gm|iu|ml|%)\b", (trade_name or "").lower())
    norm = []
    for num, unit in hits:
        if unit == "gm":
            unit = "g"
        if unit == "ug":
            unit = "mcg"
        norm.append(f"{num}{unit}")
    return tuple(norm[:2])


def split_sentences(text: str):
    if not text:
        return []
    out = []
    for ln in text.split("\n"):
        ln_clean = re.sub(r"^\d+\.\s*", "", ln).strip()
        if not ln_clean:
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", ln_clean)
        for p in parts:
            p = p.strip()
            if p:
                out.append(p)
    return out


def fetch_app_product_detail(cur, pid):
    """Mirror updated database_service.dart getProductDetail ordering and SQL."""
    prod = cur.execute(
        """
        SELECT p.id, p.market, p.trade_name, p.scientific_name, p.manufacturer,
               p.drug_class, p.route, p.price_egp, p.bnf_chapter_code,
               p.bnf_section_code, p.bnf_paragraph_code, c.name, s.name, b.name,
               p.popularity_score
        FROM products p
        JOIN bnf_chapters c ON c.code = p.bnf_chapter_code
        JOIN bnf_sections s ON s.code = p.bnf_section_code
        JOIN bnf_paragraphs b ON b.code = p.bnf_paragraph_code
        WHERE p.id = ?
        """,
        (pid,),
    ).fetchone()
    if not prod:
        return None
    ings = cur.execute(
        """
        SELECT i.id, i.display_name, i.has_monograph, i.bnf_chapter_code, i.bnf_section_code
        FROM ingredients i
        JOIN product_ingredients pi ON pi.ingredient_id = i.id
        WHERE pi.product_id = ?
        ORDER BY pi.display_order ASC, i.has_monograph DESC, i.display_name ASC
        """,
        (pid,),
    ).fetchall()
    exact_cnt = len(ings)
    route = prod[6]
    sig = extract_strength_signature(prod[2])

    def _fetch_eq(mkt, lim):
        if exact_cnt == 0:
            return []
        rows = cur.execute(
            f"""
            SELECT p.id, p.market, p.trade_name, p.scientific_name, p.route, p.price_egp,
                   shared.shared_count, p.popularity_score
            FROM products p
            JOIN (
                SELECT candidate.product_id, COUNT(*) AS shared_count
                FROM product_ingredients original
                JOIN product_ingredients candidate
                  ON candidate.ingredient_id = original.ingredient_id
                WHERE original.product_id = ? AND candidate.product_id <> ?
                GROUP BY candidate.product_id
                HAVING COUNT(*) = ? AND COUNT(*) = (
                    SELECT COUNT(*) FROM product_ingredients all_links
                    WHERE all_links.product_id = candidate.product_id
                )
            ) shared ON shared.product_id = p.id
            WHERE p.market = ?
              AND UPPER(p.trade_name) NOT LIKE '%(CANCELLED)%'
            ORDER BY shared.shared_count DESC,
                     CASE WHEN p.route = ? THEN 0 ELSE 1 END ASC,
                     {BRAND_ORDER_SQL}
            LIMIT ?
            """,
            (pid, pid, exact_cnt, mkt, route, lim),
        ).fetchall()
        rows.sort(
            key=lambda e: (
                0 if e[4] == route else 1,
                0 if (sig and extract_strength_signature(e[2]) == sig) else 1,
                -e[7],
                e[5] if e[5] is not None else float("inf"),
                e[2],
                e[0],
            )
        )
        return [e[:7] for e in rows]

    eqs_eg = _fetch_eq("EG", 25)
    eqs_uk = _fetch_eq("UK", 25)

    def _fetch_alt(mkt, lim):
        return cur.execute(
            f"""
            SELECT p.id, p.market, p.trade_name, p.scientific_name, p.route, p.price_egp
            FROM products p
            WHERE p.bnf_paragraph_code = ? AND p.id <> ?
              AND p.market = ?
              AND UPPER(p.trade_name) NOT LIKE '%(CANCELLED)%'
              AND NOT EXISTS (
                  SELECT 1 FROM product_ingredients original
                  JOIN product_ingredients candidate
                    ON candidate.ingredient_id = original.ingredient_id
                  WHERE original.product_id = ? AND candidate.product_id = p.id
              )
            ORDER BY CASE WHEN p.route = ? THEN 0 ELSE 1 END ASC, {BRAND_ORDER_SQL}
            LIMIT ?
            """,
            (prod[10], pid, mkt, pid, route, lim),
        ).fetchall()

    alts = _fetch_alt("EG", 25) + _fetch_alt("UK", 25)
    return prod, ings, eqs_eg, eqs_uk, alts


def main():
    en = open_ro(EN_DB)
    raw = open_ro(RAW_DB)
    cur = en.cursor()
    rcur = raw.cursor()

    chapters = dict(cur.execute("SELECT code, name FROM bnf_chapters").fetchall())
    sections = dict(cur.execute("SELECT code, name FROM bnf_sections").fetchall())
    paragraphs = dict(cur.execute("SELECT code, name FROM bnf_paragraphs").fetchall())

    # Preload ingredients, monographs, raw monographs, product counts, links.
    ings = {}
    for row in cur.execute(
        """
        SELECT id, canonical_name, display_name, bnf_chapter_code, bnf_section_code,
               bnf_paragraph_code, eg_product_count, uk_product_count, has_monograph,
               popularity_score
        FROM ingredients
        """
    ).fetchall():
        ings[row[0]] = {
            "id": row[0],
            "canon": row[1] or "",
            "name": row[2] or "",
            "ch": row[3],
            "sec": row[4],
            "par": row[5],
            "eg_cnt": row[6] or 0,
            "uk_cnt": row[7] or 0,
            "has_mono": row[8] or 0,
            "pop": row[9] or 0,
        }

    monos = {}
    for row in cur.execute(
        f"SELECT ingredient_id, {', '.join(TEXT_FIELDS)}, source, last_reviewed, keywords_json FROM monographs"
    ).fetchall():
        iid = row[0]
        monos[iid] = {
            "fields": {f: (v or "") for f, v in zip(TEXT_FIELDS, row[1 : 1 + len(TEXT_FIELDS)])},
            "source": row[-3] or "",
            "last_reviewed": row[-2] or "",
            "keywords_json": row[-1] or "{}",
        }

    raw_monos = {}
    for row in rcur.execute(
        f"SELECT ingredient_id, {', '.join(TEXT_FIELDS)} FROM ingredient_monographs WHERE lang='en'"
    ).fetchall():
        raw_monos[row[0]] = {f: (v or "") for f, v in zip(TEXT_FIELDS, row[1:])}

    products = cur.execute(
        """
        SELECT id, market, trade_name, scientific_name, manufacturer, drug_class,
               route, price_egp, bnf_chapter_code, bnf_section_code,
               bnf_paragraph_code, popularity_score
        FROM products
        """
    ).fetchall()
    prod_by_id = {p[0]: p for p in products}

    pi_by_prod = defaultdict(list)
    pi_by_ing = defaultdict(list)
    pi_order = {}
    pi_cols = [r[1] for r in cur.execute("PRAGMA table_info(product_ingredients)").fetchall()]
    if "display_order" in pi_cols:
        for pid, iid, dord in cur.execute("SELECT product_id, ingredient_id, display_order FROM product_ingredients").fetchall():
            pi_by_prod[pid].append(iid)
            pi_by_ing[iid].append(pid)
            pi_order[(pid, iid)] = dord
    else:
        for pid, iid in cur.execute("SELECT product_id, ingredient_id FROM product_ingredients").fetchall():
            pi_by_prod[pid].append(iid)
            pi_by_ing[iid].append(pid)

    lines = [
        "# Dawaa v1.0.2+3 Deep Clinical Audit (Read-Only)",
        "",
        "Generated automatically by `data_pipeline/scripts/17_deep_clinical_audit.py` (strictly read-only against `dawaa_en.db` and `dawaa.db`).",
        "",
        f"- Products audited: **{len(products):,}** (`EG`: {sum(1 for p in products if p[1]=='EG'):,}, `UK`: {sum(1 for p in products if p[1]=='UK'):,})",
        f"- Ingredients audited: **{len(ings):,}**",
        f"- Monographs audited: **{len(monos):,}**",
        "",
    ]

    summary_rows = []

    # ------------------------------------------------------------------
    # 1. Combination-Product Primary Ingredient & BNF Chapter Hijacking
    # ------------------------------------------------------------------
    combo_prods = [p for p in products if len(pi_by_prod[p[0]]) > 1]
    hijacked_by_ing = Counter()
    hijacked_items = []
    misrouted_otc_neuro = []
    mono_hijacked_count = 0

    for p in combo_prods:
        pid, mkt, tn, sci, mfr, dcls, route, price, ch, sec, par, pop = p
        linked = pi_by_prod[pid]
        # Mirror 03_build_merged_db.py: first linked ingredient with a UK BNF chapter becomes product chapter.
        # Mirror database_service.dart: alphabetically first ingredient with has_monograph becomes default monograph.
        ing_objs = [ings[i] for i in linked if i in ings]
        uk_ordered = [o for o in ing_objs if o["ch"] is not None]
        first_bnf_ing = next((o for o in ing_objs if o["ch"] == ch and o["sec"] == sec), uk_ordered[0] if uk_ordered else None)
        mono_candidates = sorted(
            [o for o in ing_objs if o["has_mono"]],
            key=lambda o: (pi_order.get((pid, o["id"]), 100), o["name"].lower()),
        )
        default_mono_ing = mono_candidates[0] if mono_candidates else None

        reason = None
        hijacker = None
        if first_bnf_ing and first_bnf_ing["name"].lower().strip() in SECONDARY_EXACT_TOKENS:
            hijacker = first_bnf_ing["name"]
            reason = f"BNF chapter `{ch}/{sec}` driven by secondary ingredient `{hijacker}`"
        elif first_bnf_ing and any(
            k in first_bnf_ing["name"].lower()
            for k in ("caffeine", "ascorbic", "vitamin c", "menthol", "lidocaine", "sodium chloride", "clavulanic", "chlorphen", "bromphen", "phenyleph", "pseudoeph", "hydrochlorothiazide", "pyridoxine")
        ):
            # Only flag if there is a major non-secondary co-ingredient
            others = [o["name"] for o in ing_objs if o["id"] != first_bnf_ing["id"] and o["name"].lower().strip() not in SECONDARY_EXACT_TOKENS]
            if others:
                hijacker = first_bnf_ing["name"]
                reason = f"BNF chapter `{ch}/{sec}` driven by `{hijacker}` over {', '.join(others[:2])}"

        if default_mono_ing and default_mono_ing["name"].lower().strip() in SECONDARY_EXACT_TOKENS:
            other_mono = [o["name"] for o in mono_candidates if o["id"] != default_mono_ing["id"] and o["name"].lower().strip() not in SECONDARY_EXACT_TOKENS]
            if other_mono:
                mono_hijacked_count += 1
                if not reason:
                    hijacker = default_mono_ing["name"]
                    reason = f"Default monograph alphabetically hijacked by `{hijacker}` (over `{other_mono[0]}`)"

        if hijacker:
            hijacked_by_ing[hijacker] += 1
            hijacked_items.append((pop, pid, mkt, tn, sci, ch, sec, hijacker, default_mono_ing["name"] if default_mono_ing else "(none)", reason))

        # Flag OTC/cold/analgesic/vitamin combo mapped under Neurology/ADHD/Malignant/Anaesthesia
        otc_hint = re.search(
            r"\b(panadol|cetal|adol|abimol|congestal|comtrex|123|cold|flu|sinus|cough|migraine|analges|paracetamol|acetaminophen|ibuprofen|aspirin|diclofenac|naproxen|vitamin|multivit|calci|omega|antiseptic|haemorrhoid|hemorrhoid|proct|lidocaine)\b",
            f"{tn} {sci or ''}",
            re.I,
        )
        if otc_hint and ch in ("04", "08", "15"):
            # Skip genuine CNS/oncology/anesthesia if primary is genuine CNS? We check specifically 0404/08/15 or OTC cold/flu/analgesic!
            if ch in ("08", "15") or sec == "0404" or re.search(r"\b(cold|flu|congestal|comtrex|panadol|cetal|vitamin)\b", tn, re.I):
                misrouted_otc_neuro.append((pop, pid, mkt, tn, sci, f"{ch}/{sec} ({sections.get(sec, '')})"))

    hijacked_items.sort(key=lambda x: (-x[0], x[1]))
    misrouted_otc_neuro.sort(key=lambda x: (-x[0], x[1]))

    # Check exact single-name "caffeine" / "0404" hijack counts too
    caffeine_0404 = sum(1 for p in combo_prods if p[9] == "0404" and "caffeine" in (p[3] or "").lower())
    summary_rows.append(("Combo products audited", f"{len(combo_prods):,}"))
    summary_rows.append(("Combo products with BNF or monograph hijack", f"{len(hijacked_items):,} (default monograph alphabetical hijack: {mono_hijacked_count:,})"))
    summary_rows.append(("Combo OTC/cold/pain/vitamin mapped to ch 0404 / 08 / 15", f"{len(misrouted_otc_neuro):,} (caffeine -> `0404` ADHD/CNS stimulants: {caffeine_0404:,})"))

    # ------------------------------------------------------------------
    # 2. Silent Mid-Sentence Truncation (NO ellipsis, ending in '.')
    # ------------------------------------------------------------------
    dangling_re = re.compile(
        r"\b(treatment|management|for|of|in|to|with|and|or|the|a|an|by|as|such as|including|"
        r"patients|following|indicated for|contraindicated in|use in|caused by|due to|"
        r"associated with|greater than|less than|at least|every|maximum|dose of|see|table|"
        r"section|used for|administered|recommended|between|from|under|over|into|about|"
        r"during|after|before|when|where|which|that|who|if|may|should|must|can|will|"
        r"also|however|therefore|than|more|less|either|neither|both|not|only|up|per|than)\.$",
        re.I,
    )
    trunc_counts = Counter()
    colon_lost_counts = Counter()
    trunc_examples = []
    priority_fields = {"what_it_is_for", "how_to_take", "who_can_cannot_take", "serious_side_effects", "pregnancy_breastfeeding"}

    for iid, m in sorted(monos.items()):
        rm = raw_monos.get(iid, {})
        for f in TEXT_FIELDS:
            val = m["fields"][f]
            if not val:
                continue
            rval = rm.get(f, "")
            sents = split_sentences(val)
            flagged_here = False
            for s in sents:
                # Ignore legitimate sentences like "Treat patients." if very short? Focus on suspicious dangling endings
                m_dang = dangling_re.search(s)
                if m_dang:
                    word = m_dang.group(1).lower()
                    # Reduce obvious false positives on normal English endings like "in patients." / "recommended." / "administered."
                    if word in ("patients", "recommended", "administered", "management", "treatment"):
                        # Only flag if raw text has a colon or continuation right after that stem!
                        stem = s[:-1]
                        pos = rval.lower().find(stem[-28:].lower()) if len(stem) >= 20 else -1
                        if pos >= 0:
                            after = rval[pos + min(28, len(stem)) : pos + min(28, len(stem)) + 20]
                            if not re.match(r"^\s*[:•▪●\-\(\[]?\s*(?:\n|[a-zA-Z0-9])", after) or after.lstrip().startswith("."):
                                continue
                            if after.lstrip().startswith((":", "of ", "for ", "in ", "with ", "to ", "by ", "and ", "or ")):
                                pass
                            else:
                                continue
                        else:
                            continue
                    trunc_counts[f] += 1
                    flagged_here = True
                    trunc_examples.append((0 if f in priority_fields else 1, -ings[iid]["eg_cnt"] - ings[iid]["uk_cnt"], iid, ings[iid]["name"], f, word, s, rval[:260]))
            # Check lost list items right after ':' in raw text
            if ":" in rval and not flagged_here:
                for cm in re.finditer(r"([A-Za-z][^.\n:]{15,90}):\s*(?:•|▪|●|\n|\s+-\s+)([^\n]{10,80})", rval):
                    lead = cm.group(1).strip()
                    item = cm.group(2).strip()
                    if lead[-25:].lower() in val.lower() and item[:18].lower() not in val.lower():
                        # Check if lead ended with a period in en val
                        if re.search(re.escape(lead[-22:]) + r"\.", val, re.I):
                            colon_lost_counts[f] += 1
                            trunc_examples.append((0 if f in priority_fields else 1, -ings[iid]["eg_cnt"] - ings[iid]["uk_cnt"], iid, ings[iid]["name"], f, "lost-after-colon", lead + ".", f"RAW: {lead}: {item}"))
                            break

    trunc_examples.sort(key=lambda x: (x[0], x[1], x[2]))
    total_trunc = sum(trunc_counts.values())
    total_colon_lost = sum(colon_lost_counts.values())
    summary_rows.append(("Silent mid-sentence truncations (dangling `.` ending)", f"{total_trunc:,} sentences (plus {total_colon_lost:,} lost-after-colon list headers)"))

    # ------------------------------------------------------------------
    # 3. Merged Pediatric/Adult Dosing & Dropped Age/Number Ranges
    # ------------------------------------------------------------------
    ped_no_age = []
    ped_adult_fused = []
    broken_ranges = []

    age_or_wt_re = re.compile(r"\b(years?|yr|yrs|months?|mo|weeks?|wk|days?|kg|lb|infants?|neonates?|adolescents?|older|under|younger|aged|≥|<=|<|>)\b", re.I)
    broken_range_re = re.compile(
        r"(?:^|[:;,]\s*|\band\s+|\bor\s+)(to\s+\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|iu)\b)"
        r"|(\bup\s+to\s+(?:mg|mcg|g|ml|units?|iu)\b)"
        r"|(\bevery\s+to\b)"
        r"|(\baged\s+to\b)"
        r"|(\bfrom\s+to\s+\d)"
        r"|(\b\d+\s+to\s+(?:mg|mcg|g|ml|units?)\b)"
        r"|(\b0(?:\.0+)?\s*(?:mg|mcg|g)\b)"
        r"|((?:dose|is|of|take|give|max|maximum)\s+(?:mg|mcg|mL|ml)\b)",
        re.I,
    )

    for iid, m in sorted(monos.items()):
        how = m["fields"]["how_to_take"]
        if not how:
            continue
        rhow = raw_monos.get(iid, {}).get("how_to_take", "")
        ing_name = ings[iid]["name"]
        pcnt = ings[iid]["eg_cnt"] + ings[iid]["uk_cnt"]

        for idx, raw_ln in enumerate(how.split("\n"), 1):
            ln = re.sub(r"^\d+\.\s*", "", raw_ln).strip()
            if not ln:
                continue
            has_ped = bool(re.search(r"\b(pediatric|children|child)\b", ln, re.I))
            has_adult = bool(re.search(r"\b(adults?|maximum|max\b)\b", ln, re.I))
            is_ped_exclusion = bool(re.search(r"\b(safety and effectiveness.{0,30}not been established|not recommended in pediatric|not indicated in pediatric|contraindicated.{0,25}children)\b", ln, re.I))

            if has_ped and not is_ped_exclusion and not age_or_wt_re.search(ln):
                ped_no_age.append((-pcnt, iid, ing_name, idx, ln, rhow))
            if has_ped and has_adult and not is_ped_exclusion and re.search(r"\bpediatric\b|\bchildren\b", ln, re.I) and re.search(r"\badults?\b", ln, re.I):
                # Distinguish "Adults and children 12+" single clause from genuinely fused two-regimen sentences
                if not re.match(r"^(?:in\s+)?adults\s+and\s+(?:adolescents|children|pediatric\s+patients)\s+(?:\d+|over|older|>=|weighing|greater)", ln, re.I):
                    ped_adult_fused.append((-pcnt, iid, ing_name, idx, ln, rhow))
            elif has_ped and re.search(r"\bpediatric starting dose\b", ln, re.I) and re.search(r"\bmaximum dose\b", ln, re.I):
                ped_adult_fused.append((-pcnt, iid, ing_name, idx, ln, rhow))

            bm = broken_range_re.search(ln)
            if bm:
                hit = next(g for g in bm.groups() if g)
                broken_ranges.append((-pcnt, iid, ing_name, idx, hit, ln, rhow))

    ped_no_age.sort()
    ped_adult_fused.sort()
    broken_ranges.sort()
    summary_rows.append(("`how_to_take` pediatric clauses missing age/weight", f"{len(ped_no_age):,}"))
    summary_rows.append(("`how_to_take` merged pediatric + adult dosing lines", f"{len(ped_adult_fused):,}"))
    summary_rows.append(("`how_to_take` broken numeric/unit ranges", f"{len(broken_ranges):,}"))

    # ------------------------------------------------------------------
    # 4. Route / Formulation Mismatch Across ALL 2,425 Monographs
    # ------------------------------------------------------------------
    narrow_route_re = re.compile(
        r"\b(intravenous(?:ly)?\s+use\s+only|for\s+intravenous\s+use\s+only|subcutaneous\s+use\s+only|"
        r"for\s+subcutaneous\s+use\s+only|intramuscular\s+use\s+only|for\s+intramuscular\s+use\s+only|"
        r"ophthalmic\s+solution|affected\s+eye\(s\)|instill.{0,20}eye|topical\s+use\s+only|"
        r"apply\s+to\s+(?:the\s+)?(?:affected\s+)?skin|painful\s+knee|pump\s+actuations?|"
        r"for\s+oral\s+inhalation\s+only|inhaler|nasal\s+spray|for\s+intranasal\s+use|"
        r"vaginally|insert.{0,20}rectum|suppository|transdermal\s+patch|mouthwash|gargle)\b",
        re.I,
    )
    oral_sys_re = re.compile(r"\b(orally|oral\s+dose|swallow\s+tablets?|tablets?\s+orally|capsules?\s+orally|mg\s+orally|intravenous\s+infusion|iv\s+bolus)\b", re.I)

    route_mismatches = []
    for iid, m in monos.items():
        pids = pi_by_ing.get(iid, [])
        if not pids:
            continue
        fcounts = Counter(classify_form(prod_by_id[p][6], prod_by_id[p][2]) for p in pids if p in prod_by_id)
        total_p = sum(fcounts.values())
        dom_form, dom_cnt = fcounts.most_common(1)[0]
        dom_share = dom_cnt / total_p
        how = m["fields"]["how_to_take"]
        contra = m["fields"]["who_can_cannot_take"]
        blob = f"{how}\n{contra}"

        oral_share = (fcounts["oral_solid"] + fcounts["oral_liquid"]) / total_p
        local_share = (fcounts["topical"] + fcounts["ophthalmic_otic"] + fcounts["inhaled_nasal"]) / total_p

        mismatch_type = None
        hits = sorted(set(x.lower() for x in narrow_route_re.findall(blob)))
        if oral_share >= 0.55 and hits:
            # Exclude oral-route drugs whose hits are only non-oral warnings? Flag specifically narrow route lock!
            bad_hits = [
                h for h in hits
                if any(k in h for k in ("intravenous", "subcutaneous", "intramuscular", "ophthalmic", "eye", "topical", "skin", "knee", "pump", "inhal", "nasal", "vagin", "rectum", "suppository", "patch", "mouthwash", "gargle"))
            ]
            if bad_hits:
                mismatch_type = f"Oral-dominant ({oral_share:.0%}) vs narrow route text: {', '.join(bad_hits[:3])}"
        elif local_share >= 0.55 and oral_sys_re.search(how):
            sys_hits = sorted(set(x.lower() for x in oral_sys_re.findall(how)))
            mismatch_type = f"Local/non-systemic-dominant ({dom_form} {dom_share:.0%}) vs systemic dosing: {', '.join(sys_hits[:3])}"

        if mismatch_type:
            route_mismatches.append((total_p, iid, ings[iid]["name"], dom_form, dict(fcounts), mismatch_type, how[:150]))

    route_mismatches.sort(key=lambda x: (-x[0], x[1]))
    summary_rows.append(("Route / formulation mismatched monographs", f"{len(route_mismatches):,}"))

    # ------------------------------------------------------------------
    # 5. Foreign Drug / Wrong-Label Contamination & Residual Junk
    # ------------------------------------------------------------------
    foreign_drugs = [
        "butalbital", "hydrocodone", "oxycodone", "hydromorphone", "fentanyl",
        "phenylephrine", "dextromethorphan", "guaifenesin", "diphenhydramine",
        "acetaminophen", "paracetamol", "ibuprofen", "aspirin", "codeine",
        "pseudoephedrine", "chlorpheniramine", "omeprazole", "metformin",
        "amlodipine", "lisinopril", "valsartan", "hydrochlorothiazide",
    ]
    foreign_hits = []
    junk_counts = Counter()
    junk_samples = defaultdict(list)

    for iid, m in sorted(monos.items()):
        name_low = ings[iid]["name"].lower()
        # Only inspect single-ingredient monographs (skip combos with '/' or ' and ' or 'with')
        is_combo_ing = any(sep in name_low for sep in ("/", " and ", " with ", "co-"))
        check_blob = "\n".join(
            m["fields"][f] for f in ("summary", "what_it_is_for", "how_to_take", "who_can_cannot_take", "serious_side_effects")
        )
        if not is_combo_ing:
            prominent = []
            for fd in foreign_drugs:
                if fd in name_low or (fd == "acetaminophen" and "paracetamol" in name_low) or (fd == "paracetamol" and "acetaminophen" in name_low):
                    continue
                # Avoid flagging legitimate "interaction" or "allergy to aspirin/NSAID" warnings — check summary/what_it_is_for/how_to_take product-name phrasing!
                core_blob = "\n".join(m["fields"][f] for f in ("summary", "what_it_is_for", "how_to_take"))
                if re.search(rf"\b{re.escape(fd)}\b", core_blob, re.I):
                    # Filter obvious legitimate comparative/class mentions
                    for s in split_sentences(core_blob):
                        if re.search(rf"\b{re.escape(fd)}\b", s, re.I):
                            if re.search(r"\b(allergic to|hypersensitivity to|compared with|concomitant|prior to|switch(?:ing)? from|in combination with|added to|other products? containing|do not use with)\b", s, re.I):
                                continue
                            prominent.append((fd, s[:140]))
                            break
            if prominent:
                foreign_hits.append((ings[iid]["eg_cnt"] + ings[iid]["uk_cnt"], iid, ings[iid]["name"], prominent[0][0], prominent[0][1]))

        # Non-clinical junk scan across ALL 11 fields
        for f in TEXT_FIELDS:
            v = m["fields"][f]
            if not v:
                continue
            checks = [
                ("word_error", r"\bError!\s*Hyperlink|Hyperlink reference not valid"),
                ("html_tag", r"<\/?[a-z]{1,10}(?:\s+[^>]*)?>|&(?:amp|lt|gt|quot|#\d+);"),
                ("fda_section_ref", r"\(\s*\d+(?:\.\d+)+\s*\)"),
                ("lone_symbol_bullet", r"(?:^|\s)[•▪●■†‡*]{1,2}\s"),
                ("http_url", r"https?://\S+"),
                ("toll_free_phone", r"\b1-8\d{2}-\d{3}-\d{4}\b"),
                ("weird_leading_lower", r"(?:^|\n\d+\.\s+)[a-z]{2,}"),
                ("dropped_initial_susp", r"(?:^|\n\d+\.\s+)(?:Ever|Atal|Ndividualize|Ypertension|Epatotoxicity|Ursing|Erotonin|Emales|Rolongation|Isks|Ncreased|Erebrovascular|Dminister|Ssess|Btain|Efore)\b"),
            ]
            for label, pat in checks:
                if re.search(pat, v):
                    junk_counts[label] += 1
                    if len(junk_samples[label]) < 5:
                        hm = re.search(pat, v)
                        s = max(0, hm.start() - 12)
                        e = min(len(v), hm.end() + 40)
                        junk_samples[label].append(f"[{iid} {ings[iid]['name']}:{f}] `{v[s:e].replace(chr(10), ' ')}`")

    foreign_hits.sort(key=lambda x: (-x[0], x[1]))
    summary_rows.append(("Single-ingredient foreign drug mentions in core fields", f"{len(foreign_hits):,}"))
    summary_rows.append(("Monograph fields with FDA `(2.1)` style refs", f"{junk_counts['fda_section_ref']:,}"))
    summary_rows.append(("Monograph fields with leftover `http://` / phone / bullet junk", f"{junk_counts['http_url'] + junk_counts['toll_free_phone'] + junk_counts['lone_symbol_bullet']:,}"))

    # ------------------------------------------------------------------
    # 6. High-Alert, NTI, Teratogen & Pediatric-Ban Completeness Matrix
    # ------------------------------------------------------------------
    def find_ing_id(query):
        ql = query.lower()
        exact = [o for o in ings.values() if o["name"].lower() == ql and o["has_mono"]]
        if exact:
            return sorted(exact, key=lambda o: -(o["eg_cnt"] + o["uk_cnt"]))[0]["id"]
        starts = [o for o in ings.values() if o["name"].lower().startswith(ql) and "/" not in o["name"] and o["has_mono"]]
        if starts:
            return sorted(starts, key=lambda o: -(o["eg_cnt"] + o["uk_cnt"]))[0]["id"]
        starts_any = [o for o in ings.values() if o["name"].lower().startswith(ql) and o["has_mono"]]
        if starts_any:
            return sorted(starts_any, key=lambda o: -(o["eg_cnt"] + o["uk_cnt"]))[0]["id"]
        any_m = [o for o in ings.values() if ql in o["name"].lower() and "/" not in o["name"] and o["has_mono"]]
        if any_m:
            return sorted(any_m, key=lambda o: -(o["eg_cnt"] + o["uk_cnt"]))[0]["id"]
        any_no_mono = [o for o in ings.values() if ql in o["name"].lower() and "/" not in o["name"]]
        if any_no_mono:
            return sorted(any_no_mono, key=lambda o: -(o["eg_cnt"] + o["uk_cnt"]))[0]["id"]
        return None

    def eval_rule(iid, required_regex, fields_to_check, warn_regex=None):
        if iid is None or iid not in monos:
            return "FAIL", "Missing monograph"
        blob = "\n".join(monos[iid]["fields"][f] for f in fields_to_check)
        if not blob.strip():
            return "FAIL", "Empty safety fields"
        if re.search(required_regex, blob, re.I):
            return "PASS", re.search(required_regex, blob, re.I).group(0)[:60]
        if warn_regex and re.search(warn_regex, blob, re.I):
            return "WARN", f"Partial only: {re.search(warn_regex, blob, re.I).group(0)[:50]}"
        return "FAIL", "Expected critical warning not found"

    teratogen_specs = [
        ("Isotretinoin", r"contraindicated.{0,30}pregnan|birth defects|embryo-?fetal", r"pregnan|fetal"),
        ("Sodium valproate", r"teratogen|neural tube|congenital malformation", r"pregnan"),
        ("Methotrexate", r"embryo-?fetal|contraindicated.{0,40}pregnan|fetal death", r"pregnan"),
        ("Warfarin sodium", r"contraindicated.{0,40}pregnan|fetal harm|teratogen", r"pregnan"),
        ("Misoprostol", r"abort|miscarriage|contraindicated.{0,30}pregnan|fetal", r"pregnan"),
        ("Thalidomide", r"birth defects|embryo-?fetal|teratogen|contraindicated.{0,30}pregnan", r"pregnan"),
        ("Finasteride", r"pregnan.{0,40}(?:not|contraindicated|crushed|harm|male fetus)", r"pregnan"),
        ("Atorvastatin", r"pregnan|breastfeed|embryo-?fetal", r"fetal"),
        ("Rosuvastatin", r"pregnan|breastfeed|embryo-?fetal", r"fetal"),
        ("Simvastatin", r"pregnan|breastfeed|embryo-?fetal", r"fetal"),
        ("Lisinopril", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Ramipril", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Enalapril", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Captopril", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Losartan", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Valsartan", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Candesartan", r"fetal toxicity|discontinue.{0,30}pregnan|injury or death to the developing fetus", r"pregnan"),
        ("Doxycycline", r"tooth discoloration|discoloration of the teeth|pregnan|fetal", r"pregnan|teeth"),
        ("Tetracycline", r"tooth discoloration|discoloration of the teeth|pregnan|fetal", r"pregnan|teeth"),
        ("Lithium carbonate", r"ebstein|cardiovascular malformation|fetal harm|pregnan", r"pregnan"),
        ("Carbamazepine", r"teratogen|neural tube|birth defect|pregnan", r"pregnan|spina"),
        ("Phenytoin", r"birth defect|fetal hydantoin|teratogen|pregnan", r"pregnan"),
        ("Ibuprofen", r"30 weeks|ductus arteriosus|third trimester|oligohydramnios", r"pregnan"),
        ("Diclofenac sodium", r"30 weeks|ductus arteriosus|third trimester|oligohydramnios", r"pregnan"),
    ]
    ped_ban_specs = [
        ("Aspirin", r"reye|under\s+16", r"children|teenager"),
        ("Codeine phosphate", r"younger than 12|under 12|tonsillectomy", r"children"),
        ("Tramadol hydrochloride", r"younger than 12|under 12|tonsillectomy", r"children"),
        ("Loperamide hydrochloride", r"less than 2 years|under 2 years|respiratory depression", r"children"),
        ("Doxycycline", r"8 years|tooth discoloration|teeth", r"pediatric|children"),
        ("Tetracycline", r"8 years|tooth discoloration|teeth", r"pediatric|children"),
        ("Ciprofloxacin", r"arthropathy|musculoskeletal|tendon|pediatric", r"children"),
        ("Levofloxacin", r"arthropathy|musculoskeletal|tendon|pediatric", r"children"),
        ("Promethazine", r"less than 2 years|under 2 years|respiratory depression", r"children"),
        ("Metoclopramide", r"extrapyramidal|tardive|dystoni|less than 1 year|pediatric", r"children"),
    ]
    nti_specs = [
        ("Paracetamol", r"4,000\s*mg|4\s*g", r"hepatotox|liver", ("how_to_take", "serious_side_effects")),
        ("Methotrexate", r"once\s+weekly|weekly", r"fatal|toxicity", ("how_to_take", "serious_side_effects")),
        ("Insulin glargine", r"never\s+share|hypoglycem", r"individualize", ("how_to_take", "serious_side_effects")),
        ("Insulin human", r"never\s+share|hypoglycem", r"individualize", ("how_to_take", "serious_side_effects")),
        ("Insulin aspart", r"never\s+share|hypoglycem", r"individualize", ("how_to_take", "serious_side_effects")),
        ("Insulin Lispro", r"never\s+share|hypoglycem", r"individualize", ("how_to_take", "serious_side_effects")),
        ("Heparin sodium", r"bleeding|hemorrhag|hit\b|thrombocytopen", r"strength", ("how_to_take", "serious_side_effects")),
        ("Enoxaparin", r"spinal|epidural|bleeding|hemorrhag", r"weight|renal", ("how_to_take", "serious_side_effects")),
        ("Digoxin", r"renal|toxic|narrow|arrhythm", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Lithium carbonate", r"serum lithium|toxicity|narrow", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Theophylline", r"serum|level|toxicity|seizure", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Potassium chloride", r"hyperkalem|slowly|meals|ulcer", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Colchicine", r"fatal|overdose|renal|cyp3a4|p-gp", r"monitor", ("how_to_take", "serious_side_effects", "who_can_cannot_take")),
        ("Amiodarone hydrochloride", r"pulmonary|hepatic|thyroid|qt", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Morphine sulfate", r"respiratory depression|addiction|naloxone", r"opioid", ("how_to_take", "serious_side_effects")),
        ("Fentanyl", r"respiratory depression|fatal|addiction", r"opioid", ("how_to_take", "serious_side_effects")),
        ("Vancomycin", r"nephrotox|ototox|red man|infusion", r"renal", ("how_to_take", "serious_side_effects")),
        ("Gentamicin", r"nephrotox|ototox|serum|renal", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Amikacin", r"nephrotox|ototox|serum|renal", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Tacrolimus", r"nephrotox|infection|malignanc|trough|level", r"monitor", ("how_to_take", "serious_side_effects")),
        ("Ciclosporin", r"nephrotox|hypertension|infection|level|monitor", r"renal", ("how_to_take", "serious_side_effects")),
    ]

    matrix_fail = matrix_warn = matrix_pass = 0
    teratogen_results = []
    for dname, req, warn in teratogen_specs:
        iid = find_ing_id(dname)
        st, ev = eval_rule(iid, req, ("pregnancy_breastfeeding", "who_can_cannot_take", "serious_side_effects"), warn)
        teratogen_results.append((dname, iid, st, ev))
        if st == "PASS":
            matrix_pass += 1
        elif st == "WARN":
            matrix_warn += 1
        else:
            matrix_fail += 1

    ped_results = []
    for dname, req, warn in ped_ban_specs:
        iid = find_ing_id(dname)
        st, ev = eval_rule(iid, req, ("how_to_take", "who_can_cannot_take", "serious_side_effects"), warn)
        ped_results.append((dname, iid, st, ev))
        if st == "PASS":
            matrix_pass += 1
        elif st == "WARN":
            matrix_warn += 1
        else:
            matrix_fail += 1

    nti_results = []
    for dname, req, warn, flds in nti_specs:
        iid = find_ing_id(dname)
        st, ev = eval_rule(iid, req, flds, warn)
        nti_results.append((dname, iid, st, ev))
        if st == "PASS":
            matrix_pass += 1
        elif st == "WARN":
            matrix_warn += 1
        else:
            matrix_fail += 1

    summary_rows.append(("High-alert/teratogen/pediatric matrix", f"PASS={matrix_pass}, WARN={matrix_warn}, FAIL={matrix_fail}"))

    # ------------------------------------------------------------------
    # 7. Equivalents & Alternatives Clinical Coherence Audit
    # ------------------------------------------------------------------
    top100_ings = sorted(
        [o for o in ings.values() if o["eg_cnt"] > 0],
        key=lambda o: (-o["pop"], -o["eg_cnt"]),
    )[:100]
    eq_route_mixed = 0
    eq_strength_mismatch = 0
    eq_tested = 0
    alt_route_mismatch_rank1 = 0
    alt_tested = 0
    eq_examples = []
    alt_examples = []

    for o in top100_ings:
        # Pick the top-ranked oral tablet EG product for this ingredient
        row = cur.execute(
            """
            SELECT p.id, p.trade_name, p.route, p.bnf_paragraph_code
            FROM products p
            JOIN product_ingredients pi ON pi.product_id = p.id
            WHERE pi.ingredient_id = ? AND p.market = 'EG'
            ORDER BY p.popularity_score DESC, p.trade_name ASC
            LIMIT 10
            """,
            (o["id"],),
        ).fetchall()
        oral_prod = next((r for r in row if classify_form(r[2], r[1]) == "oral_solid"), None)
        if not oral_prod:
            continue
        pid, tn, route, par = oral_prod
        sig = extract_strength_signature(tn)
        detail = fetch_app_product_detail(cur, pid)
        if not detail:
            continue
        _, _, eqs_eg, _, alts = detail

        # Check Equivalents (EG): does a non-oral_solid appear ahead of an oral_solid match?
        if eqs_eg:
            eq_tested += 1
            forms = [classify_form(e[4], e[2]) for e in eqs_eg[:10]]
            first_non_oral = next((idx for idx, fm in enumerate(forms) if fm != "oral_solid"), None)
            later_oral = any(fm == "oral_solid" for fm in forms[first_non_oral + 1 :]) if first_non_oral is not None else False
            if first_non_oral is not None and later_oral:
                eq_route_mixed += 1
                if len(eq_examples) < 15:
                    eq_examples.append((tn, eqs_eg[first_non_oral][2], eqs_eg[first_non_oral][4], first_non_oral + 1))
            if sig and eqs_eg[0][2]:
                top_sig = extract_strength_signature(eqs_eg[0][2])
                if top_sig and top_sig != sig:
                    eq_strength_mismatch += 1

        # Check Alternatives: is rank #1 a different route (e.g. injectable/topical/drops for oral tablet)?
        alts_eg = [a for a in alts if a[1] == "EG"]
        if alts_eg:
            alt_tested += 1
            rank1 = alts_eg[0]
            r1_form = classify_form(rank1[4], rank1[2])
            if r1_form != "oral_solid":
                alt_route_mismatch_rank1 += 1
                if len(alt_examples) < 15:
                    alt_examples.append((tn, par, rank1[2], rank1[4], r1_form))

    summary_rows.append(("Top-100 oral tablet `Equivalents` mixing non-oral before oral", f"{eq_route_mixed} / {eq_tested}"))
    summary_rows.append(("Top-100 oral tablet `Equivalents` top-1 strength mismatch", f"{eq_strength_mismatch} / {eq_tested}"))
    summary_rows.append(("Top-100 oral tablet `Alternatives` EG rank #1 non-oral route", f"{alt_route_mismatch_rank1} / {alt_tested}"))

    # ------------------------------------------------------------------
    # 8. Suspicious Product-to-Ingredient Links & Price/Data Outliers
    # ------------------------------------------------------------------
    unlinked_prods = cur.execute(
        "SELECT COUNT(*) FROM products p WHERE NOT EXISTS (SELECT 1 FROM product_ingredients pi WHERE pi.product_id = p.id)"
    ).fetchone()[0]
    eg_null_bnf = cur.execute("SELECT COUNT(*) FROM products WHERE market='EG' AND bnf_chapter_code IS NULL").fetchone()[0]

    form_conflicts = []
    price_low = []
    price_high_oral = []
    dirty_names = []
    dirty_mfr = []

    for p in products:
        pid, mkt, tn, sci, mfr, dcls, route, price, ch, sec, par, pop = p
        tl = (tn or "").lower()
        rl = (route or "").lower()
        # Check trade_name vs stored route mismatches
        if re.search(r"\beye\s*drops?\b", tl) and "ophthalmic" not in rl and "eye" not in rl:
            form_conflicts.append((pid, mkt, tn, route, "EYE DROPS name vs route"))
        elif re.search(r"\b(cream|oint\w*)\b", tl) and ("oral" in rl or "inject" in rl):
            form_conflicts.append((pid, mkt, tn, route, "CREAM/OINT name vs systemic route"))
        elif re.search(r"\bsyrup\b", tl) and ("tablet" in rl or "inject" in rl or "topical" in rl):
            form_conflicts.append((pid, mkt, tn, route, "SYRUP name vs non-liquid route"))
        elif re.search(r"\bvial\b", tl) and "oral" in rl:
            form_conflicts.append((pid, mkt, tn, route, "VIAL name vs oral route"))
        elif re.search(r"\b\d+\s*tabs?\b|\bf\.c\.tabs?", tl) and ("inject" in rl or "topical" in rl or "ophthalmic" in rl):
            form_conflicts.append((pid, mkt, tn, route, "TABS name vs non-oral route"))

        if mkt == "EG" and price is not None:
            if price < 1.0:
                price_low.append((price, pid, tn, sci))
            elif price > 20000.0 and classify_form(route, tn) == "oral_solid":
                price_high_oral.append((price, pid, tn, sci, ch))

        if re.search(r"n/a|null|undefined|&amp;|&#\d+;|  |\(\s*\)|\[\s*\]", tn or "", re.I):
            dirty_names.append((pid, mkt, tn))
        if mfr and re.search(r"n/a|null|undefined|&amp;|&#\d+;|  ", mfr, re.I):
            dirty_mfr.append((pid, mkt, mfr))

    price_low.sort()
    price_high_oral.sort(reverse=True)
    summary_rows.append(("Products with no linked ingredient", f"{unlinked_prods:,}"))
    summary_rows.append(("EG products with NULL BNF chapter", f"{eg_null_bnf:,}"))
    summary_rows.append(("Trade-name vs stored `route` conflicts", f"{len(form_conflicts):,}"))
    summary_rows.append(("EG price outliers (<1 EGP / oral >20,000 EGP)", f"{len(price_low):,} / {len(price_high_oral):,}"))
    summary_rows.append(("Dirty `trade_name` / `manufacturer` strings", f"{len(dirty_names):,} / {len(dirty_mfr):,}"))

    # ------------------------------------------------------------------
    # Assemble ~/dawaa/deep_medical_audit.md
    # ------------------------------------------------------------------
    lines.append("## Executive Summary")
    lines.append("")
    lines.append("| Audit Dimension | Result |")
    lines.append("|---|---|")
    for k, v in summary_rows:
        lines.append(f"| {k} | {v} |")
    lines.append("")

    # Section 1
    lines.extend([
        "## 1. Combination-Product Primary Ingredient & BNF Chapter Hijacking (CRITICAL)",
        "",
        f"Multi-ingredient products: **{len(combo_prods):,}**. Flagged **{len(hijacked_items):,}** where BNF chapter or default displayed monograph is driven by a secondary/adjuvant/stimulant/salt ingredient (of which **{mono_hijacked_count:,}** suffer alphabetical default-monograph hijacking even when the BNF chapter is right). Flagged **{len(misrouted_otc_neuro):,}** OTC/cold/pain/vitamin combo products mapped under BNF `04.04` (CNS stimulants / ADHD), `08` (Malignant Disease), or `15` (Anaesthesia), including **{caffeine_0404:,}** caffeine combinations under `0404`.",
        "",
        "**Root cause:** `03_build_merged_db.py:372-373` assigns the product's BNF chapter from the *first* matched ingredient in `scientific_name` string order (`if not best_ch: best_ch, best_sec, best_par = uk_ing_meta[found_id]`), and `database_service.dart:795,803` sorts product ingredients/monographs alphabetically (`ORDER BY i.has_monograph DESC, i.display_name ASC`).",
        "",
        "### Hijack Counts by Ingredient",
        "",
        "| Hijacking Ingredient | Affected Products |",
        "|---|---|",
    ])
    for name, cnt in hijacked_by_ing.most_common(25):
        lines.append(f"| {md_cell(name)} | {cnt:,} |")
    lines.extend([
        "",
        "### Top 40 Affected Combination Products",
        "",
        "| ID | Mkt | Trade Name | Scientific Name | BNF Ch/Sec | Default Monograph | Reason |",
        "|---|---|---|---|---|---|---|",
    ])
    for pop, pid, mkt, tn, sci, ch, sec, hij, dmono, reason in hijacked_items[:40]:
        lines.append(f"| {pid} | {mkt} | {md_cell(tn)} | {md_cell(sci)} | `{ch}/{sec}` | {md_cell(dmono)} | {md_cell(reason)} |")
    lines.append("")

    # Section 2
    lines.extend([
        "## 2. Silent Mid-Sentence Truncation (No Ellipsis, Ending in `.`)",
        "",
        f"Found **{total_trunc:,}** sentences ending with dangling prepositions/phrases plus **{total_colon_lost:,}** headers where colon-separated list items present in raw `dawaa.db` were lost in `dawaa_en.db`.",
        "",
        "| Field | Dangling `.` Endings | Lost After `:` Headers |",
        "|---|---|---|",
    ])
    for f in TEXT_FIELDS:
        if trunc_counts[f] or colon_lost_counts[f]:
            lines.append(f"| `{f}` | {trunc_counts[f]:,} | {colon_lost_counts[f]:,} |")
    lines.extend([
        "",
        "### Worst 40 Safety-Critical Examples",
        "",
        "| ID | Ingredient | Field | Trigger | Current `dawaa_en.db` Sentence | Raw `dawaa.db` Snippet |",
        "|---|---|---|---|---|---|",
    ])
    for _, _, iid, iname, f, trig, s, rsnip in trunc_examples[:40]:
        lines.append(f"| {iid} | {md_cell(iname)} | `{f}` | `{trig}` | {md_cell(s[:160])} | {md_cell(rsnip[:180])} |")
    lines.append("")

    # Section 3
    lines.extend([
        "## 3. Merged Pediatric/Adult Dosing & Dropped Age/Number Ranges",
        "",
        f"- Pediatric dosing lines missing age/weight unit: **{len(ped_no_age):,}**",
        f"- Merged pediatric + adult dosing lines: **{len(ped_adult_fused):,}**",
        f"- Broken numeric/unit ranges: **{len(broken_ranges):,}**",
        "",
        "### Amlodipine Spot Check (`[285] Amlodipine`)",
        "",
        f"- **EN `how_to_take`:**\n\n```\n{monos[285]['fields']['how_to_take']}\n```",
        "",
        f"- **RAW `how_to_take`:**\n\n```\n{raw_monos.get(285, {}).get('how_to_take', '')}\n```",
        "",
        "### Top 40 Examples (Merged / Missing-Age / Broken-Range)",
        "",
        "| Type | ID | Ingredient | Line # | Current `dawaa_en.db` Line | Raw `dawaa.db` Context |",
        "|---|---|---|---|---|---|",
    ])
    combined_dosing = (
        [("PED-NO-AGE", x[1], x[2], x[3], x[4], x[5]) for x in ped_no_age[:15]]
        + [("MERGED-PED-ADULT", x[1], x[2], x[3], x[4], x[5]) for x in ped_adult_fused[:15]]
        + [(f"BROKEN-RANGE:{x[4]}", x[1], x[2], x[3], x[5], x[6]) for x in broken_ranges[:10]]
    )
    for typ, iid, iname, lno, cur_ln, rtxt in combined_dosing[:40]:
        rsnip = rtxt[:180] if rtxt else "(none)"
        lines.append(f"| `{typ}` | {iid} | {md_cell(iname)} | {lno} | {md_cell(cur_ln[:200])} | {md_cell(rsnip)} |")
    lines.append("")

    # Section 4
    lines.extend([
        "## 4. Route / Formulation Mismatch Across All 2,425 Monographs",
        "",
        f"Flagged **{len(route_mismatches):,}** ingredients whose dominant product dosage form conflicts with the route baked into `how_to_take` or `who_can_cannot_take`.",
        "",
        "### Top 50 Highest-Product-Count Mismatches",
        "",
        "| Products | ID | Ingredient | Dominant Form | Form Breakdown | Mismatch | `how_to_take` Snippet |",
        "|---|---|---|---|---|---|---|",
    ])
    for total_p, iid, iname, dom_form, fdict, mtype, hsnip in route_mismatches[:50]:
        lines.append(f"| {total_p} | {iid} | {md_cell(iname)} | `{dom_form}` | `{fdict}` | {md_cell(mtype)} | {md_cell(hsnip)} |")
    lines.append("")

    # Section 5
    lines.extend([
        "## 5. Foreign Drug / Wrong-Label Contamination & Residual Junk",
        "",
        f"Flagged **{len(foreign_hits):,}** single-ingredient monographs prominently mentioning another active drug in `summary`/`what_it_is_for`/`how_to_take` (excluding interaction/allergy/combination sentences).",
        "",
        "### Top 30 Single-Ingredient Foreign Drug Mentions",
        "",
        "| Products | ID | Ingredient | Foreign Drug | Context Snippet |",
        "|---|---|---|---|---|",
    ])
    for pcnt, iid, iname, fd, ctx in foreign_hits[:30]:
        lines.append(f"| {pcnt} | {iid} | {md_cell(iname)} | `{fd}` | {md_cell(ctx)} |")
    lines.extend([
        "",
        "### Non-Clinical Junk Counts Across All 11 Fields",
        "",
        "| Junk Pattern | Field Hits | Sample |",
        "|---|---|---|",
    ])
    for label, cnt in junk_counts.most_common():
        samp = "; ".join(junk_samples[label][:2])
        lines.append(f"| `{label}` | {cnt:,} | {md_cell(samp)} |")
    lines.append("")

    # Section 6
    lines.extend([
        "## 6. High-Alert, NTI, Teratogen & Pediatric-Ban Completeness Matrix",
        "",
        f"Overall: **PASS={matrix_pass}**, **WARN={matrix_warn}**, **FAIL={matrix_fail}**.",
        "",
        "### Pregnancy Contraindications / Teratogens",
        "",
        "| Drug | ID | Status | Evidence / Note |",
        "|---|---|---|---|",
    ])
    for dname, iid, st, ev in teratogen_results:
        lines.append(f"| {dname} | {iid if iid else '-'} | **{st}** | {md_cell(ev)} |")
    lines.extend([
        "",
        "### Pediatric Bans / Severe Age Limits",
        "",
        "| Drug | ID | Status | Evidence / Note |",
        "|---|---|---|---|",
    ])
    for dname, iid, st, ev in ped_results:
        lines.append(f"| {dname} | {iid if iid else '-'} | **{st}** | {md_cell(ev)} |")
    lines.extend([
        "",
        "### Narrow Therapeutic Index (NTI) / High-Alert Dosing Clarity",
        "",
        "| Drug | ID | Status | Evidence / Note |",
        "|---|---|---|---|",
    ])
    for dname, iid, st, ev in nti_results:
        lines.append(f"| {dname} | {iid if iid else '-'} | **{st}** | {md_cell(ev)} |")
    lines.append("")

    # Section 7
    lines.extend([
        "## 7. `Equivalents` & `Alternatives` Clinical Coherence Audit",
        "",
        f"- Tested **{eq_tested}** top-100 EG oral-solid products for `Equivalents`: **{eq_route_mixed}** (`{eq_route_mixed / max(1, eq_tested):.0%}`) list a non-oral product (drops/syrup/injection/topical) *ahead* of matching oral tablets, and **{eq_strength_mismatch}** (`{eq_strength_mismatch / max(1, eq_tested):.0%}`) show a different strength at rank #1.",
        f"- Tested **{alt_tested}** top-100 EG oral-solid products for `Alternatives` (EG subset of `LIMIT 25` mixed query): **{alt_route_mismatch_rank1}** (`{alt_route_mismatch_rank1 / max(1, alt_tested):.0%}`) place a non-oral route at rank #1.",
        "",
        "### Sample `Equivalents` Route Mixing (Oral Tablet Opening Non-Oral First)",
        "",
        "| Opened Oral Product | Non-Oral Equivalent | Route | Rank |",
        "|---|---|---|---|",
    ])
    for tn, eqn, eqr, rk in eq_examples:
        lines.append(f"| {md_cell(tn)} | {md_cell(eqn)} | `{eqr}` | #{rk} |")
    lines.extend([
        "",
        "### Sample `Alternatives` Rank #1 Route Mismatches",
        "",
        "| Opened Oral Product | Paragraph | Rank #1 Alternative | Route | Bucket |",
        "|---|---|---|---|---|",
    ])
    for tn, par, an, ar, ab in alt_examples:
        lines.append(f"| {md_cell(tn)} | `{par}` | {md_cell(an)} | `{ar}` | `{ab}` |")
    lines.append("")

    # Section 8
    lines.extend([
        "## 8. Suspicious Product-to-Ingredient Links & Price/Data Outliers",
        "",
        f"- Products with zero linked ingredients: **{unlinked_prods:,}**",
        f"- EG products with `NULL` BNF chapter: **{eg_null_bnf:,}**",
        f"- Trade-name vs stored `route` conflicts: **{len(form_conflicts):,}**",
        f"- EG prices `< 1 EGP`: **{len(price_low):,}**",
        f"- EG oral solid prices `> 20,000 EGP`: **{len(price_high_oral):,}**",
        f"- Dirty `trade_name` strings: **{len(dirty_names):,}**; dirty `manufacturer` strings: **{len(dirty_mfr):,}**",
        "",
        "### Sample Trade-Name vs Route Conflicts (Top 25)",
        "",
        "| ID | Mkt | Trade Name | Stored Route | Conflict |",
        "|---|---|---|---|---|",
    ])
    for pid, mkt, tn, route, msg in form_conflicts[:25]:
        lines.append(f"| {pid} | {mkt} | {md_cell(tn)} | `{route}` | {msg} |")
    lines.extend([
        "",
        "### EGP Price Outliers (Lowest 10 & Highest 10 Oral Solids)",
        "",
        "| Type | ID | Trade Name | Scientific Name | Price (EGP) |",
        "|---|---|---|---|---|",
    ])
    for price, pid, tn, sci in price_low[:10]:
        lines.append(f"| `< 1 EGP` | {pid} | {md_cell(tn)} | {md_cell(sci)} | {price:.2f} |")
    for price, pid, tn, sci, ch in price_high_oral[:10]:
        lines.append(f"| `> 20k EGP (oral)` | {pid} | {md_cell(tn)} | {md_cell(sci)} | {price:,.2f} |")
    if dirty_names or dirty_mfr:
        lines.extend(["", "### Dirty Strings Sample", ""])
        for pid, mkt, tn in dirty_names[:10]:
            lines.append(f"- `trade_name` `[{pid} {mkt}]`: `{tn}`")
        for pid, mkt, mf in dirty_mfr[:10]:
            lines.append(f"- `manufacturer` `[{pid} {mkt}]`: `{mf}`")
    lines.append("")

    # Section 9
    lines.extend([
        "## 9. Root Cause Code Trace",
        "",
        "Exact lines in the pipeline and Flutter query layer responsible for the defects above:",
        "",
        "### A. Combo-product BNF chapter hijacking — `data_pipeline/scripts/03_build_merged_db.py:372-373`",
        "```python",
        "if not best_ch:",
        "    best_ch, best_sec, best_par = uk_ing_meta[found_id]",
        "```",
        "Takes whichever ingredient appears first in the Egyptian `scientific_name` string (alphabetically sorted in `egyptian_drugs.csv.gz`), so `CAFFEINE+PARACETAMOL` assigns BNF `04/0404` (`ADHD / CNS stimulants`) instead of `10/1004` (`Pain & Anti-Inflammatories`).",
        "",
        "### B. Dropped leading letters & greedy openFDA header stripping — `data_pipeline/scripts/04_fetch_monographs.py:57,66-68,127-133`",
        "```python",
        'text = re.sub(r"^\\s*\\d+(?:\\.\\d+)?\\s+[A-Z][A-Z\\s,&/\\-]{3,50}\\s*", "", text.strip())',
        "...",
        'if last_dot > max_chars * 0.55: return cut[: last_dot + 1].strip()',
        'return cut.rstrip() + "..."',
        "```",
        "1. Line 57's greedy `[A-Z\\s,&/\\-]{3,50}` eats the first capital letter of the first sentence (producing `Ever share`, `Atal`, `Ndividualize`, etc.).",
        "2. Lines 66-68 hard-truncate at `max_chars=1400` with `...`.",
        "3. `pick_best_label` (lines 127-133) scores strictly by field count + `PRESCRIPTION`, with zero route/formulation match, zero single-ingredient check, and zero homeopathic exclusion — explaining `AFREZZA`, topical diclofenac solution, IV-only valproate, `Butalbital` combos, and 28 homeopathic FDA labels.",
        "",
        "### C. Silent `.` truncation & merged pediatric/adult lines — `data_pipeline/scripts/10_format_monographs_and_keywords.py:425,445-446,450-459` & `15_clinical_safety_remediation.py:124,330-342,366-367`",
        "```python",
        '# 10_format_monographs_and_keywords.py:445-446',
        'if s[-1] not in ".!?":',
        '    s += "."',
        '# 10_format_monographs_and_keywords.py:454-457',
        'for sep in ("; ", ", and ", ", or ", ". "):',
        '    idx = cut.rfind(sep)',
        '    if idx > 85: return cut[:idx].rstrip(" ,;:") + "."',
        '# 15_clinical_safety_remediation.py:124',
        'r"\\b\\d+\\.\\d+\\s+[A-Z][A-Za-z0-9\\s/\\-]{2,50}(?=\\s+[A-Z][a-z])"',
        '# 15_clinical_safety_remediation.py:335-340',
        'stem = stem[:last_sp].rstrip(" ,;:-/(")',
        's = stem + "."',
        "```",
        "1. Splitting on `[•▪●]` and appending `.` turns colon-led lists (`indicated for the treatment of:`) into silent incomplete sentences ending in `.`.",
        "2. `STRIP_PATTERNS` line 124 removes inline section labels such as `2.1 Adults` right between `2.2 Pediatric starting dose...` and `The usual initial antihypertensive oral dose...`, fusing pediatric and adult dosing into a single numbered bullet on `Amlodipine`.",
        "3. `remove_trailing_ellipsis` (script 15 lines 335-340) cuts at the last space and appends `.`, producing syntactically valid-looking periods after truncated fragments.",
        "",
        "### D. Alphabetical default monograph & route/strength-blind `Equivalents`/`Alternatives` — `dawaa_app/lib/data/database_service.dart:775,795,803,807-820`",
        "```dart",
        "// Line 775 (_equivalents):",
        "ORDER BY shared.shared_count DESC, $_brandOrder",
        "// Lines 795 & 803 (getProductDetail):",
        "ORDER BY i.has_monograph DESC, i.display_name ASC",
        "// Lines 807-819 (alternatives — mixed EG+UK with LIMIT 25 before market filter!):",
        "WHERE p.bnf_paragraph_code = ? AND p.id <> ?",
        "  AND NOT EXISTS (...)",
        "ORDER BY $_brandOrder LIMIT ?",
        "```",
        "1. Default monograph picks alphabetically first active ingredient (`Brompheniramine` / `Caffeine` / `Chlorpheniramine`) rather than primary clinical active (`Paracetamol`).",
        "2. Neither `_equivalents` nor `alternatives` scores matching dosage form/route or strength.",
        "3. `alternatives` runs `LIMIT 25` across both markets combined before the UI filters to `Egypt (EG)` or `UK`, crowding out valid single-market alternatives.",
        "",
    ])

    OUT_AUDIT.write_text("\n".join(lines), encoding="utf-8")

    # ------------------------------------------------------------------
    # PART B: ~/dawaa/top_drugs_full_review.md (60 drugs + 10 products)
    # ------------------------------------------------------------------
    top_60_names = [
        "Paracetamol", "Amlodipine", "Amoxicillin", "Co-amoxiclav", "Omeprazole",
        "Esomeprazole", "Pantoprazole", "Metformin", "Gliclazide", "Glimepiride",
        "Diclofenac sodium", "Diclofenac potassium", "Ibuprofen", "Ketoprofen", "Naproxen",
        "Celecoxib", "Aspirin", "Metronidazole", "Azithromycin", "Ciprofloxacin",
        "Levofloxacin", "Ceftriaxone", "Cefixime", "Clarithromycin", "Doxycycline",
        "Atorvastatin", "Rosuvastatin", "Bisoprolol", "Atenolol", "Losartan",
        "Valsartan", "Captopril", "Lisinopril", "Ramipril", "Furosemide",
        "Spironolactone", "Clopidogrel", "Warfarin", "Rivaroxaban", "Enoxaparin",
        "Insulin glargine", "Insulin human", "Insulin aspart", "Salbutamol", "Budesonide",
        "Montelukast", "Cetirizine", "Loratadine", "Fexofenadine", "Prednisolone",
        "Dexamethasone", "Levothyroxine", "Pregabalin", "Gabapentin", "Sodium valproate",
        "Carbamazepine", "Methotrexate", "Digoxin", "Tramadol", "Colchicine",
    ]

    p_lines = [
        "# Dawaa v1.0.2+3 Top 60 Drugs & 10 Representative Products — Full Monograph Dump",
        "",
        "Complete, untruncated `dawaa_en.db` records generated by `data_pipeline/scripts/17_deep_clinical_audit.py` (read-only).",
        "",
        "## Part 1: 60 Clinically Important / High-Frequency Drugs",
        "",
    ]

    for idx, qname in enumerate(top_60_names, 1):
        iid = find_ing_id(qname)
        if iid is None:
            p_lines.extend([f"### {idx}. {qname}", "", "*Not found in `ingredients`.*", ""])
            continue
        info = ings[iid]
        ch_label = f"{info['ch']} — {chapters.get(info['ch'], '')}" if info["ch"] else "(none)"
        sec_label = f"{info['sec']} — {sections.get(info['sec'], '')}" if info["sec"] else "(none)"
        p_lines.extend([
            f"### {idx}. {info['name']} (ID `{iid}`)",
            "",
            f"- **Query:** `{qname}`",
            f"- **BNF Chapter:** `{ch_label}`",
            f"- **BNF Section:** `{sec_label}` (`paragraph={info['par']}`)",
            f"- **Product Counts:** EG={info['eg_cnt']}, UK={info['uk_cnt']}",
        ])
        if iid not in monos:
            p_lines.extend(["- **Monograph:** *(none)*", ""])
            continue
        mo = monos[iid]
        p_lines.append(f"- **Source:** `{mo['source']}` (last reviewed: `{mo['last_reviewed'] or 'n/a'}`)")
        p_lines.append(f"- **Stored Keywords:** `{mo['keywords_json']}`")
        p_lines.append("")
        for f in PART_B_FIELDS:
            val = mo["fields"][f]
            p_lines.append(f"**`{f}`:**")
            if val:
                p_lines.append("")
                p_lines.append(val)
            else:
                p_lines.append("*(empty)*")
            p_lines.append("")

    # 10 representative EG / combo products
    rep_queries = [
        ("CETAL 500 MG", "CETAL 500 MG%"),
        ("PANADOL COLD & FLU", "PANADOL COLD & FLU%"),
        ("PANADOL EXTRA", "PANADOL EXTRA%"),
        ("AUGMENTIN 1GM", "AUGMENTIN 1%GM%"),
        ("AMLODIPINE 10MG", "%AMLODIPINE 10%MG%"),
        ("CONGESTAL", "CONGESTAL %"),
        ("VOLTAREN", "VOLTAREN %"),
        ("FLAGYL", "FLAGYL %"),
        ("AMOXIL", "AMOXIL %"),
        ("NEFOPAM", "NEFOPAM %"),
    ]

    p_lines.extend([
        "---",
        "",
        "## Part 2: 10 Representative Combination & Egyptian Products",
        "",
    ])

    for idx, (label, pat) in enumerate(rep_queries, 1):
        # Prefer EG match by popularity
        row = cur.execute(
            """
            SELECT id FROM products
            WHERE market = 'EG' AND UPPER(trade_name) LIKE ?
            ORDER BY popularity_score DESC, id ASC LIMIT 1
            """,
            (pat,),
        ).fetchone()
        if not row:
            row = cur.execute(
                """
                SELECT id FROM products
                WHERE UPPER(trade_name) LIKE ?
                ORDER BY popularity_score DESC, id ASC LIMIT 1
                """,
                (pat,),
            ).fetchone()
        if not row:
            p_lines.extend([f"### {idx}. {label}", "", "*No matching product found.*", ""])
            continue
        detail = fetch_app_product_detail(cur, row[0])
        prod, p_ings, eqs_eg, eqs_uk, alts = detail
        pid, mkt, tn, sci, mfr, dcls, route, price, ch, sec, par, ch_n, sec_n, par_n, pop = prod
        primary_mono = next((x for x in p_ings if x[2]), None)
        p_lines.extend([
            f"### {idx}. {label} — `{tn}` (ID `{pid}`, `{mkt}`)",
            "",
            f"- **Scientific Name:** `{sci}`",
            f"- **Manufacturer:** `{mfr}` | **Route:** `{route}` | **Price (EGP):** `{price}` | **Popularity:** `{pop}`",
            f"- **Drug Class:** `{dcls}`",
            f"- **BNF Chapter/Section/Paragraph:** `{ch}` ({ch_n}) / `{sec}` ({sec_n}) / `{par}` ({par_n})",
            f"- **Linked Ingredients (App Order `has_monograph DESC, display_name ASC`):** "
            + ", ".join(f"`[{x[0]}] {x[1]}` (mono={x[2]}, ch={x[3]}/{x[4]})" for x in p_ings),
            f"- **Default Displayed Monograph:** "
            + (f"`[{primary_mono[0]}] {primary_mono[1]}`" if primary_mono else "*(none)*"),
            "",
            "**Top 5 Equivalents (EG):**",
        ])
        if eqs_eg:
            for e in eqs_eg[:5]:
                p_lines.append(f"- `[{e[0]}]` **{e[2]}** — `{e[3]}` | `{e[4]}` | `{e[5]}` EGP (shared={e[6]})")
        else:
            p_lines.append("- *(none)*")
        p_lines.append("")
        p_lines.append("**Top 5 Equivalents (UK):**")
        if eqs_uk:
            for e in eqs_uk[:5]:
                p_lines.append(f"- `[{e[0]}]` **{e[2]}** — `{e[3]}` | `{e[4]}` (shared={e[6]})")
        else:
            p_lines.append("- *(none)*")
        p_lines.append("")
        p_lines.append("**Top 5 Alternatives (app SQL `LIMIT 25` mixed EG+UK):**")
        if alts:
            for a in alts[:5]:
                p_lines.append(f"- `[{a[0]} {a[1]}]` **{a[2]}** — `{a[3]}` | `{a[4]}` | `{a[5]}` EGP")
        else:
            p_lines.append("- *(none)*")
        p_lines.append("")

    OUT_TOP60.write_text("\n".join(p_lines), encoding="utf-8")

    en.close()
    raw.close()

    print(f"Wrote {OUT_AUDIT} ({OUT_AUDIT.stat().st_size:,} bytes)")
    print(f"Wrote {OUT_TOP60} ({OUT_TOP60.stat().st_size:,} bytes)")
    for k, v in summary_rows:
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
