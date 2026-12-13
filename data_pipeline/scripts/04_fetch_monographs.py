import argparse, json, re, sqlite3, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

DB_PATH = "output/dawaa.db"

UK_TO_US = {
    "paracetamol": "acetaminophen",
    "salbutamol": "albuterol",
    "colecalciferol": "cholecalciferol",
    "chlorphenamine": "chlorpheniramine",
    "cefalexin": "cephalexin",
    "cefradine": "cephradine",
    "adrenaline": "epinephrine",
    "noradrenaline": "norepinephrine",
    "ciclosporin": "cyclosporine",
    "oestrogen": "estrogen",
    "oestradiol": "estradiol",
    "glibenclamide": "glyburide",
    "rifampicin": "rifampin",
    "pethidine": "meperidine",
    "co-amoxiclav": "amoxicillin and clavulanate potassium",
    "co-trimoxazole": "sulfamethoxazole and trimethoprim",
    "co-codamol": "acetaminophen and codeine",
    "co-careldopa": "carbidopa and levodopa",
    "glyceryl trinitrate": "nitroglycerin",
    "beclometasone": "beclomethasone",
    "dosulepin": "dothiepin",
    "hydroxycarbamide": "hydroxyurea",
    "levomepromazine": "methotrimeprazine",
    "phytomenadione": "phytonadione",
    "sodium valproate": "valproate sodium",
    "hyoscine butylbromide": "scopolamine butylbromide",
    "hyoscine hydrobromide": "scopolamine hydrobromide",
    "trimeprazine": "alimemazine",
    "aciclovir": "acyclovir",
    "amfetamine": "amphetamine",
    "dexamfetamine": "dextroamphetamine",
    "aluminium hydroxide": "aluminum hydroxide",
    "ferrous sulphate": "ferrous sulfate",
}

EXTRA_ROUTES_AR = {
    "EFF": "فوار",
    "MOUTH": "للفم والأسنان",
    "SOAP": "صابون طبي",
    "SPRAY": "بخاخ",
    "UNKNOWN": "غير محدد",
}

HEADERS = {"User-Agent": "DawaaOfflineBuilder/1.1"}


def clean_fda_text(val, max_chars=1400):
    if not val:
        return None
    text = "\n\n".join(val) if isinstance(val, list) else str(val)
    text = re.sub(r"^\s*\d+(?:\.\d+)?\s+[A-Z][A-Z\s,&/\-]{3,50}\s*", "", text.strip())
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


def extract_topic_sentences(text, keywords, max_chars=650):
    if not text:
        return None
    sentences = re.split(r"(?<=[.!?])\s+", text)
    hits = [s.strip() for s in sentences if any(k in s.lower() for k in keywords)]
    if not hits:
        return None
    return clean_fda_text(" ".join(hits), max_chars=max_chars)


def first_summary_sentence(text, max_chars=260):
    if not text:
        return None
    clean = re.sub(r"\s+", " ", text).strip()
    m = re.match(r"^(.{40,260}?[.!?])(?:\s|$)", clean)
    if m:
        return m.group(1).strip()
    return clean[:max_chars].rstrip() + ("..." if len(clean) > max_chars else "")


def fda_query(search_expr, api_key=None):
    params = {"search": search_expr, "limit": "10"}
    if api_key:
        params["api_key"] = api_key
    url = "https://api.fda.gov/drug/label.json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("results") or []
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
            if e.code == 429:
                time.sleep(4 * (attempt + 1))
                continue
            return []
        except Exception:
            time.sleep(1.2)
    return []


def pick_best_label(results):
    if not results:
        return None
    clinical_fields = [
        "indications_and_usage",
        "dosage_and_administration",
        "adverse_reactions",
        "contraindications",
        "drug_interactions",
        "pregnancy",
        "overdosage",
        "warnings_and_cautions",
    ]
    def score(r):
        s = sum(2 for f in clinical_fields if r.get(f))
        ptypes = " ".join(r.get("openfda", {}).get("product_type", [])).upper()
        if "PRESCRIPTION" in ptypes:
            s += 5
        return s
    return max(results, key=score)


def fetch_openfda_monograph(canonical, base_key, api_key=None):
    candidates = []
    for raw in (canonical, base_key):
        if not raw:
            continue
        r = raw.lower().strip()
        if r in UK_TO_US:
            candidates.append(UK_TO_US[r])
        candidates.append(r)
    candidates = list(dict.fromkeys(c for c in candidates if len(c) >= 3))

    label = None
    for cand in candidates:
        q = cand.replace('"', "").upper()
        res = fda_query(f'openfda.generic_name:"{q}"', api_key)
        if not res:
            res = fda_query(f'openfda.substance_name:"{q}"', api_key)
        if res:
            label = pick_best_label(res)
            break
    if not label:
        return None

    indications = clean_fda_text(label.get("indications_and_usage"), 1200)
    dosage = clean_fda_text(label.get("dosage_and_administration"), 1400)
    counseling_raw = clean_fda_text(
        label.get("patient_counseling_information") or label.get("information_for_patients"),
        2500,
    )
    missed = extract_topic_sentences(
        (dosage or "") + " " + (counseling_raw or ""),
        ["miss a dose", "missed dose", "forget to take", "forgotten dose", "skip the"],
    )
    overdose = clean_fda_text(label.get("overdosage"), 900)
    common_se = clean_fda_text(label.get("adverse_reactions"), 1400)

    serious_parts = []
    if label.get("boxed_warning"):
        bw = clean_fda_text(label.get("boxed_warning"), 700)
        if bw:
            serious_parts.append("Boxed Warning: " + bw)
    warn_txt = clean_fda_text(label.get("warnings_and_cautions") or label.get("warnings"), 1100)
    if warn_txt:
        serious_parts.append(warn_txt)
    serious_se = "\n\n".join(serious_parts) if serious_parts else None

    who_parts = []
    contra = clean_fda_text(label.get("contraindications"), 900)
    if contra:
        who_parts.append("Contraindications:\n" + contra)
    spec_pop = clean_fda_text(label.get("use_in_specific_populations"), 700)
    if spec_pop:
        who_parts.append("Specific Populations:\n" + spec_pop)
    who_txt = "\n\n".join(who_parts) if who_parts else None

    preg_parts = []
    preg = clean_fda_text(label.get("pregnancy"), 700)
    if preg:
        preg_parts.append("Pregnancy:\n" + preg)
    lact = clean_fda_text(label.get("lactation") or label.get("nursing_mothers"), 600)
    if lact:
        preg_parts.append("Breastfeeding:\n" + lact)
    preg_txt = "\n\n".join(preg_parts) if preg_parts else None

    interactions = clean_fda_text(label.get("drug_interactions"), 1300)
    food_alc = extract_topic_sentences(
        (interactions or "") + " " + (dosage or "") + " " + (counseling_raw or ""),
        ["alcohol", "grapefruit", "with food", "without food", "empty stomach", "meals"],
    )

    eff_time = label.get("effective_time") or ""
    if len(eff_time) == 8 and eff_time.isdigit():
        eff_time = f"{eff_time[:4]}-{eff_time[4:6]}-{eff_time[6:]}"

    return {
        "summary": first_summary_sentence(indications),
        "what_it_is_for": indications,
        "how_to_take": dosage,
        "missed_dose": missed,
        "overdose": overdose,
        "common_side_effects": common_se,
        "serious_side_effects": serious_se,
        "who_can_cannot_take": who_txt,
        "pregnancy_breastfeeding": preg_txt,
        "interactions": interactions,
        "food_alcohol": food_alc,
        "monograph_source": "openFDA / DailyMed",
        "last_reviewed": eff_time or None,
    }


def worker(row, fda_key):
    iid, canon, base_key, disp, mkt, pcnt = row
    mono = fetch_openfda_monograph(canon, base_key, fda_key)
    return (iid, disp, mkt, pcnt, mono)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--markets", default="BOTH,UK", help="Comma-separated: BOTH,UK,EG")
    ap.add_argument("--limit", type=int, default=0, help="Max ingredients to process (0 = all)")
    ap.add_argument("--min-products", type=int, default=1, help="Filter ingredients with at least N products")
    ap.add_argument("--fda-key", default=None, help="Free openFDA API key")
    ap.add_argument("--workers", type=int, default=4, help="Parallel workers (default 4)")
    ap.add_argument("--reset-log", action="store_true", help="Re-fetch previously logged items")
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    for r_en, r_ar in EXTRA_ROUTES_AR.items():
        conn.execute("UPDATE products SET route_ar = ? WHERE UPPER(route_en) = ?", (r_ar, r_en))

    conn.execute("""
        CREATE TABLE IF NOT EXISTS monograph_fetch_log (
            ingredient_id INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            checked_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    if args.reset_log:
        conn.execute("DELETE FROM monograph_fetch_log")
    conn.commit()

    markets = [m.strip().upper() for m in args.markets.split(",") if m.strip()]
    placeholders = ",".join("?" for _ in markets)

    sql = f"""
        SELECT i.id, i.canonical_name, i.base_key, i.display_name_en, i.source_markets,
               COUNT(pi.product_id) AS prod_cnt
        FROM ingredients i
        LEFT JOIN product_ingredients pi ON pi.ingredient_id = i.id
        LEFT JOIN monograph_fetch_log l ON l.ingredient_id = i.id
        WHERE i.source_markets IN ({placeholders})
          AND l.ingredient_id IS NULL
        GROUP BY i.id
        HAVING prod_cnt >= ?
        ORDER BY CASE i.source_markets WHEN 'BOTH' THEN 1 WHEN 'UK' THEN 2 ELSE 3 END,
                 prod_cnt DESC
    """
    params = markets + [args.min_products]
    if args.limit > 0:
        sql += f" LIMIT {args.limit}"

    rows = conn.execute(sql, params).fetchall()
    print(f"Pending ingredients to fetch ({args.markets}): {len(rows):,} | workers={args.workers}")
    if not rows:
        conn.close()
        return

    found = missed = done = 0
    t0 = time.time()

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = [ex.submit(worker, r, args.fda_key) for r in rows]
        for fut in as_completed(futures):
            iid, disp, mkt, pcnt, mono = fut.result()
            done += 1
            if mono and any(mono.get(k) for k in ("what_it_is_for", "how_to_take", "common_side_effects")):
                conn.execute(
                    """INSERT OR REPLACE INTO ingredient_monographs
                       (ingredient_id, lang, summary, what_it_is_for, how_to_take, missed_dose,
                        overdose, common_side_effects, serious_side_effects, who_can_cannot_take,
                        pregnancy_breastfeeding, interactions, food_alcohol, monograph_source, last_reviewed)
                       VALUES (?, 'en', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        iid, mono["summary"], mono["what_it_is_for"], mono["how_to_take"],
                        mono["missed_dose"], mono["overdose"], mono["common_side_effects"],
                        mono["serious_side_effects"], mono["who_can_cannot_take"],
                        mono["pregnancy_breastfeeding"], mono["interactions"],
                        mono["food_alcohol"], mono["monograph_source"], mono["last_reviewed"],
                    ),
                )
                conn.execute("INSERT OR REPLACE INTO monograph_fetch_log (ingredient_id, status) VALUES (?, 'FOUND')", (iid,))
                found += 1
                tag = "OK"
            else:
                conn.execute("INSERT OR REPLACE INTO monograph_fetch_log (ingredient_id, status) VALUES (?, 'NOT_FOUND')", (iid,))
                missed += 1
                tag = "--"

            if done % 25 == 0 or done == len(rows):
                conn.commit()
                elapsed = time.time() - t0
                rate = done / max(elapsed, 0.1)
                eta = (len(rows) - done) / max(rate, 0.1)
                print(
                    f"[{done}/{len(rows)}] found={found} miss={missed} | {rate:.1f}/s | ETA {eta/60:.1f}m | last: {tag} {disp[:30]}",
                    flush=True,
                )

    conn.commit()
    total_en = conn.execute("SELECT COUNT(*) FROM ingredient_monographs WHERE lang='en'").fetchone()[0]
    print(f"\nFinished in {(time.time()-t0)/60:.1f} min. Run: {found} found, {missed} not found. Total EN monographs: {total_en:,}")
    conn.close()


if __name__ == "__main__":
    main()
