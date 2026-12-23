"""Comprehensive read-only clinical safety audit across dawaa_en.db and raw dawaa.db."""
import html
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
OUT_DB = ROOT / "output/dawaa_en.db"
RAW_DB = ROOT / "output/dawaa.db"
REPORT = ROOT.parent / "clinical_safety_audit.md"

MONO_FIELDS = (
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
)

UNIT_COUNT_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?(?:\s*(?:to|-)\s*\d+(?:\.\d+)?)?|one|two|three|four|five|six|eight|ten)\s+"
    r"(?:tablet|tablets|caplet|caplets|capsule|capsules|pill|pills|teaspoon|teaspoons|"
    r"tablespoon|tablespoons|drop|drops|sachet|sachets|suppository|suppositories|"
    r"lozenge|lozenges|ml)\b",
    re.IGNORECASE,
)

UNIT_NO_MASS_RE = re.compile(
    r"\b(?:take|give|administer|exceed|maximum|max|every|up to)\b[^.\n]{0,40}"
    r"\b(?:tablet|tablets|caplet|caplets|capsule|capsules|pill|pills|teaspoon|teaspoons|"
    r"tablespoon|tablespoons|drop|drops|sachet|sachets|suppository|suppositories|lozenge|lozenges|ml)\b",
    re.IGNORECASE,
)

MASS_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|gm|iu|units?)\b", re.IGNORECASE)

HIGH_ALERT_TERMS = [
    ("paracetamol", ["paracetamol", "acetaminophen"]),
    ("aspirin", ["aspirin", "acetylsalicylic"]),
    ("ibuprofen", ["ibuprofen"]),
    ("naproxen", ["naproxen"]),
    ("diclofenac", ["diclofenac"]),
    ("ketorolac", ["ketorolac"]),
    ("methotrexate", ["methotrexate"]),
    ("warfarin", ["warfarin"]),
    ("heparin", ["heparin"]),
    ("enoxaparin", ["enoxaparin"]),
    ("insulin", ["insulin"]),
    ("digoxin", ["digoxin"]),
    ("lithium", ["lithium"]),
    ("colchicine", ["colchicine"]),
    ("potassium chloride", ["potassium chloride"]),
    ("tramadol", ["tramadol"]),
    ("morphine", ["morphine"]),
    ("codeine", ["codeine"]),
    ("amiodarone", ["amiodarone"]),
    ("carbamazepine", ["carbamazepine"]),
    ("phenytoin", ["phenytoin"]),
    ("valproate", ["valproate", "valproic"]),
    ("isotretinoin", ["isotretinoin"]),
    ("amoxicillin", ["amoxicillin"]),
    ("metronidazole", ["metronidazole"]),
]

TRUNC_RE = re.compile(r"(?:\.{3}|[\u2026])\s*$", re.MULTILINE)
CUT_WORD_RE = re.compile(r"\b[a-z]{3,}(?:\.{3}|[\u2026])", re.IGNORECASE)
MID_SENTENCE_RE = re.compile(r"[a-z0-9,;:\-\(]\s*$", re.MULTILINE)

ADULT_12_RE = re.compile(r"\b(?:adults?\s+and\s+children\s+(?:aged\s+)?12\s+years?\s+and\s+(?:over|older)|children\s+12\s+years?\s+and\s+(?:over|older)|aged?\s+12\s+years?\s+and\s+(?:over|older)|adolescents?\s+12\s+years?)\b", re.IGNORECASE)
PED_PROHIBIT_RE = re.compile(r"\b(?:do\s+not\s+use\s+in\s+children|not\s+recommended\s+in\s+(?:children|pediatric)|contraindicated\s+in\s+(?:children|pediatric)|not\s+established\s+in\s+(?:children|pediatric)|not\s+approved\s+in\s+(?:children|pediatric)|not\s+indicated\s+in\s+(?:children|pediatric)|children\s+under\s+\d+\s+years?\s*[:,\-]\s*(?:ask|consult|do\s+not))\b", re.IGNORECASE)

DIRTY_NAME_RE = re.compile(
    r"(\(\s*n\s*/\s*a(?:\s+yet)?\s*\)|\bn\s*/\s*a\s+yet\b|\bundefined\b|\bnull\b|&(amp|lt|gt|quot|apos|#\d+|#x[0-9a-f]+);|\s{2,}|\(\s*\)|\[\s*\]|\(\s*[^\)]*$|^[^(]*\))",
    re.IGNORECASE,
)


def main():
    out = sqlite3.connect(OUT_DB)
    out.row_factory = sqlite3.Row
    raw = sqlite3.connect(RAW_DB)
    raw.row_factory = sqlite3.Row

    # Precompute product strength diversity per ingredient
    ing_strengths = {}
    for row in out.execute(
        """
        SELECT pi.ingredient_id, p.market, p.trade_name, p.route
        FROM product_ingredients pi
        JOIN products p ON p.id = pi.product_id
        """
    ):
        iid = row["ingredient_id"]
        st = ing_strengths.setdefault(iid, {"count": 0, "strengths": set(), "routes": set()})
        st["count"] += 1
        if row["route"]:
            st["routes"].add(row["route"])
        for m in re.findall(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|gm|ml|iu|%)\b", row["trade_name"], re.I):
            st["strengths"].add(re.sub(r"\s+", "", m.lower()))

    monos = out.execute(
        """
        SELECT i.id, i.canonical_name, i.display_name, i.eg_product_count, i.uk_product_count, m.*
        FROM monographs m
        JOIN ingredients i ON i.id = m.ingredient_id
        ORDER BY i.id
        """
    ).fetchall()

    raw_map = {
        r["ingredient_id"]: r
        for r in raw.execute("SELECT * FROM ingredient_monographs WHERE lang = 'en'")
    }

    unit_hazards = []
    unit_no_mass = []
    trunc_records = []
    trunc_by_field = {f: 0 for f in MONO_FIELDS}
    raw_trunc_by_field = {f: 0 for f in MONO_FIELDS}
    ped_adult12_fp = []
    ped_prohibit_fp = []
    preg_caution_issues = []

    for m in monos:
        iid = m["id"]
        dose = m["how_to_take"] or ""
        if UNIT_COUNT_RE.search(dose):
            hits = UNIT_COUNT_RE.findall(dose)
            has_mass = bool(MASS_RE.search(dose))
            st_info = ing_strengths.get(iid, {"count": 0, "strengths": set(), "routes": set()})
            unit_hazards.append((iid, m["display_name"], hits[:5], has_mass, len(st_info["strengths"]), m["eg_product_count"], m["uk_product_count"], dose.replace("\n", " ")[:220]))
            if not has_mass:
                unit_no_mass.append((iid, m["display_name"], hits[:5], len(st_info["strengths"])))

        kws = json.loads(m["keywords_json"] or "{}")
        dose_kws = kws.get("how_to_take", [])
        if "Pediatric Dose" in dose_kws:
            if ADULT_12_RE.search(dose):
                ped_adult12_fp.append((iid, m["display_name"], dose.replace("\n", " ")[:180]))
            if PED_PROHIBIT_RE.search(dose):
                ped_prohibit_fp.append((iid, m["display_name"], dose.replace("\n", " ")[:180]))

        preg = m["pregnancy_breastfeeding"] or ""
        preg_kws = kws.get("pregnancy_breastfeeding", [])
        if re.search(r"\b(?:not safe|avoid|contraindicated|do not use|fetal harm|teratogen)\b", preg, re.I):
            if any(k in ("Compatible", "Low Milk Transfer") for k in preg_kws):
                preg_caution_issues.append((iid, m["display_name"], preg_kws, preg.replace("\n", " ")[:160]))

        raw_row = raw_map.get(iid)
        for f in MONO_FIELDS:
            val = m[f] or ""
            if not val.strip():
                continue
            has_ellipsis = bool(TRUNC_RE.search(val)) or ("..." in val) or ("\u2026" in val)
            has_cut_word = bool(CUT_WORD_RE.search(val))
            last_line = val.strip().split("\n")[-1].strip()
            abrupt = bool(re.search(r"[A-Za-z0-9,;:(\-]$", last_line)) and not last_line.endswith((".", "!", "?", ")"))
            if has_ellipsis or abrupt:
                trunc_by_field[f] += 1
                if f in ("how_to_take", "who_can_cannot_take", "serious_side_effects", "pregnancy_breastfeeding", "interactions", "overdose"):
                    trunc_records.append((iid, m["display_name"], f, has_ellipsis, has_cut_word, abrupt, last_line[-90:]))
            if raw_row:
                rv = raw_row[f] or ""
                if ("..." in rv) or ("\u2026" in rv):
                    raw_trunc_by_field[f] += 1

    # High-alert audit
    high_alert_sections = []
    for label, terms in HIGH_ALERT_TERMS:
        cond = " OR ".join("LOWER(i.canonical_name) LIKE ? OR LOWER(i.display_name) LIKE ?" for _ in terms)
        args = []
        for t in terms:
            args.extend([f"%{t}%", f"%{t}%"])
        rows = out.execute(
            f"""
            SELECT i.id, i.display_name, i.canonical_name, i.eg_product_count, i.uk_product_count,
                   m.how_to_take, m.serious_side_effects, m.who_can_cannot_take, m.pregnancy_breastfeeding, m.source
            FROM monographs m
            JOIN ingredients i ON i.id = m.ingredient_id
            WHERE {cond}
            ORDER BY i.popularity_score DESC, i.id ASC
            LIMIT 4
            """,
            args,
        ).fetchall()
        high_alert_sections.append((label, rows))

    # Combination & route mismatch stats
    combo_count = out.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT product_id FROM product_ingredients GROUP BY product_id HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    combo_with_mono = out.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT pi.product_id
            FROM product_ingredients pi
            JOIN monographs m ON m.ingredient_id = pi.ingredient_id
            GROUP BY pi.product_id
            HAVING (SELECT COUNT(*) FROM product_ingredients x WHERE x.product_id = pi.product_id) > 1
        )
        """
    ).fetchone()[0]
    non_systemic_with_oral_dose = out.execute(
        """
        SELECT COUNT(DISTINCT p.id)
        FROM products p
        JOIN product_ingredients pi ON pi.product_id = p.id
        JOIN monographs m ON m.ingredient_id = pi.ingredient_id
        WHERE p.route IN ('Topical', 'Ophthalmic (Eye)', 'Otic (Ear)', 'Nasal', 'Inhalation', 'Rectal', 'Vaginal', 'Medicated Soap')
          AND m.how_to_take IS NOT NULL
          AND (LOWER(m.how_to_take) LIKE '%oral%' OR LOWER(m.how_to_take) LIKE '%tablet%' OR LOWER(m.how_to_take) LIKE '%capsule%')
        """
    ).fetchone()[0]

    # Dirty products scan across all 51,021 products
    dirty_na_yet = []
    dirty_na = []
    dirty_html = []
    dirty_ws = []
    dirty_brackets = []
    bad_prices = []
    for p in out.execute("SELECT id, market, trade_name, scientific_name, manufacturer, price_egp FROM products"):
        pid, mkt, tn, sci, mfr, price = p["id"], p["market"], p["trade_name"] or "", p["scientific_name"] or "", p["manufacturer"] or "", p["price_egp"]
        if re.search(r"\(\s*n\s*/\s*a\s+yet\s*\)|\bn\s*/\s*a\s+yet\b", tn, re.I):
            dirty_na_yet.append((pid, mkt, tn))
        elif re.search(r"\(\s*n\s*/\s*a\s*\)", tn, re.I):
            dirty_na.append((pid, mkt, tn))
        if re.search(r"&(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-f]+);", tn + " " + sci + " " + mfr, re.I):
            dirty_html.append((pid, mkt, tn, mfr))
        if "  " in tn or "\t" in tn or tn != tn.strip():
            dirty_ws.append((pid, mkt, tn))
        if tn.count("(") != tn.count(")") or "()" in tn or "[]" in tn:
            dirty_brackets.append((pid, mkt, tn))
        if price is not None and (price < 0 or price == 0 or price > 1000000):
            bad_prices.append((pid, mkt, tn, price))

    lines = [
        "# Dawaa v1.0.2+3 Clinical Safety Audit Report",
        "",
        "Generated automatically by `data_pipeline/scripts/14_clinical_safety_audit.py` across all **2,425** monographs and **51,021** products in `dawaa_en.db` (cross-checked against raw `dawaa.db`).",
        "",
        "## Executive Summary",
        "",
        "| Category | Count |",
        "|---|---|",
        f"| Total monographs audited | {len(monos):,} |",
        f"| Total products audited | 51,021 |",
        f"| Unit-count dosing mentions (`tablet`, `capsule`, `ml`, etc.) | {len(unit_hazards):,} |",
        f"| Unit-count dosing mentions with NO `mg`/`mcg`/`g`/`IU` mass unit in `how_to_take` | {len(unit_no_mass):,} |",
        f"| Truncated/abrupt monograph fields (`...`, ellipsis, missing period) | {sum(trunc_by_field.values()):,} |",
        f"| Raw `dawaa.db` fields already containing `...` or ellipsis | {sum(raw_trunc_by_field.values()):,} |",
        f"| False-positive `Pediatric Dose` on `adults and children 12+` | {len(ped_adult12_fp):,} |",
        f"| False-positive `Pediatric Dose` on prohibition/exclusion wording | {len(ped_prohibit_fp):,} |",
        f"| Pregnancy/lactation caution-vs-safe badge conflicts | {len(preg_caution_issues):,} |",
        f"| Multi-ingredient combo products (with >=1 linked monograph) | {combo_count:,} ({combo_with_mono:,} with monograph) |",
        f"| Non-systemic products linked to monographs mentioning oral/tablet dosing | {non_systemic_with_oral_dose:,} |",
        f"| Dirty product names containing `(N/A YET)` | {len(dirty_na_yet):,} |",
        f"| Dirty product names containing `(N/A)` | {len(dirty_na):,} |",
        f"| Products/manufacturers/ingredients with HTML entities | {len(dirty_html):,} |",
        f"| Product names with double/leading/trailing whitespace | {len(dirty_ws):,} |",
        f"| Product names with unbalanced/empty brackets | {len(dirty_brackets):,} |",
        f"| Products with negative, zero, or >1,000,000 EGP price | {len(bad_prices):,} |",
        "",
        "## 1. Unit-Count Dosing Hazards",
        "",
        f"Flagged **{len(unit_hazards)}** monographs mentioning unit counts in `how_to_take` (**{len(unit_no_mass)}** without any mass unit `mg`/`mcg`/`g`/`IU` in `how_to_take`).",
        "",
        "### Monographs with Unit Counts & No Mass Unit (Highest Risk)",
        "",
        "| ID | Ingredient | Unit Mentions | Distinct Product Strengths | EG / UK |",
        "|---|---|---|---|---|",
    ]
    for iid, name, hits, n_str in unit_no_mass[:60]:
        lines.append(f"| {iid} | {name} | {', '.join(hits)} | {n_str} | - |")
    if len(unit_no_mass) > 60:
        lines.append(f"| ... | ({len(unit_no_mass) - 60} more omitted) | | | |")

    lines.extend([
        "",
        "### Sample Unit-Count Mentions (All Flagged, Top 40)",
        "",
        "| ID | Ingredient | Mass Unit Present | Strengths | Hits | Snippet |",
        "|---|---|---|---|---|---|",
    ])
    for iid, name, hits, has_mass, n_str, eg_c, uk_c, snip in unit_hazards[:40]:
        clean_snip = snip.replace("|", "/")
        lines.append(f"| {iid} | {name} | {'Yes' if has_mass else 'NO'} | {n_str} | {', '.join(hits[:3])} | {clean_snip} |")

    lines.extend([
        "",
        "## 2. High-Alert Drug Sanity Audit",
        "",
    ])
    for label, rows in high_alert_sections:
        lines.append(f"### {label.title()}")
        if not rows:
            lines.append("- No monograph matched.")
            lines.append("")
            continue
        for r in rows:
            d = (r["how_to_take"] or "(none)").replace("\n", " / ")
            w = (r["serious_side_effects"] or "(none)").replace("\n", " / ")
            c = (r["who_can_cannot_take"] or "(none)").replace("\n", " / ")
            p = (r["pregnancy_breastfeeding"] or "(none)").replace("\n", " / ")
            lines.append(f"- **[{r['id']}] {r['display_name']}** (`{r['source']}`, EG={r['eg_product_count']}, UK={r['uk_product_count']})")
            lines.append(f"  - Dosage: {d[:360]}")
            lines.append(f"  - Warnings: {w[:280]}")
            lines.append(f"  - Contraindications: {c[:240]}")
            lines.append(f"  - Pregnancy/Lactation: {p[:240]}")
        lines.append("")

    lines.extend([
        "## 3. Truncated Clinical Text",
        "",
        "Truncation source analysis: `data_pipeline/scripts/10_format_monographs_and_keywords.py` (`trim_long_sentence`, `max_len=210`) and `04_fetch_monographs.py` (`clean_fda_text`, `max_chars=1400`) / `07_fill_non_fda_pubchem.py` (`clean_text`, `max_chars=1300`) truncate text with `...`. Flutter `monograph_view.dart` renders full strings without `maxLines` truncation.",
        "",
        "| Field | `dawaa_en.db` Truncated/Abrupt | Raw `dawaa.db` Contains `...` |",
        "|---|---|---|",
    ])
    for f in MONO_FIELDS:
        lines.append(f"| `{f}` | {trunc_by_field[f]} | {raw_trunc_by_field[f]} |")

    lines.extend([
        "",
        "Sample safety-critical truncated endings (first 25):",
        "",
    ])
    for iid, name, f, he, hcw, ab, tail in trunc_records[:25]:
        lines.append(f"- `[{iid}] {name}` (`{f}`): ellipsis={he}, cut_word={hcw}, abrupt={ab} -> `...{tail}`")

    lines.extend([
        "",
        "## 4. Misleading / Inverted Automated Badges",
        "",
        f"- **`Pediatric Dose` on `adults and children 12+`:** {len(ped_adult12_fp)} monographs",
    ])
    for iid, name, snip in ped_adult12_fp[:20]:
        lines.append(f"  - `[{iid}] {name}`: {snip}")
    lines.append(f"- **`Pediatric Dose` on prohibition/exclusion wording:** {len(ped_prohibit_fp)} monographs")
    for iid, name, snip in ped_prohibit_fp[:20]:
        lines.append(f"  - `[{iid}] {name}`: {snip}")
    lines.append(f"- **Pregnancy/lactation caution-vs-safe badge conflicts:** {len(preg_caution_issues)} monographs")
    for iid, name, kws, snip in preg_caution_issues[:20]:
        lines.append(f"  - `[{iid}] {name}` ({kws}): {snip}")

    lines.extend([
        "",
        "## 5. Combination-Product & Route-Mismatch Hazards",
        "",
        f"- Multi-ingredient products: **{combo_count:,}** (**{combo_with_mono:,}** with at least one linked monograph).",
        f"- Non-systemic route products linked to monographs mentioning oral/tablet/capsule dosing: **{non_systemic_with_oral_dose:,}**.",
        "",
        "## 6. Dirty Scraped Product Strings & Data Anomalies",
        "",
        f"- `(N/A YET)` in `trade_name`: **{len(dirty_na_yet):,}**",
    ])
    for pid, mkt, tn in dirty_na_yet[:25]:
        lines.append(f"  - `[{pid}] ({mkt}) {tn}`")
    lines.append(f"- `(N/A)` in `trade_name`: **{len(dirty_na):,}**")
    for pid, mkt, tn in dirty_na[:25]:
        lines.append(f"  - `[{pid}] ({mkt}) {tn}`")
    lines.append(f"- HTML entities: **{len(dirty_html):,}**")
    for pid, mkt, tn, mfr in dirty_html[:15]:
        lines.append(f"  - `[{pid}] ({mkt}) {tn}` | `{mfr}`")
    lines.append(f"- Excess whitespace in `trade_name`: **{len(dirty_ws):,}**")
    lines.append(f"- Unbalanced/empty brackets in `trade_name`: **{len(dirty_brackets):,}**")
    lines.append(f"- Bad EGP prices (<=0 or >1,000,000): **{len(bad_prices):,}**")
    for pid, mkt, tn, pr in bad_prices[:20]:
        lines.append(f"  - `[{pid}] ({mkt}) {tn}` -> EGP {pr}")

    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out.close()
    raw.close()


if __name__ == "__main__":
    main()
