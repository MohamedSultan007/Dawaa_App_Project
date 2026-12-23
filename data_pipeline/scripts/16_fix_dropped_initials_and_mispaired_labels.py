"""Idempotent cleanup for dropped leading letters and mispaired/homeopathic FDA labels (DB v7)."""
from collections import Counter
import gzip
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
OUT_DB = ROOT / "output/dawaa_en.db"
ASSET_GZ = ROOT.parent / "dawaa_app/assets/db/dawaa_en.db.gz"
AUDIT_MD = ROOT.parent / "clinical_safety_audit.md"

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

SECTION_LIMITS = (
    "what_it_is_for",
    "how_to_take",
    "missed_dose",
    "who_can_cannot_take",
    "pregnancy_breastfeeding",
    "common_side_effects",
    "serious_side_effects",
    "interactions",
    "food_alcohol",
    "overdose",
)

VERIFY_LABEL_LINE = (
    "1. Verify indication-specific dosing and administration route against "
    "official prescribing guidelines (EDA / UK BNF)."
)

# Verified boundary-anchored single-word dropped-initial restorations (exact TitleCase match).
WORD_MAP = {
    "Abor": "Labor",
    "Aclitaxel": "Paclitaxel",
    "Actic": "Lactic",
    "Adoterate": "Gadoterate",
    "Ajor": "Major",
    "Ale": "Male",
    "Alignancy": "Malignancy",
    "Alproate": "Valproate",
    "Alproic": "Valproic",
    "Alsalazide": "Balsalazide",
    "Ardiac": "Cardiac",
    "Ardive": "Tardive",
    "Arenteral": "Parenteral",
    "Artridge": "Cartridge",
    "Asal": "Nasal",
    "Ased": "Based",
    "Astrointestinal": "Gastrointestinal",
    "Atal": "Fatal",
    "Bnormal": "Abnormal",
    "Btain": "Obtain",
    "Buprofen": "Ibuprofen",
    "Chistosomiasis": "Schistosomiasis",
    "Cidifying": "Acidifying",
    "Cosapent": "Icosapent",
    "Ctivation": "Activation",
    "Cute": "Acute",
    "Cyclovir": "Acyclovir",
    "Dminister": "Administer",
    "Dministered": "Administered",
    "Dministration": "Administration",
    "Drenal": "Adrenal",
    "Econstitute": "Reconstitute",
    "Ecreases": "Decreases",
    "Ediatrics": "Pediatrics",
    "Efer": "Refer",
    "Efore": "Before",
    "Eizures": "Seizures",
    "Elayed": "Delayed",
    "Emales": "Females",
    "Enous": "Venous",
    "Eonatal": "Neonatal",
    "Epatotoxicity": "Hepatotoxicity",
    "Eperidine": "Meperidine",
    "Ephalexin": "Cephalexin",
    "Epressant": "Depressant",
    "Epression": "Depression",
    "Erebrovascular": "Cerebrovascular",
    "Erforations": "Perforations",
    "Eriatric": "Geriatric",
    "Erify": "Verify",
    "Eriodically": "Periodically",
    "Eripheral": "Peripheral",
    "Ermatologic": "Dermatologic",
    "Erotonin": "Serotonin",
    "Erpes": "Herpes",
    "Ersistence": "Persistence",
    "Eurologic": "Neurologic",
    "Europsychiatric": "Neuropsychiatric",
    "Ew": "New",
    "Extroamphetamine": "Dextroamphetamine",
    "Ffects": "Effects",
    "Fter": "After",
    "Harmacy": "Pharmacy",
    "Hen": "When",
    "Herapy": "Therapy",
    "Here": "There",
    "Holelithiasis": "Cholelithiasis",
    "Hree": "Three",
    "Hrombocytopenia": "Thrombocytopenia",
    "Hromboembolic": "Thromboembolic",
    "Hyroid": "Thyroid",
    "Hytonadione": "Phytonadione",
    "Iabetic": "Diabetic",
    "Iarrhea": "Diarrhea",
    "Ibrosing": "Fibrosing",
    "Iclofenac": "Diclofenac",
    "Ildenafil": "Sildenafil",
    "Imercaprol": "Dimercaprol",
    "Inc": "Zinc",
    "Iologics": "Biologics",
    "Ipodystrophy": "Lipodystrophy",
    "Irrhosis": "Cirrhosis",
    "Isk": "Risk",
    "Isks": "Risks",
    "Istory": "History",
    "Ithdrawal": "Withdrawal",
    "Itroglycerin": "Nitroglycerin",
    "Ivalproex": "Divalproex",
    "Iver": "Liver",
    "Kin": "Skin",
    "Labellar": "Glabellar",
    "Lbuterol": "Albuterol",
    "Lderly": "Elderly",
    "Leeding": "Bleeding",
    "Lkalinizing": "Alkalinizing",
    "Lood": "Blood",
    "Ltraviolet": "Ultraviolet",
    "Luid": "Fluid",
    "Mbryo": "Embryo",
    "Minoglutethimide": "Aminoglutethimide",
    "Mmune": "Immune",
    "Naphylactic": "Anaphylactic",
    "Naphylaxis": "Anaphylaxis",
    "Ncidents": "Incidents",
    "Ncreased": "Increased",
    "Ndividualization": "Individualization",
    "Ndividualize": "Individualize",
    "Ndophthalmitis": "Endophthalmitis",
    "Nfertility": "Infertility",
    "Nfusion": "Infusion",
    "Ngioedema": "Angioedema",
    "Nhalation": "Inhalation",
    "Nstill": "Instill",
    "Nteracting": "Interacting",
    "Ntiglaucoma": "Antiglaucoma",
    "Oagulation": "Coagulation",
    "Odium": "Sodium",
    "Ognitive": "Cognitive",
    "Omnolence": "Somnolence",
    "Ompetition": "Competition",
    "Ongestive": "Congestive",
    "Onotherapy": "Monotherapy",
    "Onvalvular": "Nonvalvular",
    "Oremifene": "Toremifene",
    "Orepinephrine": "Norepinephrine",
    "Orrect": "Correct",
    "Ot": "Not",
    "Otassium": "Potassium",
    "Pinal": "Spinal",
    "Pinephrine": "Epinephrine",
    "Pioid": "Opioid",
    "Pioids": "Opioids",
    "Radyarrhythmia": "Bradyarrhythmia",
    "Ream": "Cream",
    "Remedicate": "Premedicate",
    "Rolongation": "Prolongation",
    "Ron": "Iron",
    "Rothrombotic": "Prothrombotic",
    "Someprazole": "Esomeprazole",
    "Ssess": "Assess",
    "Ssessments": "Assessments",
    "Sychiatric": "Psychiatric",
    "Tarting": "Starting",
    "Terine": "Uterine",
    "Ther": "Other",
    "Udden": "Sudden",
    "Uicidal": "Suicidal",
    "Uicidality": "Suicidality",
    "Ulfites": "Sulfites",
    "Ulmonary": "Pulmonary",
    "Uman": "Human",
    "Upivacaine": "Bupivacaine",
    "Ursing": "Nursing",
    "Utalbital": "Butalbital",
    "Wenty": "Twenty",
    "Xcess": "Excess",
    "Xposures": "Exposures",
    "Ydroxyurea": "Hydroxyurea",
    "Yelosuppression": "Myelosuppression",
    "Ymphopenia": "Lymphopenia",
    "Ymptoms": "Symptoms",
    "Ypertension": "Hypertension",
    "Ypernatremia": "Hypernatremia",
    "Ypocortisolism": "Hypocortisolism",
    "Ypoglycemia": "Hypoglycemia",
    "Ypotension": "Hypotension",
    "Ypothyroidism": "Hypothyroidism",
    "Ytopenias": "Cytopenias",
    "Ensory": "Sensory",
}

BOUNDARY = r"(?:^|\n\d+\.\s+|Boxed Warning:\s*|:\s+|[.!?]\s+)"

# Phrase-level contextual rules (checked before single-word map; avoid false hits on pronouns/etc.).
CONTEXT_RULES = [
    (
        re.compile(r"(?<![Nn])(\bever\s+share\b)", re.I),
        lambda m: ("Never" if m.group(1)[0].isupper() else "never") + m.group(1)[4:],
        "ever share -> Never share",
    ),
    (
        re.compile(rf"({BOUNDARY})(Ife)([- ][Tt]hreatening)"),
        lambda m: m.group(1) + "Life" + m.group(3),
        "Ife-threatening -> Life-threatening",
    ),
    (
        re.compile(rf"({BOUNDARY})(Atch)(?=\s+for\b)"),
        lambda m: m.group(1) + "Watch",
        "Atch for -> Watch for",
    ),
    (
        re.compile(rf"({BOUNDARY})(Issue)(?=\s+(?:necrosis|ischemia|Ischemia)\b)"),
        lambda m: m.group(1) + "Tissue",
        "Issue necrosis/ischemia -> Tissue",
    ),
    (
        re.compile(rf"({BOUNDARY})(Ay)(?=\s+1:)"),
        lambda m: m.group(1) + "Day",
        "Ay 1: -> Day 1:",
    ),
    (
        re.compile(
            rf"({BOUNDARY})(Ay)(?=\s+(?:cause|be|result|occur|increase|decrease|lead|produce|"
            r"interfere|potentiate|enhance|reduce|require|have|also|not|exacerbate)\b)"
        ),
        lambda m: m.group(1) + "May",
        "Ay <verb> -> May <verb>",
    ),
    (
        re.compile(rf"({BOUNDARY})(E)(?=\s+prepared\b)"),
        lambda m: m.group(1) + "Be",
        "E prepared -> Be prepared",
    ),
    (
        re.compile(rf"({BOUNDARY})(Se)(?=\s+(?:the|caution|with|of|in|only)\b)"),
        lambda m: m.group(1) + "Use",
        "Se <word> -> Use <word>",
    ),
    (
        re.compile(
            rf"({BOUNDARY})(Ee)(?=\s+(?:full|the|Table|section|prescribing|clinical|"
            r"warnings|also|FPI|Medication|Patient)\b)"
        ),
        lambda m: m.group(1) + "See",
        "Ee <word> -> See <word>",
    ),
    (
        re.compile(
            rf"({BOUNDARY})(Or)(?=\s+(?:topical|most|dapsone|intranasal|All|all|History|"
            r"i\s+ntravenous|intravenous|subcutaneous|Status|intramuscular|oral|external|"
            r"ophthalmic|rectal|vaginal|nasal|inhalation|patients|adults|adult|children|"
            r"mild|severe|moderate|acute|chronic|maintenance|initial|prophylaxis|prevention|"
            r"treatment|relief|use|full|more|best|injection|infusion|doses|Conditioning|"
            r"IM|IV|SC)\b)"
        ),
        lambda m: m.group(1) + "For",
        "Or <context> -> For <context>",
    ),
    (
        re.compile(
            rf"({BOUNDARY})(He)(?=\s+(?:types|effects|oral|half-life|symptoms|interaction|"
            r"common|expected|maintenance|maximum|highest|adverse|signs|risks|toxic|"
            r"elimination|lethal|recommended|usual|initial|safety|efficacy|most|following|"
            r"use|risk|drug|tablet|capsule|patient|treatment|starting|daily|adult|pediatric|"
            r"total|active|first|second|mean|serum|plasma|effect|onset|peak|duration|"
            r"long-term|dose|dosage|incidence|clinical|concomitant|majority|primary|"
            r"physician|infusion|injection|amount|rate|concentration|presence|absence|"
            r"development|time|frequency|nature|severity|number|body|blood|liver|kidney|"
            r"renal|hepatic|cardiac|pulmonary|central|peripheral|mechanism|exact|optimal|"
            r"minimum|average|normal|abnormal|ability|potential|extent|degree|possibility|"
            r"occurrence|combination|administration|discontinuation|concurrent|prolonged|"
            r"chronic|acute|rapid|slow|low|high|lower|higher|upper|greater|less|same|"
            r"other|only|entire|whole|main|major|minor|specific|general|appropriate|"
            r"underlying|resulting|associated|reported|observed|studied|documented|"
            r"pharmacokinetic|therapeutic|inactive|geriatric|elderly|pregnant|nursing|"
            r"female|male|human|animal)\b)"
        ),
        lambda m: m.group(1) + "The",
        "He <noun/adj> -> The <noun/adj>",
    ),
    (
        re.compile(
            rf"({BOUNDARY})(N)(?=\s+(?:a\s+\d|multiple\s+clinical|adults|patients|"
            r"children|pediatric|general|clinical|elderly)\b)"
        ),
        lambda m: m.group(1) + "In",
        "N <prep-obj> -> In <prep-obj>",
    ),
    (
        re.compile(rf"({BOUNDARY})(Nd)\s+ication\s+D\s+o\s+s\s+e\b"),
        lambda m: m.group(1) + "Indication Dose",
        "Nd ication D o s e -> Indication Dose",
    ),
    (
        re.compile(rf"({BOUNDARY})(Nd)(?=\s+Stage\b)"),
        lambda m: m.group(1) + "End",
        "Nd Stage -> End Stage",
    ),
    (
        re.compile(rf"({BOUNDARY})(Lla)(?=\s+is\b)"),
        lambda m: m.group(1) + "Ella",
        "Lla is -> Ella is",
    ),
    (
        re.compile(rf"({BOUNDARY})I\s+f\b"),
        lambda m: m.group(1) + "If",
        "I f -> If",
    ),
    (
        re.compile(rf"({BOUNDARY})I\s+nsomnia\b"),
        lambda m: m.group(1) + "Insomnia",
        "I nsomnia -> Insomnia",
    ),
    (
        re.compile(rf"({BOUNDARY})G\s+astrointestinal\b"),
        lambda m: m.group(1) + "Gastrointestinal",
        "G astrointestinal -> Gastrointestinal",
    ),
    (
        re.compile(r"\bi\s+ntravenous\s+u\s+se\b"),
        lambda _: "intravenous use",
        "i ntravenous u se -> intravenous use",
    ),
    (
        re.compile(r"\bEM\s+1\.3%\b"),
        lambda _: "DICLOFENAC EPOLAMINE TOPICAL SYSTEM 1.3%",
        "EM 1.3% -> DICLOFENAC EPOLAMINE TOPICAL SYSTEM 1.3%",
    ),
    (
        re.compile(rf"({BOUNDARY})(Ll)(?=-Cause\b)"),
        lambda m: m.group(1) + "All",
        "Ll-Cause -> All-Cause",
    ),
    (
        re.compile(rf"({BOUNDARY})(Nti)(?=-metreleptin\b)"),
        lambda m: m.group(1) + "Anti",
        "Nti-metreleptin -> Anti-metreleptin",
    ),
    (
        re.compile(rf"({BOUNDARY})([A-Z][a-z]{{1,22}})\b"),
        None,  # Handled via WORD_MAP
        "WORD_MAP",
    ),
]

# Real BNF prescription drugs/vaccines contaminated with bogus FDA homeopathic labels.
HOMEOPATHIC_CONTAMINATED_IDS = [
    90,    # Senna
    116,   # Hamamelis
    400,   # Nicotinic acid
    507,   # Simple
    626,   # Oxitriptan
    1038,  # Quinine hydrochloride
    1129,  # Potassium iodate
    1209,  # Parathyroid hormone
    1251,  # Diethylstilbestrol
    1312,  # Yohimbine hydrochloride
    1375,  # Arsenic
    1559,  # Lenograstim
    1617,  # Magnesium aspartate
    1620,  # Magnesium orotate
    1625,  # Sodium dihydrogen phosphate dihydrate
    1687,  # Cystine
    1708,  # Ademetionine
    2030,  # Phenylbutazone
    2180,  # Acetylcholine chloride
    2389,  # Hexachlorophene
    2416,  # Human papillomavirus (Type 6,11,16,18)
    2418,  # Shingles (H/Z)
    2427,  # Respiratory Syncytial Virus (RSV)
    2431,  # Cholera
    2438,  # Rubella
    2440,  # Typhoid
    2441,  # Yellow fever
    4773,  # Colchicum
]


def load_remediation_helpers():
    """Import keyword helpers cleanly from script 15."""
    spec = importlib.util.spec_from_file_location(
        "s15", ROOT / "scripts/15_clinical_safety_remediation.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lexicons, orig_dose_extractor = mod.load_script10_lexicons()
    return mod.extract_keywords_safe, lexicons, orig_dose_extractor


def restore_dropped_initials(text, iid, counts, samples):
    if not text:
        return text
    out = text

    if iid == 359 and re.match(r"^Ase\s+®", out):
        out = re.sub(r"^Ase\s+®", "Tenecteplase", out, count=1)
        counts["Ase ® -> Tenecteplase"] += 1
        samples.setdefault("Ase ® -> Tenecteplase", f"[{iid}] Tenecteplase...")

    for pat, repl, label in CONTEXT_RULES:
        if label == "WORD_MAP":
            def _map_repl(m):
                prefix, word = m.group(1), m.group(2)
                if word in WORD_MAP:
                    fixed = WORD_MAP[word]
                    key = f"{word} -> {fixed}"
                    counts[key] += 1
                    if key not in samples:
                        s = max(0, m.start() - 6)
                        e = min(len(out), m.end() + 36)
                        samples[key] = f"[{iid}] {out[s:e].replace(chr(10), ' ')}"
                    return prefix + fixed
                return m.group(0)
            out = pat.sub(_map_repl, out)
        else:
            def _ctx_repl(m, _repl=repl, _label=label):
                new_seg = _repl(m)
                old_seg = m.group(0)
                if new_seg != old_seg:
                    # Record exact token transition
                    tok_old = old_seg.lstrip("\n0123456789.:!? ").strip()
                    tok_new = new_seg.lstrip("\n0123456789.:!? ").strip()
                    if _label == "WORD_MAP":
                        key = f"{tok_old} -> {tok_new}"
                    else:
                        key = f"{tok_old} -> {tok_new}"
                    counts[key] += 1
                    if key not in samples:
                        s = max(0, m.start() - 4)
                        e = min(len(out), m.end() + 36)
                        samples[key] = f"[{iid}] {out[s:e].replace(chr(10), ' ')}"
                return new_seg
            out = pat.sub(_ctx_repl, out)

    return out


def renumber_lines(lines):
    cleaned = [re.sub(r"^\d+\.\s*", "", ln).strip() for ln in lines if ln and ln.strip()]
    if not cleaned:
        return None
    return "\n".join(f"{i}. {ln}" for i, ln in enumerate(cleaned, 1))


def strip_butalbital_text(text, replacement_name, drop_barbiturate_only=True):
    if not text:
        return text
    out = text
    # Replace full combo-product strings first.
    combo_pats = [
        r"\bButalbital,\s*Acetaminophen,\s*Caffeine,\s*and\s*Codeine\s*Phosphate\s*Capsules\b",
        r"\bButalbital,\s*Acetaminophen,\s*Caffeine,\s*and\s*Codeine\s*Phosphate\s*Capsule\b",
        r"\bcombination\s+of\s+Butalbital,\s*Acetaminophen,\s*Caffeine,\s*and\s*Codeine\s*Phosphate\s*Capsules\s+or\s+with\s+butalbital\s+alone\b",
        r"\bcodeine\s+in\s+combination\s+with\s+butalbital,\s*acetaminophen,\s*and\s*caffeine\s+is\s+a\s+Schedule\s+III\s+controlled\s+substance\.?",
        r"\bbutalbital,\s*aspirin,\s*and\s*caffeine\s*capsules\b",
        r"\bbutalbital,\s*aspirin,\s*and\s*caffeine\b",
    ]
    for pat in combo_pats:
        out = re.sub(pat, replacement_name, out, flags=re.I)

    out = re.sub(r"\baspirin,\s*caffeine,\s*or\s*butalbital\b", "aspirin or caffeine", out, flags=re.I)
    out = re.sub(r"\baspirin,\s*caffeine,\s*and\s*barbiturates\b", "aspirin and caffeine", out, flags=re.I)

    # Filter out lines that are exclusively about butalbital / barbiturates / tension-headache combo framing.
    raw_lines = [re.sub(r"^\d+\.\s*", "", ln).strip() for ln in out.split("\n") if ln.strip()]
    kept = []
    for ln in raw_lines:
        low = ln.lower()
        if drop_barbiturate_only and (
            "a barbiturate" in low
            or "acute barbiturate poisoning" in low
            or "butalbital is habit-forming" in low
            or "attributable mainly to its barbiturate component" in low
            or "cns effects of butalbital" in low
        ):
            continue
        # Remove any stray remaining mentions safely.
        ln = re.sub(r"\bbutalbital\b[,\s]*(?:and\s*)?", "", ln, flags=re.I)
        ln = re.sub(r"\bbarbiturates?\b[,\s]*(?:and\s*)?", "", ln, flags=re.I)
        ln = re.sub(r"\bnon-barbiturate\s+", "", ln, flags=re.I)
        ln = re.sub(r"\s{2,}", " ", ln).strip()
        ln = re.sub(r"\s+([,.;:])", r"\1", ln)
        if ln and ln[0].islower():
            ln = ln[0].upper() + ln[1:]
        if ln:
            kept.append(ln)
    return renumber_lines(kept)


def fix_mispaired_monographs(row_dict, display_name):
    iid = row_dict["ingredient_id"]
    changes = []

    if iid == 2020:  # Diclofenac sodium
        row_dict["summary"] = (
            "Diclofenac sodium is a nonsteroidal anti-inflammatory drug (NSAID) "
            "available in oral, injectable, rectal, topical, and ophthalmic formulations "
            "for pain and inflammation."
        )
        row_dict["what_it_is_for"] = (
            "1. Diclofenac sodium is a nonsteroidal anti-inflammatory drug (NSAID) indicated "
            "for the relief of pain and inflammatory conditions (such as osteoarthritis, "
            "rheumatoid arthritis, and acute pain), depending on the formulation and route.\n"
            "2. Verify exact approved indications for this specific formulation against "
            "official prescribing guidelines (EDA / UK BNF)."
        )
        row_dict["how_to_take"] = (
            "1. Diclofenac sodium is supplied in oral (tablets/capsules), injectable (IM/IV), "
            "rectal, topical, and ophthalmic formulations; dosing varies strictly by route and indication.\n"
            "2. Verify exact mg dose and route-specific maximum daily limit against official "
            "prescribing guidelines (EDA / UK BNF); use the lowest effective dose for the shortest duration."
        )
        for col in ("serious_side_effects", "who_can_cannot_take", "pregnancy_breastfeeding", "interactions"):
            val = row_dict.get(col)
            if val:
                val = re.sub(r"\bDiclofenac\s+sodium\s+topical\s+solution\b", "Diclofenac sodium", val)
                val = re.sub(r"\bdiclofenac\s+sodium\s+topical\s+solution\b", "diclofenac sodium", val)
                row_dict[col] = val
        changes.append("Replaced topical knee solution label with route-neutral diclofenac sodium guidance")

    elif iid == 1061:  # Insulin human
        row_dict["summary"] = (
            "Human insulin is indicated to improve glycemic control in patients with diabetes mellitus."
        )
        row_dict["what_it_is_for"] = (
            "1. Human insulin is indicated to improve glycemic control in adults and pediatric "
            "patients with diabetes mellitus.\n"
            "2. Formulations include short-acting (regular), intermediate-acting (NPH), and "
            "premixed preparations with distinct onset, peak, and duration profiles; verify "
            "the exact formulation and indication against official prescribing guidelines (EDA / UK BNF)."
        )
        row_dict["how_to_take"] = (
            "1. Human insulin is supplied primarily as subcutaneous/IV injectable formulations "
            "with distinct onset and duration profiles (short-acting/regular, intermediate-acting/NPH, premixed).\n"
            "2. Individualize dose strictly based on blood glucose monitoring, formulation, meal pattern, "
            "and official prescribing guidelines (EDA / UK BNF).\n"
            "3. Monitor closely for hypoglycemia; never share pens or syringes between patients, "
            "even if the needle is changed."
        )
        row_dict["common_side_effects"] = (
            "1. Hypoglycemia is the most common adverse reaction associated with human insulin.\n"
            "2. Local injection-site reactions (erythema, swelling, lipodystrophy, or localized "
            "cutaneous amyloidosis) may also occur; rotate injection sites regularly."
        )
        row_dict["serious_side_effects"] = (
            "1. Severe, life-threatening hypoglycemia may occur; increase blood glucose monitoring "
            "when changing insulin type, dose, meal pattern, or physical activity.\n"
            "2. Hypokalemia may occur and can be life-threatening if untreated; monitor serum "
            "potassium in patients at risk.\n"
            "3. Hypersensitivity reactions, including anaphylaxis, can occur with human insulin products.\n"
            "4. Never share insulin pens or syringes between patients, even if the needle is changed."
        )
        row_dict["who_can_cannot_take"] = (
            "1. Contraindicated during episodes of hypoglycemia.\n"
            "2. Contraindicated in patients with hypersensitivity to human insulin or any "
            "excipients in the product."
        )
        row_dict["pregnancy_breastfeeding"] = (
            "1. Available information from published studies with human insulin use during "
            "pregnancy has not reported a clear association with human insulin and adverse "
            "developmental outcomes.\n"
            "2. There are risks to the mother and fetus associated with poorly controlled "
            "diabetes in pregnancy."
        )
        inter = row_dict.get("interactions") or ""
        inter = re.sub(r"2\.\s*Switching from another insulin to AFREZZA\.\n?", "", inter, flags=re.I)
        inter = re.sub(r"\bAFREZZA\b", "human insulin", inter, flags=re.I)
        inter_lines = [re.sub(r"^\d+\.\s*", "", ln).strip() for ln in inter.split("\n") if ln.strip()]
        row_dict["interactions"] = renumber_lines(inter_lines)
        changes.append("Replaced AFREZZA inhaled-insulin-only label with formulation-neutral human insulin guidance")

    elif iid == 762:  # Sodium valproate
        row_dict["summary"] = (
            "Sodium valproate is an antiepileptic drug available in oral and intravenous "
            "formulations; verify exact indication and formulation against official prescribing "
            "guidelines (EDA / UK BNF)."
        )
        row_dict["what_it_is_for"] = (
            "1. Sodium valproate is available in oral and intravenous formulations for "
            "epilepsy and related indications (IV is used when oral administration is "
            "temporarily not feasible).\n"
            "2. Indications include monotherapy and adjunctive therapy of complex partial "
            "seizures and simple or complex absence seizures; verify additional oral "
            "indications against official prescribing guidelines (EDA / UK BNF)."
        )
        row_dict["how_to_take"] = (
            "1. Sodium valproate is available in oral and intravenous formulations; dosing "
            "must be individualized by indication, formulation, and clinical/serum monitoring "
            "against official prescribing guidelines (EDA / UK BNF).\n"
            "2. Epilepsy (complex partial seizures in adults and children 10 years and older, "
            "and simple/complex absence seizures): typical initial dose in labeling is 10 to "
            "15 mg/kg/day, increased at 1-week intervals by 5 to 10 mg/kg/day to optimal "
            "clinical response (maximum recommended dose 60 mg/kg/day).\n"
            "3. When switching between oral and intravenous formulations, verify conversion "
            "and infusion-rate limits against official prescribing guidelines (EDA / UK BNF)."
        )
        for col in ("who_can_cannot_take", "common_side_effects", "pregnancy_breastfeeding"):
            val = row_dict.get(col)
            if val:
                val = re.sub(r"\bValproate\s+sodium\s+injection\b", "Sodium valproate", val, flags=re.I)
                val = re.sub(r"\bValproate\s+sodium\b", "Sodium valproate", val)
                val = re.sub(r"\bvalproate\s+sodium\b", "sodium valproate", val)
                lines = [re.sub(r"^\d+\.\s*", "", ln).strip() for ln in val.split("\n") if ln.strip()]
                lines = [
                    ln for ln in lines
                    if "describes experience specifically with" not in ln.lower()
                ]
                row_dict[col] = renumber_lines(lines)
        changes.append("Removed IV-only restriction wording while preserving hepatotoxicity, POLG, and teratogenicity warnings")

    elif iid == 488:  # Codeine phosphate
        row_dict["summary"] = (
            "Codeine phosphate is an opioid analgesic indicated for the management of pain "
            "when non-opioid alternatives are inadequate; verify exact indication and strength "
            "against official prescribing guidelines (EDA / UK BNF)."
        )
        row_dict["what_it_is_for"] = (
            "1. Codeine phosphate is an opioid agonist indicated for the management of pain "
            "when non-opioid analgesics are inadequate.\n"
            "2. Because of the risks of addiction, abuse, misuse, and respiratory depression, "
            "reserve use for patients for whom alternative treatment options have not been "
            "tolerated or have not provided adequate analgesia."
        )
        for col in ("overdose", "common_side_effects", "serious_side_effects", "who_can_cannot_take", "pregnancy_breastfeeding", "interactions", "food_alcohol"):
            if row_dict.get(col):
                row_dict[col] = strip_butalbital_text(row_dict[col], "Codeine phosphate")
        # Restore clean opioid boxed warning lead-in and remove dangling stub line.
        if row_dict.get("serious_side_effects"):
            s = row_dict["serious_side_effects"]
            s = re.sub(r";\s*and\s+HEPATOTOXICITY\b[^.\n]*", "", s, flags=re.I)
            s = re.sub(r"\s*WARNING:\s*ADDICTION,\s*ABUSE,\s*AND\s*MISUSE;[^.\n]*ULTRA-RAPID\.?", "", s, flags=re.I)
            s = re.sub(r"\s{2,}", " ", s).strip()
            s = re.sub(
                r"^1\.\s*Boxed Warning:\s*METABOLISM OF CODEINE\b",
                "1. Boxed Warning: ADDICTION, ABUSE, AND MISUSE; LIFE-THREATENING RESPIRATORY DEPRESSION; ACCIDENTAL INGESTION; ULTRA-RAPID METABOLISM OF CODEINE",
                s,
            )
            s_lines = [ln for ln in s.split("\n") if ln.strip() and not re.match(r"^\d+\.\s*Codeine phosphate\.?$", ln.strip())]
            row_dict["serious_side_effects"] = renumber_lines(s_lines)
        if row_dict.get("who_can_cannot_take"):
            row_dict["who_can_cannot_take"] = row_dict["who_can_cannot_take"].replace(
                "Codeine phosphate are contraindicated",
                "Codeine phosphate is contraindicated",
            )
        if row_dict.get("pregnancy_breastfeeding"):
            p = row_dict["pregnancy_breastfeeding"]
            p = re.sub(r"the combination of\s+Codeine phosphate\s+or with\s*alone", "codeine phosphate", p, flags=re.I)
            p = re.sub(r"the combination of\s+Codeine phosphate\s+or with\s*\.", "codeine phosphate.", p, flags=re.I)
            p = re.sub(r"or with\s*\.", ".", p, flags=re.I)
            row_dict["pregnancy_breastfeeding"] = p
        changes.append("Removed Butalbital/acetaminophen/caffeine combo-product wording while preserving opioid warnings")

    elif iid == 679:  # Aspirin and caffeine
        row_dict["summary"] = (
            "Aspirin and caffeine is an analgesic combination used for the relief of pain "
            "and headache; verify exact indication and strength against official prescribing "
            "guidelines (EDA / UK BNF)."
        )
        row_dict["what_it_is_for"] = (
            "1. Aspirin and caffeine is used for the temporary relief of mild to moderate "
            "pain and headache.\n"
            "2. Verify exact approved indications for this formulation against official "
            "prescribing guidelines (EDA / UK BNF)."
        )
        for col in ("overdose", "common_side_effects", "serious_side_effects", "who_can_cannot_take", "pregnancy_breastfeeding", "interactions", "food_alcohol"):
            if row_dict.get(col):
                row_dict[col] = strip_butalbital_text(row_dict[col], "Aspirin and caffeine")
        if row_dict.get("overdose"):
            ov = row_dict["overdose"]
            ov = re.sub(
                r"the possibility of significant caffeine toxicity from\s+Aspirin and caffeine\s+overdosage is unlikely\.",
                "acute toxicity is primarily driven by aspirin, though high caffeine doses can cause toxicity.",
                ov,
                flags=re.I,
            )
            ov = re.sub(r"^1\.\s*The toxic effects of acute overdosage of Aspirin and caffeine are\.\n?", "", ov, flags=re.I)
            row_dict["overdose"] = renumber_lines(ov.split("\n"))
        if row_dict.get("interactions"):
            it = row_dict["interactions"]
            it = re.sub(r"Aspirin and caffeine may enhance the effects of\.\n", "Aspirin and caffeine may enhance the effects of:\n", it)
            row_dict["interactions"] = it
        if row_dict.get("pregnancy_breastfeeding"):
            row_dict["pregnancy_breastfeeding"] = row_dict["pregnancy_breastfeeding"].replace(
                "Nursing Mothers aspirin and caffeine",
                "Nursing Mothers: Aspirin and caffeine",
            )
        row_dict["food_alcohol"] = (
            "1. Limit excessive caffeine intake from other sources while using this product; "
            "avoid excessive alcohol intake due to increased risk of gastrointestinal bleeding with aspirin."
        )
        changes.append("Removed Butalbital/barbiturate combo-product wording while preserving aspirin/caffeine warnings")

    elif iid in HOMEOPATHIC_CONTAMINATED_IDS:
        row_dict["summary"] = (
            f"{display_name}: verify official prescribing information for approved "
            "indications, dosing, and safety profile (EDA / UK BNF)."
        )
        for col in (
            "what_it_is_for",
            "missed_dose",
            "overdose",
            "common_side_effects",
            "serious_side_effects",
            "who_can_cannot_take",
            "pregnancy_breastfeeding",
            "interactions",
            "food_alcohol",
        ):
            row_dict[col] = None
        row_dict["how_to_take"] = VERIFY_LABEL_LINE
        changes.append("Cleared mispaired homeopathic FDA label and replaced with verify-official-label guidance")

    return changes


def main():
    extract_keywords_safe, lexicons, orig_dose_extractor = load_remediation_helpers()

    conn = sqlite3.connect(OUT_DB)
    conn.execute("PRAGMA journal_mode=OFF;")
    conn.execute("PRAGMA synchronous=OFF;")

    ing_names = dict(conn.execute("SELECT id, display_name FROM ingredients").fetchall())
    cols_sql = ", ".join(TEXT_FIELDS)
    rows = conn.execute(
        f"SELECT ingredient_id, {cols_sql}, keywords_json FROM monographs ORDER BY ingredient_id"
    ).fetchall()

    dropped_counts = Counter()
    dropped_samples = {}
    mispaired_log = []
    updates = []

    for row in rows:
        iid = row[0]
        row_dict = {"ingredient_id": iid}
        orig_dict = {}
        for f, val in zip(TEXT_FIELDS, row[1:-1]):
            row_dict[f] = val
            orig_dict[f] = val
        orig_kw = row[-1]

        # Step 1: Restore dropped initials across ALL 11 columns.
        for f in TEXT_FIELDS:
            if row_dict[f]:
                row_dict[f] = restore_dropped_initials(row_dict[f], iid, dropped_counts, dropped_samples)

        # Step 2: Fix the 5 mispaired/wrong-formulation labels + homeopathic mismatches.
        m_changes = fix_mispaired_monographs(row_dict, ing_names.get(iid, f"Ingredient {iid}"))
        if m_changes:
            mispaired_log.append((iid, ing_names.get(iid, ""), m_changes))

        # Check if anything changed for this row.
        changed = any(row_dict[f] != orig_dict[f] for f in TEXT_FIELDS)
        if not changed:
            continue

        # Refresh keywords cleanly whenever mispaired labels changed (keep existing keywords
        # untouched for pure dropped-initial letter fixes unless the row was overwritten).
        if m_changes:
            kw_map = {}
            for k in SECTION_LIMITS:
                val = row_dict[k]
                if val:
                    kws = extract_keywords_safe(val, k, lexicons, orig_dose_extractor)
                    if kws:
                        kw_map[k] = kws
            # Avoid false "Depression" indication badge from "respiratory depression" on codeine.
            if iid == 488:
                kw_map["what_it_is_for"] = ["Pain Relief"]
            new_kw = json.dumps(kw_map, ensure_ascii=True)
        else:
            new_kw = orig_kw

        updates.append(tuple(row_dict[f] for f in TEXT_FIELDS) + (new_kw, iid))

    conn.executemany(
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
    conn.commit()
    conn.execute("ANALYZE;")
    conn.execute("VACUUM;")
    conn.close()

    # Re-compress atomically into Flutter asset.
    temp = ASSET_GZ.with_suffix(".tmp")
    with OUT_DB.open("rb") as src, gzip.open(temp, "wb", compresslevel=9) as dst:
        shutil.copyfileobj(src, dst)
    temp.replace(ASSET_GZ)

    total_dropped = sum(dropped_counts.values())
    print(f"Total monographs updated: {len(updates)}")
    print(f"Total dropped-initial restorations: {total_dropped} across {len(dropped_counts)} distinct rules")
    print(f"Total mispaired/homeopathic monographs fixed: {len(mispaired_log)}")
    print("\n--- DROPPED-INITIAL RESTORATIONS (ALL) ---")
    for key, cnt in sorted(dropped_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {cnt:3d}x {key:42s} | {dropped_samples[key]}")
    print("\n--- MISPAIRED & HOMEOPATHIC FIXES ---")
    for iid, name, chs in mispaired_log:
        print(f"  [{iid}] {name}: {'; '.join(chs)}")

    # Append concise log to clinical_safety_audit.md idempotently.
    log_lines = [
        "",
        "---",
        "",
        "## Dropped-Initial & Mispaired-Label Cleanup Log (`16_fix_dropped_initials_and_mispaired_labels.py`)",
        "",
        f"- Total monographs updated: **{len(updates):,}**",
        f"- Total dropped-initial restorations: **{total_dropped:,}** across **{len(dropped_counts)}** distinct rules",
        f"- Total mispaired/homeopathic monographs fixed: **{len(mispaired_log)}** (`5` explicit FDA wrong-formulation/combo labels + `{len(HOMEOPATHIC_CONTAMINATED_IDS)}` homeopathic-contaminated prescription/vaccine labels)",
        "",
        "### Dropped-Initial Restorations",
        "",
    ]
    for key, cnt in sorted(dropped_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        log_lines.append(f"- `{cnt}x` `{key}` — e.g. `{dropped_samples[key][:120]}`")
    log_lines.extend(["", "### Mispaired & Homeopathic Label Fixes", ""])
    for iid, name, chs in mispaired_log:
        log_lines.append(f"- **`[{iid}] {name}`**: {'; '.join(chs)}")

    existing_md = AUDIT_MD.read_text(encoding="utf-8") if AUDIT_MD.exists() else ""
    marker = "## Dropped-Initial & Mispaired-Label Cleanup Log (`16_fix_dropped_initials_and_mispaired_labels.py`)"
    if marker in existing_md:
        existing_md = existing_md[:existing_md.index("---\n\n" + marker)].rstrip() + "\n"
    AUDIT_MD.write_text(existing_md + "\n".join(log_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
