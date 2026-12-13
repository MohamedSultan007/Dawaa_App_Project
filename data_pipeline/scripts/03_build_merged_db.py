import csv, gzip, os, re, sqlite3
from collections import defaultdict

EG_PATH = "raw/egyptian_drugs.csv.gz"
UK_PATH = "raw/nhsbsa_bnf_current.csv"
DB_PATH = "output/dawaa.db"

CHAPTER_AR = {
    "01": "الجهاز الهضمي والمعدة",
    "02": "القلب والأوعية الدموية والضغط",
    "03": "الجهاز التنفسي",
    "04": "الجهاز العصبي المركزي",
    "05": "العدوى والمضادات الحيوية",
    "06": "الغدد الصماء والسكري",
    "07": "النساء والتوليد والمسالك البولية",
    "08": "الأورام ومثبطات المناعة",
    "09": "التغذية والفيتامينات والدم",
    "10": "العظام والمفاصل والعضلات",
    "11": "العيون",
    "12": "الأنف والأذن والحنجرة",
    "13": "الجلدية",
    "14": "اللقاحات والأمصال والمناعة",
    "15": "التخدير",
}

ROUTE_AR = {
    "ORAL.SOLID": "أقراص / كبسولات (فموي)",
    "ORAL.LIQUID": "شراب / معلق (فموي)",
    "ORAL": "عن طريق الفم",
    "TOPICAL": "موضعي (كريم / مرهم / جل)",
    "INJECTION": "حقن",
    "EYE": "قطرة / مرهم للعين",
    "OPHTHALMIC": "للعين",
    "EAR": "قطرة للأذن",
    "NASAL": "بخاخ / قطرة للأنف",
    "INHALATION": "استنشاق / بخاخ للصدر",
    "RECTAL": "لبوس / شرجي",
    "VAGINAL": "مهبلي",
    "DENTAL": "للفم والأسنان",
    "OTHERS": "أخرى",
}

SPELLING_MAP = {
    "acetaminophen": "paracetamol",
    "albuterol": "salbutamol",
    "cholecalciferol": "colecalciferol",
    "chlorpheniramine": "chlorphenamine",
    "cephalexin": "cefalexin",
    "cephradine": "cefradine",
    "epinephrine": "adrenaline",
    "norepinephrine": "noradrenaline",
    "cyclosporine": "ciclosporin",
    "cyclosporin": "ciclosporin",
    "estrogen": "oestrogen",
    "estradiol": "oestradiol",
    "glyburide": "glibenclamide",
    "rifampin": "rifampicin",
    "meperidine": "pethidine",
    "lignocaine": "lidocaine",
    "frusemide": "furosemide",
    "amoxycillin": "amoxicillin",
    "aluminum": "aluminium",
    "sulfate": "sulphate",
    "clavulanate": "clavulanic acid",
    "potassium clavulanate": "clavulanic acid",
    "amphotericin": "amphotericin b",
    "vitamin d3": "colecalciferol",
    "vitamin d2": "ergocalciferol",
    "vitamin c": "ascorbic acid",
    "vitamin b1": "thiamine",
    "vitamin b6": "pyridoxine",
    "vitamin b12": "cyanocobalamin",
    "vitamin b9": "folic acid",
    "vitamin a": "retinol",
    "vitamin e": "tocopherol",
    "vitamin k": "phytomenadione",
    "hyoscine n butylbromide": "hyoscine butylbromide",
    "valproate sodium": "sodium valproate",
    "amoxicillin+clavulanic acid": "co-amoxiclav",
    "sulfamethoxazole+trimethoprim": "co-trimoxazole",
    "sulphamethoxazole+trimethoprim": "co-trimoxazole",
    "codeine+paracetamol": "co-codamol",
    "benserazide+levodopa": "co-beneldopa",
    "carbidopa+levodopa": "co-careldopa",
}

SALTS = {
    "sodium", "potassium", "calcium", "magnesium", "zinc", "aluminium", "aluminum",
    "hydrochloride", "hcl", "dihydrochloride", "maleate", "besilate", "besylate",
    "tartrate", "bitartrate", "citrate", "sulfate", "sulphate", "phosphate",
    "acetate", "mesylate", "mesilate", "fumarate", "succinate", "dipropionate",
    "valerate", "butyrate", "monohydrate", "dihydrate", "trihydrate", "anhydrous",
    "disodium", "hemihydrate", "nitrate", "bromide", "chloride", "gluconate",
    "lactate", "stearate", "palmitate", "tosilate", "tosylate", "oxalate",
    "pamoate", "propionate", "benzoate", "salicylate", "carbonate", "bicarbonate",
    "oxide", "hydroxide", "trometamol", "meglumine", "diethanolamine", "furoate",
    "acetonide", "axetil", "proxetil", "cilexetil", "medoxomil", "erbumine",
    "arginine", "lysine", "hyclate", "mononitrate", "dinitrate", "embonate",
    "decanoate", "enanthate", "cypionate", "undecanoate", "pivalate", "pivoxil",
    "alafenamide", "disoproxil", "estolate", "ethylsuccinate", "lactobionate",
    "olamine", "tannate", "theoclate", "xinafoate", "camsilate", "esylate",
    "isethionate", "napadisilate", "napsilate", "saccharate", "subsalicylate",
}

def clean_token(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s\-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return SPELLING_MAP.get(s, s)

def strip_salts(s: str) -> str:
    tokens = [t for t in re.split(r"[\s\-]+", s) if t and t not in SALTS]
    res = " ".join(tokens).strip()
    return SPELLING_MAP.get(res, res) if res else s

def parse_egypt_ingredients(raw: str):
    if not raw or not raw.strip():
        return []
    parts = [p.strip() for p in re.split(r"\s*[+/;&]\s*", raw) if p.strip()]
    results = []
    norm_parts = []
    for p in parts:
        parens = re.findall(r"\(([^)]+)\)", p)
        main = re.sub(r"\([^)]*\)", " ", p).strip()
        main_clean = re.sub(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|gm|ml|iu|%|w/w|w/v)\b", "", main, flags=re.I).strip()
        cands = []
        for item in [main_clean] + parens:
            c = clean_token(item)
            if c and len(c) >= 2:
                cands.append(c)
                b = strip_salts(c)
                if b and b != c:
                    cands.append(b)
        if cands:
            norm_parts.append(strip_salts(cands[0]))
            results.append((main_clean.title() if main_clean else p.title(), list(dict.fromkeys(cands))))
    combo_key = "+".join(sorted(set(norm_parts)))
    if combo_key in SPELLING_MAP:
        bnf_combo = SPELLING_MAP[combo_key]
        results.insert(0, (bnf_combo.title(), [bnf_combo]))
    return results

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA journal_mode=OFF;")
conn.execute("PRAGMA synchronous=OFF;")

conn.executescript("""
CREATE TABLE bnf_chapters (
    code TEXT PRIMARY KEY,
    name_en TEXT NOT NULL,
    name_ar TEXT NOT NULL
);

CREATE TABLE bnf_sections (
    code TEXT PRIMARY KEY,
    chapter_code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT
);

CREATE TABLE bnf_paragraphs (
    code TEXT PRIMARY KEY,
    section_code TEXT NOT NULL,
    chapter_code TEXT NOT NULL,
    name_en TEXT NOT NULL,
    name_ar TEXT
);

CREATE TABLE ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_name TEXT NOT NULL UNIQUE,
    display_name_en TEXT NOT NULL,
    display_name_ar TEXT,
    base_key TEXT NOT NULL,
    bnf_substance_code TEXT,
    bnf_chapter_code TEXT,
    bnf_section_code TEXT,
    bnf_paragraph_code TEXT,
    source_markets TEXT NOT NULL,
    drug_class_en TEXT,
    drug_class_ar TEXT
);

-- Separate bilingual monographs table: one row for 'en', one row for 'ar' per ingredient
CREATE TABLE ingredient_monographs (
    ingredient_id INTEGER NOT NULL,
    lang TEXT NOT NULL CHECK(lang IN ('en', 'ar')),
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
    monograph_source TEXT,
    last_reviewed TEXT,
    PRIMARY KEY (ingredient_id, lang)
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market TEXT NOT NULL CHECK(market IN ('EG', 'UK')),
    trade_name_en TEXT NOT NULL,
    trade_name_ar TEXT,
    scientific_name_en TEXT,
    scientific_name_ar TEXT,
    manufacturer_en TEXT,
    manufacturer_ar TEXT,
    drug_class_en TEXT,
    drug_class_ar TEXT,
    route_en TEXT,
    route_ar TEXT,
    price_egp REAL,
    bnf_chapter_code TEXT,
    bnf_section_code TEXT,
    bnf_paragraph_code TEXT,
    bnf_presentation_code TEXT
);

CREATE TABLE product_ingredients (
    product_id INTEGER NOT NULL,
    ingredient_id INTEGER NOT NULL,
    PRIMARY KEY (product_id, ingredient_id)
);

CREATE INDEX idx_ing_base ON ingredients(base_key);
CREATE INDEX idx_ing_ch ON ingredients(bnf_chapter_code);
CREATE INDEX idx_ing_sec ON ingredients(bnf_section_code);
CREATE INDEX idx_ing_par ON ingredients(bnf_paragraph_code);
CREATE INDEX idx_mono_lang ON ingredient_monographs(lang);
CREATE INDEX idx_prod_market ON products(market);
CREATE INDEX idx_prod_ch ON products(bnf_chapter_code);
CREATE INDEX idx_pi_ing ON product_ingredients(ingredient_id);
""")

chapters = {}
sections = {}
paragraphs = {}
ing_by_canon = {}
ing_by_base = defaultdict(list)

def get_or_create_ingredient(canon, display_en, base_key, bnf_sub_code, ch, sec, par, market, drug_class_en=None):
    if canon in ing_by_canon:
        return ing_by_canon[canon]
    cur = conn.execute(
        """INSERT INTO ingredients
           (canonical_name, display_name_en, display_name_ar, base_key, bnf_substance_code,
            bnf_chapter_code, bnf_section_code, bnf_paragraph_code, source_markets,
            drug_class_en, drug_class_ar)
           VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, NULL)""",
        (canon, display_en, base_key, bnf_sub_code, ch, sec, par, market, drug_class_en)
    )
    ing_id = cur.lastrowid
    ing_by_canon[canon] = ing_id
    ing_by_base[base_key].append(ing_id)
    return ing_id

print("1) Loading UK NHSBSA BNF (Chapters 01-15)...")
uk_count = 0
with open(UK_PATH, "r", encoding="utf-8-sig", errors="replace") as f:
    for r in csv.DictReader(f):
        ch_raw = (r.get("BNF_CHAPTER_CODE") or "").strip()
        if not (ch_raw.isdigit() and 1 <= int(ch_raw) <= 15):
            continue
        ch = f"{int(ch_raw):02d}"
        ch_name = (r.get("BNF_CHAPTER") or "").strip()
        sec = (r.get("BNF_SECTION_CODE") or "").strip()
        sec_name = (r.get("BNF_SECTION") or "").strip()
        par = (r.get("BNF_PARAGRAPH_CODE") or "").strip()
        par_name = (r.get("BNF_PARAGRAPH") or "").strip()
        sub_code = (r.get("BNF_CHEMICAL_SUBSTANCE_CODE") or "").strip()
        sub_name = (r.get("BNF_CHEMICAL_SUBSTANCE") or "").strip()
        pres_name = (r.get("BNF_PRESENTATION") or "").strip()
        pres_code = (r.get("BNF_PRESENTATION_CODE") or "").strip()
        prod_name = (r.get("BNF_PRODUCT") or "").strip()

        chapters[ch] = ch_name
        if sec and sec_name:
            sections[sec] = (ch, sec_name)
        if par and par_name:
            paragraphs[par] = (sec, ch, par_name)

        ing_id = None
        if sub_name:
            main_sub = re.sub(r"\([^)]*\)", " ", sub_name).strip()
            canon = clean_token(main_sub)
            base = strip_salts(canon)
            if canon:
                ing_id = get_or_create_ingredient(
                    canon, sub_name, base, sub_code, ch, sec, par, "UK", par_name or sec_name
                )

        cur = conn.execute(
            """INSERT INTO products
               (market, trade_name_en, trade_name_ar, scientific_name_en, drug_class_en,
                bnf_chapter_code, bnf_section_code, bnf_paragraph_code, bnf_presentation_code)
               VALUES ('UK', ?, NULL, ?, ?, ?, ?, ?, ?)""",
            (pres_name or prod_name, sub_name, par_name or sec_name, ch, sec, par, pres_code)
        )
        prod_id = cur.lastrowid
        if ing_id:
            conn.execute("INSERT OR IGNORE INTO product_ingredients VALUES (?, ?)", (prod_id, ing_id))
        uk_count += 1

for ch, name in chapters.items():
    conn.execute("INSERT INTO bnf_chapters VALUES (?, ?, ?)", (ch, name, CHAPTER_AR.get(ch, name)))
for sec, (ch, name) in sections.items():
    conn.execute("INSERT INTO bnf_sections VALUES (?, ?, ?, NULL)", (sec, ch, name))
for par, (sec, ch, name) in paragraphs.items():
    conn.execute("INSERT INTO bnf_paragraphs VALUES (?, ?, ?, ?, NULL)", (par, sec, ch, name))

uk_ing_meta = {
    row[0]: (row[1], row[2], row[3])
    for row in conn.execute("SELECT id, bnf_chapter_code, bnf_section_code, bnf_paragraph_code FROM ingredients")
}

print("2) Loading & linking Egyptian drugs...")
eg_count = 0
eg_linked_to_uk = 0
eg_with_sci = 0
matched_uk_ings = set()
seen_routes = set()

with gzip.open(EG_PATH, "rt", encoding="utf-8-sig", errors="replace") as f:
    for r in csv.DictReader(f):
        name_en = (r.get("commercial_name_en") or "").strip()
        name_ar = (r.get("commercial_name_ar") or "").strip()
        sci_raw = (r.get("scientific_name") or "").strip()
        mfr = (r.get("manufacturer") or "").strip()
        dclass = (r.get("drug_class") or "").strip()
        route = (r.get("route") or "").strip()
        seen_routes.add(route)
        route_ar = ROUTE_AR.get(route.upper(), route)
        price_str = (r.get("price_egp") or "").strip()
        try:
            price = float(price_str) if price_str else None
        except ValueError:
            price = None

        parsed = parse_egypt_ingredients(sci_raw)
        if sci_raw:
            eg_with_sci += 1

        linked_ids = []
        best_ch = best_sec = best_par = None
        matched_any_uk = False

        for disp, cands in parsed:
            found_id = None
            for c in cands:
                if c in ing_by_canon:
                    found_id = ing_by_canon[c]
                    break
            if not found_id:
                for c in cands:
                    b = strip_salts(c)
                    if b in ing_by_base:
                        found_id = ing_by_base[b][0]
                        break
            if found_id:
                linked_ids.append(found_id)
                if found_id in uk_ing_meta:
                    matched_any_uk = True
                    matched_uk_ings.add(found_id)
                    if not best_ch:
                        best_ch, best_sec, best_par = uk_ing_meta[found_id]
            else:
                canon = cands[0]
                base = strip_salts(canon)
                new_id = get_or_create_ingredient(
                    canon, disp, base, None, None, None, None, "EG", dclass
                )
                linked_ids.append(new_id)

        if matched_any_uk:
            eg_linked_to_uk += 1

        cur = conn.execute(
            """INSERT INTO products
               (market, trade_name_en, trade_name_ar, scientific_name_en,
                manufacturer_en, drug_class_en, route_en, route_ar, price_egp,
                bnf_chapter_code, bnf_section_code, bnf_paragraph_code)
               VALUES ('EG', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name_en, name_ar, sci_raw, mfr, dclass, route, route_ar, price, best_ch, best_sec, best_par)
        )
        prod_id = cur.lastrowid
        for iid in dict.fromkeys(linked_ids):
            conn.execute("INSERT OR IGNORE INTO product_ingredients VALUES (?, ?)", (prod_id, iid))
        eg_count += 1

conn.executemany(
    "UPDATE ingredients SET source_markets = 'BOTH' WHERE id = ?",
    [(iid,) for iid in matched_uk_ings]
)

print("3) Building bilingual FTS5 search indexes...")
conn.executescript("""
CREATE VIRTUAL TABLE products_fts USING fts5(
    trade_name_en, trade_name_ar, scientific_name_en, scientific_name_ar, drug_class_en, drug_class_ar,
    content='products', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
INSERT INTO products_fts(products_fts) VALUES('rebuild');

CREATE VIRTUAL TABLE ingredients_fts USING fts5(
    display_name_en, display_name_ar, canonical_name, drug_class_en, drug_class_ar,
    content='ingredients', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
INSERT INTO ingredients_fts(ingredients_fts) VALUES('rebuild');
""")

conn.commit()
conn.execute("VACUUM;")
conn.close()

size_mb = os.path.getsize(DB_PATH) / (1024 * 1024)
c = sqlite3.connect(DB_PATH)
total_ing = c.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
both_ing = c.execute("SELECT COUNT(*) FROM ingredients WHERE source_markets='BOTH'").fetchone()[0]
uk_only_ing = c.execute("SELECT COUNT(*) FROM ingredients WHERE source_markets='UK'").fetchone()[0]
eg_only_ing = c.execute("SELECT COUNT(*) FROM ingredients WHERE source_markets='EG'").fetchone()[0]
n_sec = c.execute("SELECT COUNT(*) FROM bnf_sections").fetchone()[0]
n_par = c.execute("SELECT COUNT(*) FROM bnf_paragraphs").fetchone()[0]

print(f"\nBuilt {DB_PATH} ({size_mb:.2f} MB)")
print(f"BNF Tree: {len(chapters)} chapters | {n_sec} sections | {n_par} paragraphs")
print(f"Products: {eg_count:,} EG + {uk_count:,} UK = {eg_count + uk_count:,} total")
print(f"EG products linked to UK BNF categories: {eg_linked_to_uk:,}/{eg_with_sci:,} ({eg_linked_to_uk*100/max(1,eg_with_sci):.1f}%)")
print(f"Active Ingredients: {total_ing:,} total ({both_ing:,} BOTH | {uk_only_ing:,} UK-only | {eg_only_ing:,} EG-only)")
print("All Egyptian routes found:", sorted(seen_routes))

print("\n--- Quick Search Test: 'amlodipine' ---")
for row in c.execute("""
    SELECT p.market, p.trade_name_en, p.trade_name_ar, p.price_egp, ch.name_ar
    FROM products_fts f
    JOIN products p ON p.id = f.rowid
    LEFT JOIN bnf_chapters ch ON ch.code = p.bnf_chapter_code
    WHERE products_fts MATCH 'amlodipine'
    LIMIT 6
"""):
    print(" ", row)
c.close()
