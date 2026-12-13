"""Replace mismatched ingredient labels, retaining an auditable record of sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import sqlite3
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
CACHE = ROOT / "raw" / "single_labels"
CACHE.mkdir(exist_ok=True)
FDA = "https://api.fda.gov/drug/label.json"
NIH = "https://pubchem.ncbi.nlm.nih.gov/rest"
US = runpy.run_path(str(ROOT / "scripts/04_fetch_monographs.py"))["UK_TO_US"]
US.update({"norethisterone": "norethindrone", "vitamin k1": "phytonadione",
           "benoxinate": "oxybuprocaine", "diclofenac sod": "diclofenac sodium"})
CHECK = set("metformin amoxicillin amlodipine omeprazole paracetamol ibuprofen atorvastatin losartan valsartan bisoprolol salbutamol diclofenac".split())


def get_json(url):
    path = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".json.gz")
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    for attempt in range(4):
        try:
            request = Request(url, headers={"User-Agent": "DawaaOfflineBuilder/1.0.1"})
            with urlopen(request, timeout=30) as response:
                data = json.load(response)
            break
        except HTTPError as exc:
            if exc.code == 404:
                data = {}
                break
            if attempt == 3:
                raise
            time.sleep(10 if exc.code == 429 else 2**attempt)
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    path.write_bytes(gzip.compress(json.dumps(data).encode(), compresslevel=1))
    return data


def query(name, field="generic_name"):
    expr = f'openfda.{field}.exact:"{name.upper()}"'
    url = FDA + "?" + urlencode({"search": expr, "limit": 5})
    return get_json(url).get("results", [])


def records():
    with sqlite3.connect(OUTPUT / "dawaa.db") as db:
        db.row_factory = sqlite3.Row
        return list(db.execute("""
            SELECT i.canonical_name name,i.base_key base,m.*
            FROM ingredients i JOIN ingredient_monographs m ON m.ingredient_id=i.id
            WHERE m.lang='en' ORDER BY i.id
        """))

FIELDS = ("summary", "what_it_is_for", "how_to_take", "missed_dose", "overdose",
          "common_side_effects", "serious_side_effects", "who_can_cannot_take",
          "pregnancy_breastfeeding", "interactions", "food_alcohol")
MULTI = re.compile(r"[+/]|\b(?:with|and)\b|^co-", re.I)
COMBO = re.compile(
    r"\b(?:is|are) (?:a )?(?:(?:fixed[- ](?:dose )?|two-drug |liposomal ))?combination of\b|"
    r"fixed[- ]dose combination|and clavulanate|and hydrochlorothiazide|"
    r"\b(?:a|prescription) (?:multi-?vitamin|prenatal vitamin)\b", re.I)
# These v3 canonical names lost separators during normalization.
BLENDS = {262, 277, 503, 827, 951, 967, 968, 1014, 1086, 1097, 1103, 1314, 2143, 2595, 2683, 3866}
# Reviewed single labels mentioning other medicines in comparisons or interactions.
CONTEXT = {141, 154, 196, 205, 237, 241, 249, 270, 289, 432, 644, 695, 698, 714,
           774, 1632, 3753}
# Additional reviewed co-formulations: brand-only titles, shared prenatal labels,
# salt names, kits, and truncated drug names in the source export.
REVIEWED = {
    5, 7, 16, 36, 48, 69, 79, 87, 89, 118, 184, 256, 282, 386, 396, 454, 487, 489,
    521, 536, 544, 634, 704, 709, 710, 724, 785, 823, 833, 838, 863, 897, 905,
    948, 958, 979, 983, 987, 989, 1004, 1031, 1074, 1091, 1117, 1128, 1134, 1142,
    1171, 1259, 1275, 1279, 1337, 1520, 1521, 1523, 1526, 1528, 1536, 1571, 1573,
    1597, 1609, 1618, 1624, 1633, 1650, 1653, 1660, 1670, 1671, 1704, 2035,
    2063, 2095, 2107, 2120, 2124, 2125, 2226, 2229, 2235, 2262, 2381, 2470, 2478,
    2492, 2567, 2614, 2634, 2653, 2677, 2693, 2794, 2796, 2896, 2967, 2969,
    3035, 3039, 3044, 3046, 3113, 3165, 3253, 3391, 3439, 3522, 3626, 3680,
    3770, 3782, 3855, 3977, 4066, 4261, 4621, 5117, 5199, 5249, 5530, 5698,
    5794, 5870, 6121, 6502, 6575,
}
US.update({"polymyxin b sulphate": "polymyxin b sulfate", "ascorbic": "ascorbic acid",
           "folic": "folic acid", "glycerol": "glycerin", "methylsalicylate": "methyl salicylate",
           "b12": "vitamin b12", "dha": "docosahexaenoic acid", "l-carnitine": "levocarnitine",
           "carnitine": "levocarnitine", "dl- alpha tocopherol acetate": "dl-alpha-tocopherol acetate"})
ALIASES = {
    "atorvastatin": "atorvastatin calcium", "salmeterol": "salmeterol xinafoate",
    "olodaterol": "olodaterol hydrochloride", "dolutegravir": "dolutegravir sodium",
    "benazepril": "benazepril hydrochloride", "vonoprazan": "vonoprazan fumarate",
    "von willebrand factor": "von willebrand factor (recombinant)",
    "collagenase": "collagenase clostridium histolyticum",
    "albuterol": "albuterol sulfate", "amlodipine": "amlodipine besylate",
    "glucose": "dextrose", "polymyxin b sulfate": "polymyxin b",
    "vitamin b12": "cyanocobalamin", "tocopherol": "vitamin e",
}
INVALID = {1079: r"zituvimet|sitagliptin", 821: r"clavulan", 822: r"clavulan"}


def candidates(previous):
    for r in records():
        i = r["ingredient_id"]
        prior = previous.get(str(i), {})
        if prior.get("after") == fingerprint(r):
            yield r, prior["reason"]
            continue
        if i in BLENDS or MULTI.search(r["name"]) or not r["monograph_source"].startswith("openFDA"):
            continue
        body = " ".join(r[k] or "" for k in FIELDS)
        match = COMBO.search(body)
        reason = "reviewed pairing" if i in REVIEWED else None
        if i not in CONTEXT and match:
            reason = match[0]
        if i in INVALID and re.search(INVALID[i], body, re.I):
            reason = "secondary active"
        if reason or r["base"] in CHECK:
            yield r, reason


def clean(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^(?:\d+(?:\.\d+)?\s+)?(?:INDICATIONS (?:AND|&) USAGE|DOSAGE (?:AND|&) ADMINISTRATION|"
               r"ADVERSE REACTIONS|OVERDOSAGE|WARNINGS AND PRECAUTIONS|WARNINGS AND CAUTIONS|"
               r"CONTRAINDICATIONS|DRUG INTERACTIONS|LACTATION|PREGNANCY|USES|DIRECTIONS)"
               r"\b(?: SECTION)?[ :]*", "", s, flags=re.I)
    s = re.sub(r"\s*\(\s*\d+(?:\.\d+)?(?:\s*,\s*\d+(?:\.\d+)?)*\s*\)(?=\s+[A-Z]|$)", ".\n", s)
    return re.sub(r"\.{2,}", ".", s).strip()


def section(label, *keys):
    return "\n".join(clean(t) for k in keys for t in label.get(k, []))


def names(r):
    name = US.get(r["name"], r["name"])
    return list(dict.fromkeys([name, ALIASES.get(name, name)]))


def single(label, r):
    meta = label.get("openfda", {})
    generic = meta.get("generic_name", [])
    subs = meta.get("substance_name", [])
    if len(generic) != 1 or generic[0].lower() not in names(r) or len(subs) > 1:
        return False
    if any(re.search(r"\band\b|[/,+]", x, re.I) for x in generic + subs):
        return False
    indications = section(label, "indications_and_usage")
    if len(indications) < 20 or re.search(r"^(?:a )?combination of|\b(?:is|are) (?:a )?(?:fixed[- ](?:dose )?)?combination of", indications, re.I):
        return False
    if re.search(r"homeopath|\bHPUS\b|\b\d+(?:X|C|CK)\b", section(
            label, "active_ingredient", "disclaimer", "purpose", "indications_and_usage"), re.I):
        return False
    if r["ingredient_id"] in {36, 1523, 1624, 2616, 2796} and not meta.get("application_number", [""])[0].startswith(("NDA", "ANDA")):
        return False
    if r["ingredient_id"] == 2634 and re.search(r"paragard|miudella|intrauterine", indications, re.I):
        return False
    if "for injection and dextrose injection" in indications.lower():
        return False
    return True


def from_label(label, r):
    def read(*keys):
        return section(label, *keys) or None

    usage = read("indications_and_usage")
    # Use the concise highlights rather than duplicated detail and truncated tables.
    if label["set_id"] == "00fbd46e-05fd-4f8a-9f59-a7a4d01c8e54":
        usage = usage[usage.index("Amoxicillin tablets are a penicillin-class"):]
        usage = usage.replace(" Adults and Pediatric Patients.", "").replace(
            " Infections of the ", ".\nInfections of the ").replace("Upper Respiratory Tract.\n", "Upper Respiratory Tract ")
        usage = usage.replace(" Adult Patients only.\n", ".\nAdult patients only:").replace(" Usage To", ".\nTo")
    if label["set_id"] == "011de1a5-1ac0-4831-9e8d-26ec79ba2205":
        usage = usage.split(". ")[0].replace("tablets are indicated", "tablets are a biguanide indicated") + "."
    dose = read("dosage_and_administration")
    counseling = section(label, "patient_counseling_information", "information_for_patients")
    related = "\n".join([dose or "", counseling, section(label, "drug_interactions")])

    def topics(pattern):
        return "\n".join(t for t in re.split(r"(?<=[.!?])\s+|\n+", related)
                         if re.search(pattern, t, re.I)) or None

    date = label.get("effective_time", "")
    data = dict(
        summary=usage[:1100], what_it_is_for=usage, how_to_take=dose,
        missed_dose=topics(r"miss(?:ed|es)? (?:a |the )?dose|forget to take"),
        overdose=read("overdosage"), common_side_effects=read("adverse_reactions"),
        serious_side_effects=read("boxed_warning", "warnings_and_cautions", "warnings"),
        who_can_cannot_take=read("contraindications", "do_not_use", "ask_doctor"),
        pregnancy_breastfeeding=read("pregnancy", "lactation", "nursing_mothers", "pregnancy_or_breast_feeding"),
        interactions=read("drug_interactions", "ask_doctor_or_pharmacist"),
        food_alcohol=topics(r"alcohol|grapefruit|with(?:out)? food|empty stomach|meals"),
        monograph_source="openFDA / DailyMed",
        last_reviewed=f"{date[:4]}-{date[4:6]}-{date[6:]}" if len(date) == 8 else None)
    if label["set_id"] == "011de1a5-1ac0-4831-9e8d-26ec79ba2205":
        data["food_alcohol"] = topics(r"excessive alcohol|with meals")
        data["food_alcohol"] = "\n".join(t for t in data["food_alcohol"].splitlines()
                                           if len(t) < 210 and "pediatric" not in t.lower())
    if r["ingredient_id"] in INVALID and any(
        re.search(INVALID[r["ingredient_id"]], data[k] or "", re.I) for k in FIELDS
    ):
        return None
    return data


def resolve_fda(r):
    for name in names(r):
        labels = [label for label in query(name) if single(label, r)]
        labels.sort(key=lambda l: (len(l["openfda"].get("substance_name", [])),
                                   sum(bool(l.get(k)) for k in ("adverse_reactions", "dosage_and_administration",
                                                                 "contraindications", "drug_interactions"))), reverse=True)
        for label in labels:
            data = from_label(label, r)
            if data:
                return data, dict(set_id=label["set_id"], id=label["id"],
                                  generic=label["openfda"]["generic_name"],
                                  substances=label["openfda"].get("substance_name", []))
    return None, {}

# If an entity is a plant, family or nutrient without a single molecular label,
# use only a named NIH vocabulary definition. Never borrow doses from a mixture.
MESH = {36: "Mentha piperita", 2634: "Copper", 79: "Dietary Fiber", 1526: "Iron Compounds", 1670: "Vitamin E",
        2653: "Polymyxins", 2693: "Docosahexaenoic Acids", 2796: "Iron",
        3039: "Gramicidin", 3165: "Atropa belladonna", 3680: "Docosahexaenoic Acids",
        3977: "Avena", 5117: "Meglumine", 5249: "Vaccinium", 5471: "Collagenases",
        5794: "Brassica", 6175: "Citrus sinensis"}
PARENT = {184: "quinidine", 704: "dihydrocodeine", 709: "pentazocine", 710: "pentazocine",
          1031: "proguanil", 2018: "ibuprofen", 2262: "antazoline", 2478: "procaine",
          3855: "levocarnitine", 6575: "dl-alpha-tocopherol acetate"}


def mesh(term):
    url = "https://id.nlm.nih.gov/mesh/lookup/descriptor?label=" + quote(term) + "&match=exact"
    descriptor = get_json(url)[0]["resource"].replace("http:", "https:")
    concept = get_json(descriptor + ".json")["preferredConcept"].replace("http:", "https:")
    note = get_json(concept + ".json")["scopeNote"]["@value"]
    return dict(summary=f"{term}: {note}", monograph_source="NIH / NLM MeSH"), dict(mesh=descriptor)


def pubchem(r):
    i = r["ingredient_id"]
    if i in MESH:
        return mesh(MESH[i])
    name = PARENT.get(i, names(r)[0])
    cids = get_json(f"{NIH}/pug/compound/name/{quote(name)}/cids/JSON").get("IdentifierList", {}).get("CID", [])
    if not cids:
        return None, {}
    cid = cids[0]
    desc = get_json(f"{NIH}/pug/compound/cid/{cid}/description/JSON")["InformationList"]["Information"]
    title = desc[0]["Title"]
    methods = runpy.run_path(str(ROOT / "scripts/07_fill_non_fda_pubchem.py"))
    fetch = methods["fetch_pubchem_monograph"]
    fetch.__globals__["http_json"] = get_json
    data = fetch(name, None) or {}
    if i in {1528, 2794, 3782, 5698}:
        # These records have identity data but no reliable therapeutic sections.
        family = {1528: "Ferrous Compounds", 2794: "Ferrous Compounds",
                  3782: "Calcium Compounds", 5698: "Magnesium Compounds"}[i]
        definition, info = mesh(family)
        definition.update(summary=title + ". " + definition["summary"],
                          monograph_source="PubChem / NIH / NLM MeSH")
        return definition, dict(cid=cid, title=title, descriptor=info["mesh"])
    for field in FIELDS:
        if data.get(field):
            # Discard combination-product instructions. Never infer a standalone dose.
            data[field] = "\n".join(t for t in re.split(r"(?<=\.)\s+|\n", data[field])
                                    if not re.search(r"combination|co-formulat|fixed[- ]dose|"
                                                     r"combined with|marketed with|coadministered|"
                                                     r"co-administered|formulated with", t, re.I)) or None
    if not data.get("summary") or len(data["summary"]) < 25:
        mechanism = get_json(f"{NIH}/pug_view/data/compound/{cid}/JSON?heading=Pharmacology%20and%20Biochemistry")
        sections = methods["extract_sections"](mechanism.get("Record", {}).get("Section", []))
        for h, texts in sections:
            if h.endswith("mechanism of action"):
                standalone = [t for t in texts if not re.search("combination|combined with", t, re.I)]
                if standalone:
                    data["summary"] = standalone[0]
                    break
    if not data.get("summary") or len(data["summary"]) < 25:
        data["summary"] = f"{title}. PubChem compound identifier: {cid}."
    data["monograph_source"] = "PubChem / NIH"
    return data, dict(cid=cid, title=title)


def resolve(pair):
    r, reason = pair
    data, meta = resolve_fda(r)
    if not data:
        data, meta = pubchem(r)
    return r, reason, data, meta


REPORT = OUTPUT / "single_ingredient_audit.json"


def fingerprint(row):
    return hashlib.sha256(json.dumps([row[k] for k in FIELDS]).encode()).hexdigest()


def apply(refresh):
    previous = json.loads(REPORT.read_text()) if REPORT.exists() else {}
    cases = [(r, why) for r, why in candidates(previous)
             if refresh or previous.get(str(r["ingredient_id"]), {}).get("after") != fingerprint(r)]
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(resolve, cases))
    updates = []
    for r, reason, data, meta in results:
        iid = r["ingredient_id"]
        if not data or not data["summary"]:
            raise ValueError(f"No verified source for {iid} {r['name']}")
        entry = dict(name=r["name"], reason=reason, before=fingerprint(r), **meta)
        prior = previous.get(str(iid), {})
        if prior.get("after") == entry["before"]:
            entry["before"] = prior["before"]
        previous[str(iid)] = entry
        if not reason:
            continue
        for k in FIELDS:
            text = data.get(k)
            if text and len(text) > 3600:
                end = text.rfind(". ", 0, 3600)
                if end > 200:
                    text = text[:end + 1]
            data[k] = text
        entry["after"] = fingerprint(data)
        if entry["after"] != fingerprint(r):
            updates.append((iid, data))
    with sqlite3.connect(OUTPUT / "dawaa.db") as db:
        db.execute("ATTACH DATABASE ? AS app", (str(OUTPUT / "dawaa_en.db"),))
        assignments = ", ".join(k + "=?" for k in FIELDS)
        for iid, d in updates:
            args = [d[k] for k in FIELDS] + [d["monograph_source"], d.get("last_reviewed"), iid]
            for sql in (
                f"UPDATE ingredient_monographs SET {assignments}, monograph_source=?, last_reviewed=? "
                "WHERE ingredient_id=? AND lang='en'",
                f"UPDATE app.monographs SET {assignments}, source=?, last_reviewed=?, keywords_json=NULL "
                "WHERE ingredient_id=?",
            ):
                if db.execute(sql, args).rowcount != 1:
                    raise ValueError(f"Missing row for {iid}")
    REPORT.write_text(json.dumps(previous, indent=2, sort_keys=True) + "\n")
    print(f"Changed {len(updates)} English monographs in both databases.")
    print("Run scripts/10_format_monographs_and_keywords.py, then repeat with --audit.")


def audit():
    report = json.loads(REPORT.read_text())
    changed = {int(i): v for i, v in report.items() if v.get("after") and v["after"] != v["before"]}
    raw = {r["ingredient_id"]: r for r in records()}
    if not CHECK.issubset({raw[int(i)]["base"] for i in report}):
        raise ValueError("Incomplete high-frequency review")
    with sqlite3.connect(OUTPUT / "dawaa_en.db") as db:
        db.row_factory = sqlite3.Row
        for i, entry in changed.items():
            if fingerprint(raw[i]) != entry["after"]:
                raise ValueError(f"Raw data changed for {i}")
            m = db.execute("SELECT * FROM monographs WHERE ingredient_id=?", (i,)).fetchone()
            keywords = json.loads(m["keywords_json"] or "{}")
            if not isinstance(keywords, dict) or not any(m[k] for k in FIELDS):
                raise ValueError(f"Invalid monograph for {i}")
            for k in FIELDS[1:]:
                if m[k] and not m[k].startswith("1. "):
                    raise ValueError(f"Unnumbered {k} for {i}")
            if i in INVALID:
                for row in (raw[i], m):
                    if re.search(INVALID[i], " ".join(row[k] or "" for k in FIELDS), re.I):
                        raise ValueError(f"Secondary ingredient in {i}")
            if i in (1079, 821):
                print(entry["name"], entry["set_id"])
                for k in ("summary", "what_it_is_for", "how_to_take", "keywords_json"):
                    print(k, m[k], sep="\n")
    print(f"Fixed {len(changed)} single-ingredient records. All {len(CHECK)} priority drugs checked.")
    for source in ("set_id", "cid", "mesh"):
        print(source, sum(source in e for e in changed.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="Re-evaluate previously repaired sources")
    args = parser.parse_args()
    if args.audit:
        audit()
    else:
        apply(args.refresh)
