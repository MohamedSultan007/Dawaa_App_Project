import os, re, sqlite3

SRC_DB = "output/dawaa.db"
OUT_DB = "output/dawaa_en.db"

AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")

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
""")

# Precompute market counts per BNF level
def get_counts(col):
    out = {}
    for code, mkt, cnt in src.execute(
        f"SELECT {col}, market, COUNT(*) FROM products WHERE {col} IS NOT NULL GROUP BY {col}, market"
    ):
        out.setdefault(code, {"EG": 0, "UK": 0})[mkt] = cnt
    return out

ch_cnt = get_counts("bnf_chapter_code")
sec_cnt = get_counts("bnf_section_code")
par_cnt = get_counts("bnf_paragraph_code")

dst.executemany(
    "INSERT INTO bnf_chapters VALUES (?, ?, ?, ?)",
    [
        (c, strip_arabic(n), ch_cnt.get(c, {}).get("EG", 0), ch_cnt.get(c, {}).get("UK", 0))
        for c, n in src.execute("SELECT code, name_en FROM bnf_chapters ORDER BY code")
    ],
)

dst.executemany(
    "INSERT INTO bnf_sections VALUES (?, ?, ?, ?, ?)",
    [
        (c, ch, strip_arabic(n), sec_cnt.get(c, {}).get("EG", 0), sec_cnt.get(c, {}).get("UK", 0))
        for c, ch, n in src.execute("SELECT code, chapter_code, name_en FROM bnf_sections ORDER BY code")
    ],
)

dst.executemany(
    "INSERT INTO bnf_paragraphs VALUES (?, ?, ?, ?, ?, ?)",
    [
        (c, sec, ch, strip_arabic(n), par_cnt.get(c, {}).get("EG", 0), par_cnt.get(c, {}).get("UK", 0))
        for c, sec, ch, n in src.execute("SELECT code, section_code, chapter_code, name_en FROM bnf_paragraphs ORDER BY code")
    ],
)

mono_ids = set()
mono_rows = []
for r in src.execute("""
    SELECT ingredient_id, summary, what_it_is_for, how_to_take, missed_dose, overdose,
           common_side_effects, serious_side_effects, who_can_cannot_take,
           pregnancy_breastfeeding, interactions, food_alcohol, monograph_source, last_reviewed
    FROM ingredient_monographs
    WHERE lang = 'en'
"""):
    mono_ids.add(r[0])
    mono_rows.append((r[0],) + tuple(strip_arabic(x) for x in r[1:]))

dst.executemany(
    "INSERT INTO monographs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    mono_rows,
)

dst.executemany(
    "INSERT INTO ingredients VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    [
        (
            r[0], strip_arabic(r[1]), strip_arabic(r[2]), strip_arabic(r[3]),
            r[4], r[5], r[6], r[7], r[8], strip_arabic(r[9]),
            1 if r[0] in mono_ids else 0,
        )
        for r in src.execute("""
            SELECT id, canonical_name, display_name_en, base_key, bnf_substance_code,
                   bnf_chapter_code, bnf_section_code, bnf_paragraph_code,
                   source_markets, drug_class_en
            FROM ingredients
        """)
    ],
)

dst.executemany(
    "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    [
        (
            r[0], r[1], strip_arabic(r[2]) or "Unnamed Product", strip_arabic(r[3]),
            strip_arabic(r[4]), strip_arabic(r[5]), clean_route(r[6]),
            r[7], r[8], r[9], r[10], r[11],
        )
        for r in src.execute("""
            SELECT id, market, trade_name_en, scientific_name_en, manufacturer_en,
                   drug_class_en, route_en, price_egp,
                   bnf_chapter_code, bnf_section_code, bnf_paragraph_code, bnf_presentation_code
            FROM products
        """)
    ],
)

dst.executemany(
    "INSERT INTO product_ingredients VALUES (?, ?)",
    src.execute("SELECT product_id, ingredient_id FROM product_ingredients").fetchall(),
)

# Indexes for instant UI navigation, alternatives lookup, and FTS5 search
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

# Strict Arabic-free verification across all text columns
arabic_hits = 0
checks = [
    ("bnf_chapters", ["name"]),
    ("bnf_sections", ["name"]),
    ("bnf_paragraphs", ["name"]),
    ("ingredients", ["canonical_name", "display_name", "drug_class"]),
    ("products", ["trade_name", "scientific_name", "manufacturer", "drug_class", "route"]),
    ("monographs", ["summary", "what_it_is_for", "how_to_take", "common_side_effects", "interactions"]),
]
for tbl, cols in checks:
    for row in dst.execute(f"SELECT {', '.join(cols)} FROM {tbl}"):
        for val in row:
            if val and AR_RE.search(val):
                arabic_hits += 1

size_mb = os.path.getsize(OUT_DB) / (1024 * 1024)
n_prod = dst.execute("SELECT COUNT(*) FROM products").fetchone()[0]
n_ing = dst.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
n_mono = dst.execute("SELECT COUNT(*) FROM monographs").fetchone()[0]

print(f"Built clean English-only DB: {OUT_DB} ({size_mb:.2f} MB)")
print(f"Products: {n_prod:,} | Ingredients: {n_ing:,} | Clinical Monographs: {n_mono:,}")
print(f"Arabic characters check across all tables: {arabic_hits} hits")

print("\n--- Sample Chapters with EG/UK Counts ---")
for r in dst.execute("SELECT code, name, eg_count, uk_count FROM bnf_chapters LIMIT 5"):
    print(f"  {r[0]} | {r[1]:36s} | EG: {r[2]:,} | UK: {r[3]:,}")

src.close()
dst.close()
