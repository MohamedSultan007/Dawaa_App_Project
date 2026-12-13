import os, re, sqlite3

SRC_DB = "output/dawaa.db"
OUT_DB = "output/dawaa_en.db"

AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")

UK_FOOD_SECTIONS = {"0904", "0913"}
UK_FOOD_RE = re.compile(
    r"\b(gluten free|milkshake|tube feed|kcal/ml|kcal/g|food replacer|dessert style|"
    r"powder thickener|enteral|low protein|ready to serve|rts\b|smoothie|biscuit|bread|"
    r"flour|pasta|cracker|juice style|soup|pudding|yogurt|infant formula|ster larvae|"
    r"protein equivalent|amino acid sup|thickener|sip feed|oral nutritional)\b",
    re.IGNORECASE,
)

ROUTE_LABELS = {
    "ORAL.SOLID": "Oral (Tablets / Capsules)",
    "ORAL.LIQUID": "Oral (Syrup / Suspension)",
    "ORAL": "Oral",
    "TOPICAL": "Topical",
    "INJECTION": "Injection",
    "EYE": "Ophthalmic (Eye)",
    "OPHTHALMIC": "Ophthalmic (Eye)",
    "EAR": "Otic (Ear)",
    "NASAL": "Nasal",
    "INHALATION": "Inhalation",
    "RECTAL": "Rectal",
    "VAGINAL": "Vaginal",
    "MOUTH": "Oral / Dental",
    "DENTAL": "Oral / Dental",
    "EFF": "Effervescent",
    "SPRAY": "Spray",
    "SOAP": "Medicated Soap",
    "OTHERS": "Other",
    "UNKNOWN": "Other",
}

COSMETIC_OTC_RE = re.compile(
    r"\b(skin care|hair care|sun\s?screen|sun\s?block|cosmetic|shampoo|conditioner|"
    r"body care|whitening|moisturiz|cleanser|face wash|anti-aging|anti aging|"
    r"deodorant|perfume|baby care|diaper|lip balm|makeup|nail care|soap|shower gel|"
    r"tooth\s?paste|personal care|massage|lubricant|intimate wash|feminine wash)\b",
    re.IGNORECASE,
)

CLINICAL_CLASS_RULES = [
    ("01", re.compile(r"\b(gastro|stomach|antacid|ulcer|reflux|ppi|antispasmodic|colic|ibs|laxative|constipation|diarrh|antiemetic|nausea|vomit|hepato|liver|bile|digestive|enzyme|probiotic|haemorrhoid|hemorrhoid|piles|carminative|flatulence)\b", re.I)),
    ("02", re.compile(r"\b(cardio|hypertens|blood pressure|angina|arrhythm|beta blocker|calcium channel|ace inhibitor|diuretic|statin|lipid|cholesterol|anticoagulant|antiplatelet|thrombo|vasodilator|venotonic|varicose|circulat|haemostatic|hemostatic)\b", re.I)),
    ("03", re.compile(r"\b(respirat|asthma|broncho|cough|expectorant|mucolytic|cold|flu|decongestant|antihistamin|allerg|rhinitis|sinus|copd)\b", re.I)),
    ("04", re.compile(r"\b(cns|neuro|psych|depress|anxiety|sedative|hypnotic|insomnia|epilep|seizure|migraine|vertigo|parkinson|alzheimer|dementia|nootropic|cerebral|adhd|analgesic|pain|antipyretic|fever)\b", re.I)),
    ("05", re.compile(r"\b(antibiotic|antibacterial|penicillin|cephalosporin|macrolide|quinolone|antifungal|antiviral|antiparasitic|anthelmintic|amoebicid|antiprotozoal|antimalarial|infection|anti-infective)\b", re.I)),
    ("06", re.compile(r"\b(endocrin|diabet|insulin|hypoglyc|thyroid|corticosteroid|steroid|hormone|growth hormone|pituitary|osteoporosis)\b", re.I)),
    ("07", re.compile(r"\b(gynaec|gynec|obstet|vaginal|contracept|fertility|menstru|urolog|urinary|prostate|bph|erectile|bladder|renal stone|kidney stone|uti)\b", re.I)),
    ("08", re.compile(r"\b(oncolog|cancer|antineoplastic|chemotherap|immunosuppress|cytotoxic|monoclonal)\b", re.I)),
    ("09", re.compile(r"\b(vitamin|multivitamin|mineral|calcium|iron|anaemia|anemia|folic|zinc|magnesium|potassium|electrolyte|rehydration|fluid|nutrition|tonic|appetite|omega|amino acid|haematinic|hematinic)\b", re.I)),
    ("10", re.compile(r"\b(musculo|joint|arthrit|rheumat|nsaid|anti-inflammatory|antiinflammatory|muscle relaxant|gout|bone|cartilage|chondro|topical analgesic|rubefacient)\b", re.I)),
    ("11", re.compile(r"\b(ophthalm|eye|ocular|glaucoma|tear|conjunctiv)\b", re.I)),
    ("12", re.compile(r"\b(otic|ear|nasal|nose|throat|lozenge|mouthwash|oral ulcer|dental|gingiv|oropharyn)\b", re.I)),
    ("13", re.compile(r"\b(dermat|eczema|psoriasis|acne|scabies|lice|antiseptic|wound|burn|scar|wart|corn|topical antibiotic|topical antifungal|topical steroid)\b", re.I)),
    ("14", re.compile(r"\b(vaccine|immunoglobulin|serum|toxoid|antitoxin)\b", re.I)),
    ("15", re.compile(r"\b(anaesth|anesth|local anesthetic)\b", re.I)),
]


def strip_arabic(val):
    if val is None:
        return None
    s = AR_RE.sub(" ", str(val))
    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    return s or None


def clean_route(val):
    if not val:
        return "Other"
    return ROUTE_LABELS.get(val.strip().upper(), strip_arabic(val) or "Other")


def normalize_class_title(dc):
    s = strip_arabic(dc)
    if not s:
        return "General Pharmacy Products"
    s = re.sub(r"\s+", " ", s).strip(" -/,.")
    return s.title() if s.isupper() else s


def assign_eg_category(dclass_en, route_en):
    dc = (dclass_en or "").strip()
    rt = (route_en or "").strip().upper()

    if dc and COSMETIC_OTC_RE.search(dc):
        low = dc.lower()
        if "hair" in low or "shampoo" in low:
            return ("16", "1601", "Dermocosmetics & Personal Care", "160101", "Hair & Scalp Care")
        if "sun" in low:
            return ("16", "1601", "Dermocosmetics & Personal Care", "160102", "Sun Protection & Sunscreens")
        if "skin" in low or "moistur" in low or "clean" in low or "whiten" in low or "anti" in low:
            return ("16", "1601", "Dermocosmetics & Personal Care", "160103", "Skin Care & Cleansers")
        if "baby" in low or "diaper" in low:
            return ("16", "1601", "Dermocosmetics & Personal Care", "160104", "Baby & Infant Care")
        return ("16", "1601", "Dermocosmetics & Personal Care", "160105", "General Cosmetics & Hygiene")

    if dc:
        for ch, pat in CLINICAL_CLASS_RULES:
            if pat.search(dc):
                p_name = normalize_class_title(dc)[:65]
                slug = re.sub(r"[^a-z0-9]+", "_", p_name.lower()).strip("_")[:24]
                return (
                    ch,
                    f"{ch}99",
                    "Additional Egyptian Clinical Products",
                    f"{ch}99_{slug}",
                    p_name,
                )

    if rt == "EYE":
        return ("11", "1199", "Additional Egyptian Clinical Products", "1199_eye", "Ophthalmic Preparations")
    if rt in ("EAR", "MOUTH"):
        return ("12", "1299", "Additional Egyptian Clinical Products", "1299_ent", "Ear, Nose & Oral Preparations")
    if rt == "VAGINAL":
        return ("07", "0799", "Additional Egyptian Clinical Products", "0799_vaginal", "Gynaecological Preparations")

    if dc and any(k in dc.lower() for k in ("herb", "natural", "extract", "oil", "tea", "supplement", "slimming", "weight")):
        return ("16", "1602", "Herbal, Supplements & General OTC", "160201", "Herbal & Dietary Supplements")
    if dc:
        p_name = normalize_class_title(dc)[:65]
        slug = re.sub(r"[^a-z0-9]+", "_", p_name.lower()).strip("_")[:24]
        return ("16", "1602", "Herbal, Supplements & General OTC", f"1602_{slug}", p_name)
    return ("16", "1602", "Herbal, Supplements & General OTC", "160299", "General OTC & Pharmacy Items")


if os.path.exists(OUT_DB):
    os.remove(OUT_DB)

src = sqlite3.connect(SRC_DB)
dst = sqlite3.connect(OUT_DB)
dst.execute("PRAGMA journal_mode=OFF;")
dst.execute("PRAGMA synchronous=OFF;")

dst.executescript("""
CREATE TABLE bnf_chapters (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    eg_count INTEGER NOT NULL DEFAULT 0,
    uk_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE bnf_sections (
    code TEXT PRIMARY KEY,
    chapter_code TEXT NOT NULL,
    name TEXT NOT NULL,
    eg_count INTEGER NOT NULL DEFAULT 0,
    uk_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE bnf_paragraphs (
    code TEXT PRIMARY KEY,
    section_code TEXT NOT NULL,
    chapter_code TEXT NOT NULL,
    name TEXT NOT NULL,
    eg_count INTEGER NOT NULL DEFAULT 0,
    uk_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE ingredients (
    id INTEGER PRIMARY KEY,
    canonical_name TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    base_key TEXT NOT NULL,
    bnf_substance_code TEXT,
    bnf_chapter_code TEXT,
    bnf_section_code TEXT,
    bnf_paragraph_code TEXT,
    source_markets TEXT NOT NULL,
    drug_class TEXT,
    has_monograph INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE monographs (
    ingredient_id INTEGER PRIMARY KEY,
    summary TEXT,
    what_it_is_for TEXT,
    how_to_take TEXT,
    missed_dose TEXT,
    overdose TEXT,
    common_side_effects TEXT,
    serious_side_effects TEXT,
    who_can_cannot_take TEXT,
    pregnancy_breastfeeding TEXT,
    interactions TEXT,
    food_alcohol TEXT,
    source TEXT,
    last_reviewed TEXT
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    market TEXT NOT NULL CHECK(market IN ('EG', 'UK')),
    trade_name TEXT NOT NULL,
    scientific_name TEXT,
    manufacturer TEXT,
    drug_class TEXT,
    route TEXT,
    price_egp REAL,
    bnf_chapter_code TEXT NOT NULL,
    bnf_section_code TEXT NOT NULL,
    bnf_paragraph_code TEXT NOT NULL,
    bnf_presentation_code TEXT
);

CREATE TABLE product_ingredients (
    product_id INTEGER NOT NULL,
    ingredient_id INTEGER NOT NULL,
    PRIMARY KEY (product_id, ingredient_id)
);
""")

chapters = {}
for c, n in src.execute("SELECT code, name_en FROM bnf_chapters ORDER BY code"):
    chapters[c] = strip_arabic(n)
chapters["16"] = "Dermocosmetics, OTC & General Pharmacy"

sections = {}
for c, ch, n in src.execute("SELECT code, chapter_code, name_en FROM bnf_sections ORDER BY code"):
    if c in UK_FOOD_SECTIONS:
        continue
    sections[c] = (ch, strip_arabic(n))

paragraphs = {}
for c, sec, ch, n in src.execute("SELECT code, section_code, chapter_code, name_en FROM bnf_paragraphs ORDER BY code"):
    if sec in UK_FOOD_SECTIONS:
        continue
    paragraphs[c] = (sec, ch, strip_arabic(n))

kept_product_ids = set()
removed_uk_food = 0
eg_mapped_clinical = 0
eg_mapped_ch16 = 0
prod_batch = []

for r in src.execute("""
    SELECT id, market, trade_name_en, scientific_name_en, manufacturer_en,
           drug_class_en, route_en, price_egp,
           bnf_chapter_code, bnf_section_code, bnf_paragraph_code, bnf_presentation_code
    FROM products
"""):
    pid, mkt, tn, sci, mfr, dclass, route, price, ch, sec, par, pres = r
    tn_clean = strip_arabic(tn) or "Unnamed Product"
    sci_clean = strip_arabic(sci)

    if mkt == "UK":
        if (sec in UK_FOOD_SECTIONS) or (
            ch == "09" and (UK_FOOD_RE.search(tn_clean) or UK_FOOD_RE.search(sci_clean or ""))
        ):
            removed_uk_food += 1
            continue
        ch = ch or "16"
        if not sec or sec not in sections:
            sec = f"{ch}98"
            sections[sec] = (ch, "Other BNF Preparations")
        if not par or par not in paragraphs:
            par = f"{sec}00"
            paragraphs[par] = (sec, ch, "General Preparations")
    else:
        if not ch or not sec or not par or sec in UK_FOOD_SECTIONS or sec not in sections or par not in paragraphs:
            ch, sec, sec_name, par, par_name = assign_eg_category(dclass, route)
            if sec not in sections:
                sections[sec] = (ch, sec_name)
            if par not in paragraphs:
                paragraphs[par] = (sec, ch, par_name)
            if ch == "16":
                eg_mapped_ch16 += 1
            else:
                eg_mapped_clinical += 1

    kept_product_ids.add(pid)
    prod_batch.append((
        pid, mkt, tn_clean, sci_clean, strip_arabic(mfr),
        strip_arabic(dclass), clean_route(route), price, ch, sec, par, pres,
    ))

dst.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", prod_batch)

kept_ing_ids = set()
pi_batch = []
for pid, iid in src.execute("SELECT product_id, ingredient_id FROM product_ingredients"):
    if pid in kept_product_ids:
        kept_ing_ids.add(iid)
        pi_batch.append((pid, iid))
dst.executemany("INSERT INTO product_ingredients VALUES (?, ?)", pi_batch)

mono_ids = set()
mono_batch = []
for r in src.execute("""
    SELECT ingredient_id, summary, what_it_is_for, how_to_take, missed_dose, overdose,
           common_side_effects, serious_side_effects, who_can_cannot_take,
           pregnancy_breastfeeding, interactions, food_alcohol, monograph_source, last_reviewed
    FROM ingredient_monographs
    WHERE lang = 'en'
"""):
    if r[0] in kept_ing_ids:
        mono_ids.add(r[0])
        mono_batch.append((r[0],) + tuple(strip_arabic(x) for x in r[1:]))
dst.executemany("INSERT INTO monographs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", mono_batch)

ing_batch = []
for r in src.execute("""
    SELECT id, canonical_name, display_name_en, base_key, bnf_substance_code,
           bnf_chapter_code, bnf_section_code, bnf_paragraph_code,
           source_markets, drug_class_en
    FROM ingredients
"""):
    if r[0] not in kept_ing_ids:
        continue
    iid, canon, disp, base, subc, ch, sec, par, mkts, dc = r
    if sec in UK_FOOD_SECTIONS:
        ch = sec = par = None
    ing_batch.append((
        iid, strip_arabic(canon), strip_arabic(disp), strip_arabic(base),
        subc, ch, sec, par, mkts, strip_arabic(dc), 1 if iid in mono_ids else 0,
    ))
dst.executemany("INSERT INTO ingredients VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", ing_batch)

def count_by(col):
    out = {}
    for code, mkt, cnt in dst.execute(f"SELECT {col}, market, COUNT(*) FROM products GROUP BY {col}, market"):
        out.setdefault(code, {"EG": 0, "UK": 0})[mkt] = cnt
    return out

ch_cnt = count_by("bnf_chapter_code")
sec_cnt = count_by("bnf_section_code")
par_cnt = count_by("bnf_paragraph_code")

dst.executemany(
    "INSERT INTO bnf_chapters VALUES (?, ?, ?, ?)",
    [(c, name, ch_cnt[c]["EG"], ch_cnt[c]["UK"]) for c, name in sorted(chapters.items()) if c in ch_cnt],
)
dst.executemany(
    "INSERT INTO bnf_sections VALUES (?, ?, ?, ?, ?)",
    [(c, ch, name, sec_cnt[c]["EG"], sec_cnt[c]["UK"]) for c, (ch, name) in sorted(sections.items()) if c in sec_cnt],
)
dst.executemany(
    "INSERT INTO bnf_paragraphs VALUES (?, ?, ?, ?, ?, ?)",
    [(c, sec, ch, name, par_cnt[c]["EG"], par_cnt[c]["UK"]) for c, (sec, ch, name) in sorted(paragraphs.items()) if c in par_cnt],
)

dst.executescript("""
CREATE INDEX idx_sec_ch ON bnf_sections(chapter_code);
CREATE INDEX idx_par_sec ON bnf_paragraphs(section_code);
CREATE INDEX idx_ing_base ON ingredients(base_key);
CREATE INDEX idx_ing_ch ON ingredients(bnf_chapter_code);
CREATE INDEX idx_ing_sec ON ingredients(bnf_section_code);
CREATE INDEX idx_ing_par ON ingredients(bnf_paragraph_code);
CREATE INDEX idx_prod_market ON products(market);
CREATE INDEX idx_prod_ch ON products(bnf_chapter_code);
CREATE INDEX idx_prod_sec ON products(bnf_section_code);
CREATE INDEX idx_prod_par ON products(bnf_paragraph_code);
CREATE INDEX idx_pi_ing ON product_ingredients(ingredient_id);
CREATE INDEX idx_pi_prod ON product_ingredients(product_id);

CREATE VIRTUAL TABLE products_fts USING fts5(
    trade_name, scientific_name, drug_class,
    content='products', content_rowid='id',
    tokenize='unicode61'
);
INSERT INTO products_fts(products_fts) VALUES('rebuild');

CREATE VIRTUAL TABLE ingredients_fts USING fts5(
    display_name, canonical_name, drug_class,
    content='ingredients', content_rowid='id',
    tokenize='unicode61'
);
INSERT INTO ingredients_fts(ingredients_fts) VALUES('rebuild');
""")

dst.commit()
dst.execute("ANALYZE;")
dst.execute("VACUUM;")

arabic_hits = 0
for tbl, cols in [
    ("bnf_chapters", ["name"]),
    ("bnf_sections", ["name"]),
    ("bnf_paragraphs", ["name"]),
    ("ingredients", ["canonical_name", "display_name", "drug_class"]),
    ("products", ["trade_name", "scientific_name", "manufacturer", "drug_class", "route"]),
    ("monographs", ["summary", "what_it_is_for", "how_to_take", "common_side_effects", "interactions"]),
]:
    for row in dst.execute(f"SELECT {', '.join(cols)} FROM {tbl}"):
        for val in row:
            if val and AR_RE.search(val):
                arabic_hits += 1

eg_tot = dst.execute("SELECT COUNT(*) FROM products WHERE market='EG'").fetchone()[0]
uk_tot = dst.execute("SELECT COUNT(*) FROM products WHERE market='UK'").fetchone()[0]
eg_cov = dst.execute("""
    SELECT COUNT(DISTINCT p.id) FROM products p
    JOIN product_ingredients pi ON pi.product_id = p.id
    JOIN monographs m ON m.ingredient_id = pi.ingredient_id
    WHERE p.market = 'EG'
""").fetchone()[0]
uk_cov = dst.execute("""
    SELECT COUNT(DISTINCT p.id) FROM products p
    JOIN product_ingredients pi ON pi.product_id = p.id
    JOIN monographs m ON m.ingredient_id = pi.ingredient_id
    WHERE p.market = 'UK'
""").fetchone()[0]
eg_clin_tot = dst.execute("SELECT COUNT(*) FROM products WHERE market='EG' AND bnf_chapter_code != '16'").fetchone()[0]
eg_clin_cov = dst.execute("""
    SELECT COUNT(DISTINCT p.id) FROM products p
    JOIN product_ingredients pi ON pi.product_id = p.id
    JOIN monographs m ON m.ingredient_id = pi.ingredient_id
    WHERE p.market = 'EG' AND p.bnf_chapter_code != '16'
""").fetchone()[0]

n_ing = dst.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
n_mono = dst.execute("SELECT COUNT(*) FROM monographs").fetchone()[0]
size_mb = os.path.getsize(OUT_DB) / (1024 * 1024)

print(f"=== FINAL CLEAN ENGLISH DATABASE: {OUT_DB} ({size_mb:.2f} MB) ===")
print(f"Removed UK non-drug food/milkshake clutter: {removed_uk_food:,} products")
print(f"Categorized remaining EG products -> Clinical Ch 01-15: +{eg_mapped_clinical:,} | Ch 16 OTC/Dermocosmetics: {eg_mapped_ch16:,}")
print(f"Total Products: {eg_tot + uk_tot:,} ({eg_tot:,} EG + {uk_tot:,} UK) | Uncategorized: 0")
print(f"Active Ingredients: {n_ing:,} | Clinical Monographs: {n_mono:,}")
print(f"Monograph Coverage (UK clinical): {uk_cov:,}/{uk_tot:,} ({uk_cov*100/max(1,uk_tot):.1f}%)")
print(f"Monograph Coverage (EG clinical Ch 01-15): {eg_clin_cov:,}/{eg_clin_tot:,} ({eg_clin_cov*100/max(1,eg_clin_tot):.1f}%)")
print(f"Monograph Coverage (All EG incl. cosmetics): {eg_cov:,}/{eg_tot:,} ({eg_cov*100/max(1,eg_tot):.1f}%)")
print(f"Arabic characters check: {arabic_hits} hits")

print("\n--- Final Chapters Summary (01-16) ---")
for r in dst.execute("SELECT code, name, eg_count, uk_count FROM bnf_chapters ORDER BY code"):
    print(f"  {r[0]} | {r[1]:44s} | EG: {r[2]:5,} | UK: {r[3]:5,}")

src.close()
dst.close()
