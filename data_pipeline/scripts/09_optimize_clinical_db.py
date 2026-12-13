import gzip, os, re, shutil, sqlite3

DB_PATH = "output/dawaa_en.db"
APP_GZ_PATH = os.path.expanduser("~/dawaa/dawaa_app/assets/db/dawaa_en.db.gz")

# 1. Doctor-standard clinical specialty names ordered by daily clinic frequency
CHAPTER_CLINICAL_MAP = {
    "05": (1, "Infections & Antibiotics"),
    "10": (2, "Pain & Anti-Inflammatories"),
    "02": (3, "Cardiology & Hypertension"),
    "01": (4, "GI & Hepatology"),
    "03": (5, "Respiratory & Allergy"),
    "06": (6, "Diabetes & Endocrinology"),
    "04": (7, "Neurology & Psychiatry"),
    "09": (8, "Vitamins & Hematology"),
    "13": (9, "Dermatology"),
    "12": (10, "ENT & Oral"),
    "11": (11, "Ophthalmology (Eye)"),
    "07": (12, "OB/GYN & Urology"),
    "08": (13, "Oncology & Immunology"),
    "14": (14, "Vaccines & Sera"),
    "15": (15, "Anesthesia"),
    "16": (16, "OTC & Skin/Hair Care"),
}

# 2. Clean doctor-friendly names for obscure UK BNF section titles
SECTION_CLEAN_MAP = {
    "0101": "Dyspepsia & Acid Reflux",
    "0102": "Antispasmodics & Gut Motility",
    "0103": "PPIs & Ulcer Healing",
    "0104": "Antidiarrheals",
    "0105": "IBD & Bowel Inflammation",
    "0106": "Laxatives & Constipation",
    "0107": "Hemorrhoids & Rectal",
    "0109": "Liver, Bile & Digestive Enzymes",
    "0201": "Heart Failure & Inotropes",
    "0202": "Diuretics",
    "0203": "Antiarrhythmics",
    "0204": "Beta-Blockers",
    "0205": "Hypertension & Heart Failure",
    "0206": "Angina & Vasodilators",
    "0208": "Anticoagulants",
    "0209": "Antiplatelets",
    "0212": "Cholesterol & Statins",
    "0301": "Bronchodilators (Asthma/COPD)",
    "0302": "Inhaled Corticosteroids",
    "0303": "Leukotriene & Asthma Control",
    "0304": "Antihistamines & Allergy",
    "0309": "Cough, Cold & Mucolytics",
    "0401": "Sleep & Anxiety (Sedatives)",
    "0402": "Antipsychotics",
    "0403": "Antidepressants",
    "0406": "Antiemetics & Vertigo",
    "0407": "Analgesics & Migraine",
    "0408": "Antiepileptics & Neuropathy",
    "0409": "Parkinson's & Movement",
    "0501": "Antibiotics",
    "0502": "Antifungals",
    "0503": "Antivirals",
    "0504": "Antiprotozoals & Antiparasitics",
    "0505": "Anthelmintics (Worms)",
    "0601": "Diabetes & Insulin",
    "0602": "Thyroid Disorders",
    "0603": "Systemic Corticosteroids",
    "0604": "Sex Hormones",
    "0606": "Bone & Osteoporosis",
    "0702": "Vaginal & Vulval Infections",
    "0703": "Contraceptives",
    "0704": "Urology & Prostate (BPH)",
    "0901": "Iron & Anemia",
    "0902": "Fluids & Electrolytes",
    "0905": "Minerals (Calcium, Mg, Zinc)",
    "0906": "Vitamins",
    "1001": "NSAIDs, Arthritis & Gout",
    "1002": "Muscle Relaxants",
    "1003": "Topical Pain & Joint Gels",
    "1103": "Eye Anti-Infectives",
    "1104": "Eye Corticosteroids",
    "1106": "Glaucoma Drops",
    "1108": "Dry Eye & Lubricants",
    "1201": "Ear Drops & Otic",
    "1202": "Nasal Sprays & Decongestants",
    "1203": "Oral Ulcers, Throat & Dental",
    "1302": "Emollients & Moisturizers",
    "1304": "Topical Steroids",
    "1306": "Acne & Rosacea",
    "1310": "Topical Antibiotics & Antifungals",
    "1311": "Antiseptics & Wound Care",
}

# 3. High-frequency daily clinical active ingredients (Egypt + International)
TOP_CLINICAL_INGREDIENTS = {
    # Antibiotics & Infections
    "amoxicillin", "co-amoxiclav", "azithromycin", "ceftriaxone", "cefixime",
    "cefuroxime", "cefdinir", "cefotaxime", "cefalexin", "cefadroxil",
    "ciprofloxacin", "levofloxacin", "moxifloxacin", "clarithromycin", "doxycycline",
    "metronidazole", "tinidazole", "secnidazole", "clindamycin", "fluconazole",
    "itraconazole", "nystatin", "terbinafine", "aciclovir", "oseltamivir",
    "nitrofurantoin", "fosfomycin", "co-trimoxazole", "albendazole", "mebendazole",
    "nitazoxanide", "nifuroxazide", "rifaximin", "linezolid", "meropenem", "vancomycin",
    # Pain, Fever & NSAIDs
    "paracetamol", "ibuprofen", "diclofenac", "ketoprofen", "ketorolac",
    "meloxicam", "celecoxib", "etoricoxib", "naproxen", "piroxicam",
    "metamizole", "tramadol", "pregabalin", "gabapentin", "tizanidine",
    "orphenadrine", "baclofen", "thiocolchicoside", "colchicine", "allopurinol",
    "febuxostat", "chymotrypsin", "trypsin", "glucosamine", "diacerein",
    # Cardiology & Hypertension
    "amlodipine", "bisoprolol", "nebivolol", "carvedilol", "atenolol", "metoprolol",
    "propranolol", "losartan", "valsartan", "candesartan", "olmesartan", "telmisartan",
    "irbesartan", "ramipril", "perindopril", "captopril", "enalapril", "lisinopril",
    "atorvastatin", "rosuvastatin", "simvastatin", "ezetimibe", "fenofibrate",
    "aspirin", "clopidogrel", "ticagrelor", "rivaroxaban", "apixaban", "warfarin",
    "enoxaparin", "furosemide", "torasemide", "spironolactone", "hydrochlorothiazide",
    "indapamide", "digoxin", "amiodarone", "ivabradine", "trimetazidine",
    "isosorbide mononitrate", "glyceryl trinitrate", "diosmin", "hesperidin", "sacubitril",
    # GI & Hepatology
    "omeprazole", "pantoprazole", "esomeprazole", "lansoprazole", "rabeprazole",
    "famotidine", "domperidone", "metoclopramide", "ondansetron", "itopride",
    "mebeverine", "hyoscine butylbromide", "trimebutine", "tiemonium", "simeticone",
    "simethicone", "lactulose", "bisacodyl", "senna", "macrogol", "loperamide",
    "silymarin", "ursodeoxycholic acid", "mesalazine", "sulfasalazine", "sucralfate",
    "sodium alginate", "gaviscon",
    # Respiratory & Allergy
    "salbutamol", "budesonide", "fluticasone", "beclometasone", "formoterol",
    "salmeterol", "tiotropium", "ipratropium", "montelukast", "theophylline",
    "cetirizine", "levocetirizine", "loratadine", "desloratadine", "fexofenadine",
    "chlorphenamine", "bilastine", "rupatadine", "ketotifen", "acetylcysteine",
    "ambroxol", "bromhexine", "carbocisteine", "guaifenesin", "dextromethorphan",
    "pseudoephedrine", "oxymetazoline", "xylometazoline", "mometasone",
    # Diabetes & Endocrinology
    "metformin", "gliclazide", "glimepiride", "sitagliptin", "vildagliptin",
    "linagliptin", "empagliflozin", "dapagliflozin", "liraglutide", "semaglutide",
    "pioglitazone", "insulin glargine", "insulin aspart", "insulin lispro",
    "insulin human", "levothyroxine", "carbimazole", "prednisolone", "dexamethasone",
    "methylprednisolone", "hydrocortisone", "betamethasone", "alendronic acid",
    # Neurology & Psychiatry
    "sertraline", "escitalopram", "fluoxetine", "paroxetine", "citalopram",
    "venlafaxine", "duloxetine", "amitriptyline", "mirtazapine", "alprazolam",
    "clonazepam", "diazepam", "lorazepam", "zolpidem", "quetiapine", "olanzapine",
    "risperidone", "aripiprazole", "sulpiride", "carbamazepine", "sodium valproate",
    "levetiracetam", "lamotrigine", "topiramate", "phenytoin", "betahistine",
    "cinnarizine", "sumatriptan", "piracetam", "citicoline", "donepezil", "memantine",
    # Vitamins & Hematology
    "colecalciferol", "ascorbic acid", "folic acid", "cyanocobalamin", "mecobalamin",
    "thiamine", "pyridoxine", "ferrous sulfate", "ferrous fumarate", "iron",
    "calcium carbonate", "magnesium", "zinc", "potassium chloride", "tranexamic acid",
    "vitamin e", "vitamin a", "omega-3", "erythropoietin",
    # Dermatology, Eye, ENT, OB/GYN & Urology
    "fusidic acid", "mupirocin", "clotrimazole", "ketoconazole", "miconazole",
    "clobetasol", "clobetasone", "adapalene", "isotretinoin", "tretinoin",
    "benzoyl peroxide", "minoxidil", "panthenol", "zinc oxide", "povidone-iodine",
    "tobramycin", "moxifloxacin", "ofloxacin", "timolol", "latanoprost", "dorzolamide",
    "sodium hyaluronate", "carboxymethylcellulose", "tamsulosin", "finasteride",
    "sildenafil", "tadalafil", "solifenacin", "progesterone", "dydrogesterone",
    "oxytocin", "misoprostol", "clomifene", "norethisterone", "ethinylestradiol",
}

# 4. Iconic Egyptian & multinational clinical trade brands (prefix match boosts)
FAMOUS_BRANDS = {
    "augmentin", "hibiotic", "curam", "megamox", "emox", "flumox", "amoxil",
    "zithromax", "xithrone", "azrolid", "zithrokan", "ceftriaxone", "wincef", "xone",
    "suprax", "zinnat", "tavanic", "tavacin", "ciprofar", "cipro", "flagyl", "amrizole",
    "antinal", "streptoquin", "kapect", "diflucan", "fungican", "lamisil", "zovirax",
    "panadol", "abimol", "paramol", "cetal", "adol", "brufen", "marcofen",
    "cataflam", "catafast", "voltaren", "declophen", "olfen", "ketolac", "ketofan",
    "mobic", "celebrex", "arcoxia", "congestal", "comtrex", "123", "flurest", "power caps",
    "alphintern", "ambesim", "daflon", "dioven", "sirdalud", "myolgin", "dimra",
    "concor", "bisocard", "nebilet", "dilatrol", "norvasc", "alkapress", "regcor",
    "natrilix", "lasix", "aldactone", "co-tareg", "tareg", "exforge", "atacand",
    "cozaar", "tritace", "coversyl", "capoten", "lipitor", "ator", "crestor", "rosuvast",
    "plavix", "aspocid", "jusprin", "marivan", "clexane", "xarelto", "eliquis",
    "vastarel", "lanoxin", "cordarone", "procoralan",
    "controloc", "nexium", "losec", "gasec", "omez", "zurcal", "peptic", "antodine",
    "gaviscon", "maalox", "mucogel", "motilium", "gast-reg", "coloverin", "duspatalin",
    "buscopan", "visceralgine", "spasmofree", "primperan", "zofran", "danset",
    "duphalac", "sedalac", "picolax", "minalax", "imodium", "legalon", "hepato-forte",
    "ursofalk", "livabion", "disflatyl", "simethicone",
    "ventolin", "farcolin", "symbicort", "seretide", "flixotide", "pulmicort",
    "singulair", "sedokast", "zyrtec", "telfast", "claritine", "aerius", "histazine",
    "mucosol", "bisolvon", "acetylcistein", "oplex", "bronchicum", "ivypront", "guava",
    "otrivin", "nasonex", "flonase", "rhinocort", "physio-mer", "lyse",
    "glucophage", "cidophage", "diamicron", "amaryl", "januvia", "janumet", "galvus",
    "galvus met", "jardiance", "forxiga", "tradjenta", "lantus", "novorapid", "humalog",
    "mixtard", "ozempic", "victoza", "eltroxin", "euthyrox", "carbimazole",
    "solupred", "xilone", "dexamethasone", "epidone", "kenacort", "diprosone",
    "lustral", "cipralex", "prozac", "seroxat", "effexor", "cymbalta", "tryptizol",
    "xanax", "rivotril", "neuril", "lyrica", "convoleptin", "tegretol", "depakine",
    "tiratam", "keppra", "betaserc", "verserc", "stugeron", "nootropil", "somazina",
    "neuroton", "milga", "neurobion", "feroglobin", "haemojet", "ferose", "osteocare",
    "vidrop", "osfortin", "davallindi", "folic acid", "c-retard", "limitless", "kerovit",
    "fucidin", "fucicort", "garamycin", "bactroban", "bepanthen", "mebo", "kenacomb",
    "betaderm", "elica", "dermovate", "canesten", "daktarin", "nizoral", "netlook",
    "adapalene", "akretin", "hair back", "perfodil", "betadine",
    "tobrex", "tobradex", "vigamox", "optidex", "systane", "polyfresh", "refresh",
    "xalatan", "cosopt", "timolol", "tamsulin", "omnic", "prostacure", "viagra", "cialis",
    "prontogest", "duphaston", "utrogestan", "cyclogest", "yasmin", "gynera", "microcept",
}

TOP_MFRS = {
    "GSK", "GLAXOSMITHKLINE", "PFIZER", "NOVARTIS", "SANOFI", "ASTRAZENECA",
    "BAYER", "SERVIER", "ABBOTT", "ROCHE", "MERCK", "MSD", "ELI LILLY", "LILLY",
    "JANSSEN", "BOEHRINGER", "NOVO NORDISK", "ALCON", "SANDOZ", "TAKEDA",
    "EVA PHARMA", "EIPICO", "EPICO", "AMOUN", "PHARCO", "SEDICO", "HIKMA",
    "RAMEDA", "MARCYRL", "APEX", "MULTI-APEX", "GLOBAL NAPI", "MUP", "MINAPHARM",
    "BORG", "SIGMA", "OCTOBER PHARMA", "ADWIA", "ORCHIDIA", "MEPACO", "CID", "NILE",
}

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA journal_mode=OFF;")
conn.execute("PRAGMA synchronous=OFF;")

def add_col_if_missing(table, col, col_def):
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    if col not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

print("1) Adding clinical ranking, brand preview, and Android-safe search columns...")
add_col_if_missing("bnf_chapters", "display_order", "INTEGER NOT NULL DEFAULT 99")
add_col_if_missing("bnf_sections", "display_order", "INTEGER NOT NULL DEFAULT 999")
add_col_if_missing("ingredients", "popularity_score", "INTEGER NOT NULL DEFAULT 0")
add_col_if_missing("ingredients", "eg_product_count", "INTEGER NOT NULL DEFAULT 0")
add_col_if_missing("ingredients", "uk_product_count", "INTEGER NOT NULL DEFAULT 0")
add_col_if_missing("ingredients", "top_eg_brands", "TEXT")
add_col_if_missing("ingredients", "display_name_lc", "TEXT")
add_col_if_missing("products", "popularity_score", "INTEGER NOT NULL DEFAULT 0")
add_col_if_missing("products", "trade_name_lc", "TEXT")
add_col_if_missing("products", "scientific_name_lc", "TEXT")

print("2) Updating chapters & sections to doctor-recognized Most Common names...")
for code, (order_idx, name) in CHAPTER_CLINICAL_MAP.items():
    conn.execute(
        "UPDATE bnf_chapters SET name = ?, display_order = ? WHERE code = ?",
        (name, order_idx, code),
    )

for code, clean_name in SECTION_CLEAN_MAP.items():
    conn.execute("UPDATE bnf_sections SET name = ? WHERE code = ?", (clean_name, code))

# Order sections within each chapter by EG product count descending (Most Common first, "Additional..." near end)
for (ch_code,) in conn.execute("SELECT code FROM bnf_chapters"):
    secs = conn.execute(
        """SELECT code, name, eg_count, uk_count FROM bnf_sections
           WHERE chapter_code = ?
           ORDER BY CASE WHEN code LIKE '%99' OR code LIKE '%98' THEN 1 ELSE 0 END,
                    eg_count DESC, uk_count DESC, code ASC""",
        (ch_code,),
    ).fetchall()
    for idx, (sc, _, _, _) in enumerate(secs, 1):
        conn.execute("UPDATE bnf_sections SET display_order = ? WHERE code = ?", (idx, sc))

print("3) Backfilling missing chapter/section links on EG-only ingredients...")
ing_dom_cat = {}
for iid, ch, sec, par, cnt in conn.execute("""
    SELECT pi.ingredient_id, p.bnf_chapter_code, p.bnf_section_code, p.bnf_paragraph_code, COUNT(*) AS c
    FROM product_ingredients pi
    JOIN products p ON p.id = pi.product_id
    GROUP BY pi.ingredient_id, p.bnf_chapter_code, p.bnf_section_code, p.bnf_paragraph_code
    ORDER BY pi.ingredient_id, c DESC
"""):
    if iid not in ing_dom_cat:
        ing_dom_cat[iid] = (ch, sec, par)

for iid, ch, sec, par in conn.execute(
    "SELECT id, bnf_chapter_code, bnf_section_code, bnf_paragraph_code FROM ingredients"
):
    if (not ch or not sec) and iid in ing_dom_cat:
        dch, dsec, dpar = ing_dom_cat[iid]
        conn.execute(
            "UPDATE ingredients SET bnf_chapter_code = ?, bnf_section_code = ?, bnf_paragraph_code = ? WHERE id = ?",
            (dch, dsec, dpar, iid),
        )

print("4) Computing Most Common clinical popularity scores for ingredients & products...")
ing_counts = {}
for iid, mkt, cnt in conn.execute("""
    SELECT pi.ingredient_id, p.market, COUNT(*)
    FROM product_ingredients pi
    JOIN products p ON p.id = pi.product_id
    GROUP BY pi.ingredient_id, p.market
"""):
    ing_counts.setdefault(iid, {"EG": 0, "UK": 0})[mkt] = cnt

ing_pop = {}
ing_updates = []
for iid, canon, base, disp, has_mono, mkts in conn.execute(
    "SELECT id, canonical_name, base_key, display_name, has_monograph, source_markets FROM ingredients"
):
    eg_c = ing_counts.get(iid, {}).get("EG", 0)
    uk_c = ing_counts.get(iid, {}).get("UK", 0)
    score = min(eg_c, 60) * 12 + min(uk_c, 40) * 3
    if has_mono:
        score += 90
    if mkts == "BOTH":
        score += 60
    c_low = (canon or "").lower().strip()
    b_low = (base or "").lower().strip()
    if c_low in TOP_CLINICAL_INGREDIENTS or b_low in TOP_CLINICAL_INGREDIENTS:
        score += 650
    ing_pop[iid] = score
    ing_updates.append((score, eg_c, uk_c, (disp or "").lower(), iid))

conn.executemany(
    """UPDATE ingredients
       SET popularity_score = ?, eg_product_count = ?, uk_product_count = ?, display_name_lc = ?
       WHERE id = ?""",
    ing_updates,
)

# Map product -> max ingredient popularity
prod_max_ing_pop = {}
for pid, iid in conn.execute("SELECT product_id, ingredient_id FROM product_ingredients"):
    p_sc = ing_pop.get(iid, 0)
    if p_sc > prod_max_ing_pop.get(pid, -1):
        prod_max_ing_pop[pid] = p_sc

prod_updates = []
for pid, mkt, tn, sci, mfr, route, price, ch in conn.execute(
    "SELECT id, market, trade_name, scientific_name, manufacturer, route, price_egp, bnf_chapter_code FROM products"
):
    tn_lc = (tn or "").lower().strip()
    sci_lc = (sci or "").lower().strip()
    base_pop = prod_max_ing_pop.get(pid, 0)
    score = base_pop

    # Famous brand boost (exact first word or two-word prefix)
    words = re.findall(r"[a-z0-9\-]+", tn_lc)
    w1 = words[0] if words else ""
    w2 = f"{words[0]} {words[1]}" if len(words) >= 2 else ""
    if w1 in FAMOUS_BRANDS or w2 in FAMOUS_BRANDS:
        score += 500

    # Reputable manufacturer boost
    mfr_up = (mfr or "").upper()
    if mfr_up and any(k in mfr_up for k in TOP_MFRS):
        score += 120

    # Prefer standard clinical forms & priced EG items
    if mkt == "EG" and price is not None and price > 0:
        score += 35
    if route and ("Oral" in route or "Injection" in route or "Inhalation" in route):
        score += 20
    if ch == "16":
        score = max(0, score - 200)

    prod_updates.append((score, tn_lc, sci_lc, pid))

conn.executemany(
    "UPDATE products SET popularity_score = ?, trade_name_lc = ?, scientific_name_lc = ? WHERE id = ?",
    prod_updates,
)

print("5) Precomputing top 3 Egyptian trade brand previews per active ingredient...")
ing_brands = {}
for iid, tn in conn.execute("""
    SELECT pi.ingredient_id, p.trade_name
    FROM product_ingredients pi
    JOIN products p ON p.id = pi.product_id
    WHERE p.market = 'EG'
    ORDER BY pi.ingredient_id, p.popularity_score DESC, p.trade_name ASC
"""):
    lst = ing_brands.setdefault(iid, [])
    if len(lst) >= 3:
        continue
    # Clean short brand name (strip dosage tail for compact preview)
    short = re.split(r"\s+\d|\s*\(|\s*/", tn.strip(), maxsplit=1)[0].strip()
    short = short[:26] if short else tn[:26]
    if short and short.lower() not in [x.lower() for x in lst]:
        lst.append(short)

conn.executemany(
    "UPDATE ingredients SET top_eg_brands = ? WHERE id = ?",
    [(" · ".join(brands), iid) for iid, brands in ing_brands.items()],
)

print("6) Building fast composite indexes for instant Android search & zero-lag filtering...")
conn.executescript("""
CREATE INDEX IF NOT EXISTS idx_prod_trade_lc ON products(trade_name_lc);
CREATE INDEX IF NOT EXISTS idx_prod_sci_lc ON products(scientific_name_lc);
CREATE INDEX IF NOT EXISTS idx_prod_mkt_pop ON products(market, popularity_score DESC, trade_name ASC);
CREATE INDEX IF NOT EXISTS idx_prod_mkt_ch_pop ON products(market, bnf_chapter_code, popularity_score DESC, trade_name ASC);
CREATE INDEX IF NOT EXISTS idx_prod_mkt_sec_pop ON products(market, bnf_section_code, popularity_score DESC, trade_name ASC);
CREATE INDEX IF NOT EXISTS idx_prod_mkt_par_pop ON products(market, bnf_paragraph_code, popularity_score DESC, trade_name ASC);
CREATE INDEX IF NOT EXISTS idx_ing_disp_lc ON ingredients(display_name_lc);
CREATE INDEX IF NOT EXISTS idx_ing_ch_pop ON ingredients(bnf_chapter_code, popularity_score DESC, display_name ASC);
CREATE INDEX IF NOT EXISTS idx_ing_sec_pop ON ingredients(bnf_section_code, popularity_score DESC, display_name ASC);
CREATE INDEX IF NOT EXISTS idx_ing_pop ON ingredients(popularity_score DESC, display_name ASC);
""")

# Rebuild FTS5 as well for completeness
conn.execute("INSERT INTO products_fts(products_fts) VALUES('rebuild');")
conn.execute("INSERT INTO ingredients_fts(ingredients_fts) VALUES('rebuild');")
conn.commit()
conn.execute("ANALYZE;")
conn.execute("VACUUM;")

print("\n--- Top 16 Doctor-Standard Categories (Ordered by Most Common) ---")
for r in conn.execute("SELECT display_order, code, name, eg_count, uk_count FROM bnf_chapters ORDER BY display_order"):
    print(f"  {r[0]:2d}. [{r[1]}] {r[2]:30s} | EG: {r[3]:5,} | UK: {r[4]:5,}")

print("\n--- Sample Most Common Ingredients in Cardiology (Ch 02) ---")
for r in conn.execute("""
    SELECT display_name, popularity_score, eg_product_count, top_eg_brands
    FROM ingredients WHERE bnf_chapter_code = '02'
    ORDER BY popularity_score DESC LIMIT 6
"""):
    print(f"  {r[0]:24s} | score={r[1]:4d} | EG={r[2]:3d} | {r[3]}")

print("\n--- Sample Most Common EG Brands in Infections (Ch 05) ---")
for r in conn.execute("""
    SELECT trade_name, scientific_name, popularity_score, price_egp
    FROM products WHERE market = 'EG' AND bnf_chapter_code = '05'
    ORDER BY popularity_score DESC LIMIT 6
"""):
    print(f"  {r[0]:34s} | score={r[2]:4d} | EGP {r[3]}")

conn.close()

# Re-compress into Flutter app assets automatically
os.makedirs(os.path.dirname(APP_GZ_PATH), exist_ok=True)
with open(DB_PATH, "rb") as f_in, gzip.open(APP_GZ_PATH, "wb", compresslevel=9) as f_out:
    shutil.copyfileobj(f_in, f_out)

db_mb = os.path.getsize(DB_PATH) / (1024 * 1024)
gz_mb = os.path.getsize(APP_GZ_PATH) / (1024 * 1024)
print(f"\nUpdated {DB_PATH} ({db_mb:.2f} MB) -> {APP_GZ_PATH} ({gz_mb:.2f} MB)")
