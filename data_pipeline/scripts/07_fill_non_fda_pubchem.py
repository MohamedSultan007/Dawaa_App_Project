import argparse, json, re, sqlite3, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

DB_PATH = "output/dawaa.db"
HEADERS = {"User-Agent": "DawaaClinicalBuilder/1.0 (offline medical reference)"}

NON_DRUG_RE = re.compile(
    r"\b(gluten free|milkshake|tube feed|kcal/ml|kcal/g|food replacer|dessert style|"
    r"powder thickener|enteral|low protein|ready to serve|rts\b|smoothie|biscuit|bread|"
    r"flour|pasta|cracker|juice style|soup|pudding|yogurt|infant formula|ster larvae|"
    r"protein equivalent|amino acid sup|otc probiotic|other topical|other vaginal|other eye)\b",
    re.IGNORECASE,
)


def clean_text(val, max_chars=1300):
    if not val:
        return None
    text = "\n\n".join(val) if isinstance(val, list) else str(val)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return None
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    last_dot = max(cut.rfind(". "), cut.rfind(".\n"))
    if last_dot > max_chars * 0.55:
        return cut[: last_dot + 1].strip()
    return cut.rstrip() + "..."


def http_json(url, timeout=18):
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            if e.code in (429, 503):
                time.sleep(3.0 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(1.2)
    return None


def resolve_cid(canonical, base_key):
    candidates = []
    for raw in (base_key, canonical):
        if raw and len(raw.strip()) >= 3:
            c = raw.strip().lower()
            if c not in candidates:
                candidates.append(c)
    for name in candidates:
        q = urllib.parse.quote(name)
        data = http_json(f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{q}/cids/JSON")
        cids = (data or {}).get("IdentifierList", {}).get("CID") or []
        if cids:
            return cids[0]
    return None


def extract_sections(section_list, prefix=""):
    out = []
    for sec in section_list or []:
        h = (sec.get("TOCHeading") or "").strip()
        full_h = f"{prefix} > {h}".strip(" >").lower()
        texts = []
        for info in sec.get("Information") or []:
            val = info.get("Value") or {}
            for swm in val.get("StringWithMarkup") or []:
                s = (swm.get("String") or "").strip()
                if s and len(s) >= 20:
                    texts.append(s)
        if texts:
            out.append((full_h, texts))
        if sec.get("Section"):
            out.extend(extract_sections(sec.get("Section"), full_h))
    return out


def fetch_pubchem_monograph(canonical, base_key):
    cid = resolve_cid(canonical, base_key)
    if not cid:
        return None

    desc_data = http_json(f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/description/JSON")
    summary = None
    best_score = -1
    for info in (desc_data or {}).get("InformationList", {}).get("Information") or []:
        d = (info.get("Description") or "").strip()
        src = (info.get("DescriptionSourceName") or "").lower()
        if not d or len(d) < 35:
            continue
        score = 0
        if "nci" in src or "chebi" in src:
            score += 5
        elif "mesh" in src or "fda" in src or "drugbank" in src:
            score += 4
        score += min(len(d), 400) / 100.0
        if score > best_score:
            best_score = score
            summary = clean_text(d, 380)

    sections = []
    for heading in ("Drug and Medication Information", "Pharmacology and Biochemistry", "Toxicity"):
        hq = urllib.parse.quote(heading)
        pv = http_json(f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON?heading={hq}")
        if pv and pv.get("Record", {}).get("Section"):
            sections.extend(extract_sections(pv["Record"]["Section"]))

    indications, mech_pharma, warnings, side_effects, preg_lact, interactions, overdose = (
        [], [], [], [], [], [], []
    )

    for h, texts in sections:
        joined = list(dict.fromkeys(texts))[:3]
        if any(k in h for k in ("indication", "therapeutic uses", "drug uses")):
            indications.extend(joined)
        elif any(k in h for k in ("mechanism of action", "pharmacology", "pharmacodynamics")):
            mech_pharma.extend(joined)
        elif any(k in h for k in ("lactmed", "lactation", "breastfeed", "pregnancy", "reproductive")):
            preg_lact.extend(joined)
        elif any(k in h for k in ("interaction",)):
            interactions.extend(joined)
        elif any(k in h for k in ("antidote", "emergency", "overdos", "poison")):
            overdose.extend(joined)
        elif any(k in h for k in ("livertox", "hepatotox", "drug warning", "boxed warning", "contraindication", "precaution")):
            warnings.extend(joined)
        elif any(k in h for k in ("adverse", "side effect", "toxicity summary", "human toxicity")):
            side_effects.extend(joined)

    what_parts = []
    if indications:
        what_parts.append("Indications & Therapeutic Uses:\n" + "\n\n".join(dict.fromkeys(indications[:3])))
    if mech_pharma:
        what_parts.append("Pharmacology & Mechanism:\n" + "\n\n".join(dict.fromkeys(mech_pharma[:2])))
    what_for = clean_text("\n\n".join(what_parts), 1400) if what_parts else summary

    serious = clean_text("\n\n".join(dict.fromkeys(warnings[:3])), 1200) if warnings else None
    common_se = clean_text("\n\n".join(dict.fromkeys(side_effects[:3])), 1200) if side_effects else None
    preg_txt = clean_text("\n\n".join(dict.fromkeys(preg_lact[:3])), 1000) if preg_lact else None
    inter_txt = clean_text("\n\n".join(dict.fromkeys(interactions[:3])), 1100) if interactions else None
    over_txt = clean_text("\n\n".join(dict.fromkeys(overdose[:2])), 900) if overdose else None

    if not any([summary, what_for, serious, common_se, preg_txt]):
        return None

    return {
        "summary": summary or clean_text(what_for, 260),
        "what_it_is_for": what_for,
        "how_to_take": None,
        "missed_dose": None,
        "overdose": over_txt,
        "common_side_effects": common_se,
        "serious_side_effects": serious,
        "who_can_cannot_take": None,
        "pregnancy_breastfeeding": preg_txt,
        "interactions": inter_txt,
        "food_alcohol": None,
        "monograph_source": "PubChem / NIH (NCIt, LiverTox, LactMed)",
        "last_reviewed": None,
    }


def worker(row):
    iid, canon, base_key, disp, mkt, pcnt = row
    mono = fetch_pubchem_monograph(canon, base_key)
    return (iid, disp, mkt, pcnt, mono)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-famous", action="store_true")
    ap.add_argument("--markets", default="BOTH,UK")
    ap.add_argument("--min-products", type=int, default=2)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pubchem_fetch_log (
            ingredient_id INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            checked_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    if args.test_famous:
        names = ("domperidone", "mebeverine", "gliclazide", "betahistine", "clobetasone", "cilazapril")
        ph = ",".join("?" for _ in names)
        rows = conn.execute(f"""
            SELECT i.id, i.canonical_name, i.base_key, i.display_name_en, i.source_markets,
                   COUNT(pi.product_id) AS prod_cnt
            FROM ingredients i
            LEFT JOIN product_ingredients pi ON pi.ingredient_id = i.id
            LEFT JOIN ingredient_monographs m ON m.ingredient_id = i.id AND m.lang = 'en'
            WHERE (i.base_key IN ({ph}) OR i.canonical_name IN ({ph}))
              AND m.ingredient_id IS NULL
            GROUP BY i.id
        """, names + names).fetchall()
    else:
        markets = [m.strip().upper() for m in args.markets.split(",") if m.strip()]
        ph = ",".join("?" for _ in markets)
        sql = f"""
            SELECT i.id, i.canonical_name, i.base_key, i.display_name_en, i.source_markets,
                   COUNT(pi.product_id) AS prod_cnt
            FROM ingredients i
            LEFT JOIN product_ingredients pi ON pi.ingredient_id = i.id
            LEFT JOIN ingredient_monographs m ON m.ingredient_id = i.id AND m.lang = 'en'
            LEFT JOIN pubchem_fetch_log l ON l.ingredient_id = i.id
            WHERE i.source_markets IN ({ph})
              AND m.ingredient_id IS NULL
              AND l.ingredient_id IS NULL
            GROUP BY i.id
            HAVING (i.source_markets IN ('BOTH', 'UK') OR prod_cnt >= ?)
            ORDER BY CASE i.source_markets WHEN 'BOTH' THEN 1 WHEN 'UK' THEN 2 ELSE 3 END,
                     prod_cnt DESC
        """
        rows = conn.execute(sql, markets + [args.min_products]).fetchall()
        rows = [r for r in rows if not NON_DRUG_RE.search(r[3] or "")]
        if args.limit > 0:
            rows = rows[:args.limit]

    print(f"Pending missing monographs for PubChem NIH fallback: {len(rows):,} | workers={args.workers}", flush=True)
    if not rows:
        conn.close()
        return

    found = missed = done = 0
    t0 = time.time()

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = [ex.submit(worker, r) for r in rows]
        for fut in as_completed(futures):
            iid, disp, mkt, pcnt, mono = fut.result()
            done += 1
            if mono:
                conn.execute("""
                    INSERT OR REPLACE INTO ingredient_monographs
                    (ingredient_id, lang, summary, what_it_is_for, how_to_take, missed_dose,
                     overdose, common_side_effects, serious_side_effects, who_can_cannot_take,
                     pregnancy_breastfeeding, interactions, food_alcohol, monograph_source, last_reviewed)
                    VALUES (?, 'en', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    iid, mono["summary"], mono["what_it_is_for"], mono["how_to_take"],
                    mono["missed_dose"], mono["overdose"], mono["common_side_effects"],
                    mono["serious_side_effects"], mono["who_can_cannot_take"],
                    mono["pregnancy_breastfeeding"], mono["interactions"],
                    mono["food_alcohol"], mono["monograph_source"], mono["last_reviewed"],
                ))
                conn.execute("INSERT OR REPLACE INTO pubchem_fetch_log (ingredient_id, status) VALUES (?, 'FOUND')", (iid,))
                found += 1
                tag = "OK"
            else:
                conn.execute("INSERT OR REPLACE INTO pubchem_fetch_log (ingredient_id, status) VALUES (?, 'NOT_FOUND')", (iid,))
                missed += 1
                tag = "--"

            if args.test_famous:
                print(f"  [{tag}] {disp:30s} | summary: {((mono or {}).get('summary') or '')[:95]}", flush=True)
            elif done % 25 == 0 or done == len(rows):
                conn.commit()
                elapsed = time.time() - t0
                rate = done / max(elapsed, 0.1)
                eta = (len(rows) - done) / max(rate, 0.1)
                print(
                    f"[{done}/{len(rows)}] found={found} miss={missed} | {rate:.1f}/s | ETA {eta/60:.1f}m | last: {tag} {disp[:28]}",
                    flush=True,
                )

    conn.commit()
    total_en = conn.execute("SELECT COUNT(*) FROM ingredient_monographs WHERE lang='en'").fetchone()[0]
    print(f"\nDone in {(time.time()-t0)/60:.1f} min. Run: {found} found, {missed} miss. Total EN monographs: {total_en:,}\n", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
