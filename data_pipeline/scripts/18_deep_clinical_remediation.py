"""Definitive root-cause clinical safety remediation for dawaa_en.db (DB v8).

Idempotent and strictly grounded: never invents unverified numeric dosages.
Cross-references dawaa.db (read-only) to restore colon-led lists and split
fused adult/pediatric sentences cleanly.
"""
from collections import defaultdict
import gzip
import html
import importlib.util
from pathlib import Path
import json
import re
import shutil
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
OUT_DB = ROOT / "output/dawaa_en.db"
RAW_DB = ROOT / "output/dawaa.db"
ASSET_GZ = ROOT.parent / "dawaa_app/assets/db/dawaa_en.db.gz"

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

# Secondary/adjuvant/stimulant/excipient/salt ingredients must never hijack
# a multi-ingredient product's BNF chapter or default displayed monograph.
LOW_PRIORITY_NAMES = {
    "caffeine": 80,
    "ascorbic acid": 75,
    "vitamin c": 75,
    "menthol": 85,
    "menthol crystals": 85,
    "menthol crystal": 85,
    "menthol oil": 85,
    "menthol 5%": 85,
    "levomenthol": 85,
    "camphor": 85,
    "citric acid": 90,
    "sodium": 90,
    "sodium chloride": 90,
    "chloride": 90,
    "benzyl alcohol": 95,
    "alcohol": 95,
    "simethicone": 70,
    "pyridoxine hydrochloride": 65,
    "pyridoxine": 65,
    "clavulanic acid": 70,
    "benzocaine": 75,
    "eucalyptus": 80,
    "eucalyptus oil": 80,
    "guaifenesin": 55,
    "dextromethorphan": 55,
    "dextromethorphan hydrobromide": 55,
    "phenylephrine": 55,
    "phenylephrine hydrochloride": 55,
    "phenylepherine": 55,
    "pseudoephedrine": 50,
    "pseudoephedrine hydrochloride": 50,
    "chlorphenamine": 50,
    "chlorphenamine maleate": 50,
    "chlorpheniramine": 50,
    "brompheniramine": 50,
    "brompheniramine maleate": 50,
    "diphenhydramine": 50,
    "hydrochlorothiazide": 40,
    "chlorthalidone": 40,
    "bendroflumethiazide": 40,
    "lidocaine": 65,
    "lidocaine hydrochloride": 65,
    "lignocaine": 65,
    "glycerol": 90,
    "paraffin": 90,
    "dimethicone": 90,
    "dimethiconol": 90,
    "aqua": 99,
    "beeswax": 95,
    "maltodextrin": 95,
    "sucralose": 95,
    "aspartame": 95,
    "xanthan gum": 95,
    "methyl paraben": 95,
    "methylparaben": 95,
    "propyl paraben": 95,
    "propylparaben": 95,
    "panthenol": 70,
    "biotin": 65,
    "argan oil": 80,
    "aloe vera": 80,
    "olive oil": 80,
    "jojoba oil": 80,
    "shea butter": 80,
    "keratin": 80,
    "vitamin e": 65,
    "zinc": 60,
    "magnesium": 60,
    "potassium": 60,
    "calcium": 60,
    "terpine hydrate": 85,
}

# Preferred combo-unit ingredients (override standalone components when present).
COMBO_PREFERRED_IDS = {
    824,  # Co-amoxiclav (Amoxicillin/clavulanic acid)
    893,  # Co-trimoxazole
    683,  # Co-codamol
    780,  # Co-careldopa
    778,  # Co-beneldopa
}

# Core analgesics / systemic anchors that win over decongestants, antihistamines, caffeine.
ANCHOR_PRIMARY_IDS = {
    684,   # Paracetamol
    1245,  # Ibuprofen
    2020,  # Diclofenac sodium
    2012,  # Diclofenac potassium
    2029,  # Naproxen
    348,   # Aspirin
    722,   # Celecoxib
    821,   # Amoxicillin
    285,   # Amlodipine
    274,   # Valsartan
    270,   # Losartan potassium
    249,   # Lisinopril
    254,   # Ramipril
    246,   # Enalapril maleate
    200,   # Bisoprolol fumarate
    1079,  # Metformin hydrochloride
}

# Additional dropped-initial restorations caught in deep audit & top-60 review.
EXTRA_DROPPED_MAP = {
    "Nown": "Known",
    "Eports": "Reports",
    "Anifestations": "Manifestations",
    "Xperience": "Experience",
    "Ertain": "Certain",
    "Levated": "Elevated",
    "Yopathy": "Myopathy",
    "Ignificant": "Significant",
    "Iuretics": "Diuretics",
    "Ollowing": "Following",
    "Yperkalemia": "Hyperkalemia",
    "Latelet": "Platelet",
    "Henever": "Whenever",
    "Ccidental": "Accidental",
    "Ypothalamic": "Hypothalamic",
    "Ince": "Since",
    "Igns": "Signs",
    "Oncentrations": "Concentrations",
}

BOUNDARY = r"(?:^|\n\d+\.\s+|Boxed Warning:\s*|:\s+|[.!?]\s+)"

EXTRA_CONTEXT_RULES = [
    (re.compile(rf"({BOUNDARY})(N)(?=\s+case\b)"), r"\1In"),
    (re.compile(rf"({BOUNDARY})(N)(?=\s+the\s+event\b)"), r"\1In"),
    (re.compile(rf"({BOUNDARY})(N)(?=\s+overdosage\b)"), r"\1An"),
    (re.compile(rf"({BOUNDARY})(O)(?=\s+specific\b)"), r"\1No"),
    (re.compile(rf"({BOUNDARY})(O)(?=\s+dose\b)"), r"\1No"),
    (re.compile(rf"({BOUNDARY})(Eart)(?=\s+Failure\b)"), r"\1Heart"),
    (re.compile(rf"({BOUNDARY})(Gents)(?=\s+increasing\b)"), r"\1Agents"),
    (re.compile(rf"({BOUNDARY})(Ctive)(?=\s+pathological\b)"), r"\1Active"),
    (re.compile(rf"({BOUNDARY})(Rug)(?=\s+Reaction\b)"), r"\1Drug"),
    (re.compile(r"\bRapred\s+ODT\b"), "Orapred ODT"),
    (re.compile(r"\bLNlSTRATION\b|\bLNISTRATION\b", re.I), "ADMINISTRATION"),
    (re.compile(r"(?<![A-Za-z])2C19\b"), "CYP2C19"),
]

NOISE_HEADER_LINES = re.compile(
    r"^(?:specific\s+populations|limitations?\s+of\s+use|"
    r"dosage\s*(?:&|and)\s*admini?stration(?:\s+section)?|"
    r"dosage\s+food\s*/\s*timing|"
    r"administration\s*\(by\s+indications?\)|"
    r"dosage\s*\(by\s+age\)|"
    r"contraindications|warnings?\s*(?:&|and)?\s*precautions?|"
    r"warnings?|clinical\s+considerations|risk\s+summary|"
    r"indications?\s*(?:&|and)?\s*usage|indications|"
    r"directions|uses|adverse\s+reactions|drug\s+interactions|"
    r"use\s+in\s+specific\s+populations)\s*[:.]?$",
    re.I,
)

DANGLING_HEADER_RE = re.compile(
    r"\b(?:indicated\s+for|indicated\s+for\s+the(?:\s+treatment)?|"
    r"contraindicated\s+in(?:\s+patients\s+with)?|"
    r"contraindicated\s+in\s+the\s+following(?:\s+patients)?|"
    r"with\s+the\s+following|in\s+the\s+following(?:\s+patients)?|"
    r"due\s+to|for\s+relief\s+of|for\s+the\s+treatment\s+of|"
    r"may\s+include|such\s+as|including|caused|who\s+are|"
    r"associated\s+with|used\s+for|recommended\s+for|"
    r"patients\s+with|and|or|of|to|in|for|with|by|the|a|an|if)\.$",
    re.I,
)

ROUTE_VERIFY_LINE = (
    "1. Verify exact indication, route, and dosing against official prescribing guidelines (EDA / UK BNF)."
)

# Verified route-neutral/clinical monograph overrides (zero invented numeric dosages).
MONOGRAPH_OVERRIDES = {
    285: {  # Amlodipine
        "summary": (
            "Amlodipine besylate tablets are indicated for the treatment of hypertension, "
            "chronic stable angina, vasospastic angina, and documented coronary artery disease."
        ),
        "what_it_is_for": (
            "1. Amlodipine besylate is a calcium channel blocker (CCB) indicated for the treatment of hypertension, to lower blood pressure.\n"
            "2. Lowering blood pressure reduces the risk of fatal and nonfatal cardiovascular events, primarily strokes and myocardial infarctions.\n"
            "3. Coronary artery disease (documented CAD).\n"
            "4. Chronic stable angina.\n"
            "5. Vasospastic angina (Prinzmetal's or variant angina)."
        ),
        "how_to_take": (
            "1. Adult recommended starting dose for hypertension: 5 mg once daily; maximum dose 10 mg once daily.\n"
            "2. Small, fragile, or elderly patients, or patients with hepatic insufficiency may be started on 2.5 mg once daily.\n"
            "3. Pediatric patients (6 to 17 years): recommended antihypertensive dose is 2.5 mg to 5 mg once daily. "
            "Doses in excess of 5 mg daily have not been studied in pediatric patients; effect in patients under 6 years is not established.\n"
            "4. Adjust dosage according to blood pressure goals. In general, wait 7 to 14 days between titration steps; "
            "titrate more rapidly only if clinically warranted with frequent assessment.\n"
            "5. Chronic stable or vasospastic angina / coronary artery disease (adults): typical range is 5 mg to 10 mg once daily "
            "(lower dose suggested in elderly or hepatic insufficiency); verify against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    777: {  # Levodopa
        "summary": (
            "Levodopa is a dopamine precursor used in Parkinson's disease (typically combined with a dopa-decarboxylase "
            "inhibitor such as carbidopa or benserazide); verify exact formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "what_it_is_for": (
            "1. Used in the management of Parkinson's disease to improve motor symptoms, generally in combination with "
            "carbidopa or benserazide.\n"
            "2. Verify approved indications for this specific oral or inhaled formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Levodopa is available primarily as oral combination tablets/capsules; specialized inhaled powder formulations "
            "exist separately for off episodes.\n"
            "2. Individualize dosing carefully by formulation, motor response, and tolerability; verify exact mg dose against "
            "official prescribing guidelines (EDA / UK BNF). Do not stop abruptly."
        ),
    },
    913: {  # Dapsone
        "summary": (
            "Dapsone is a sulfone antibacterial and anti-inflammatory agent supplied in oral (systemic) and topical "
            "formulations; verify exact indication and route against official prescribing guidelines (EDA / UK BNF)."
        ),
        "what_it_is_for": (
            "1. Oral dapsone is used for systemic indications such as leprosy (Hansen's disease), dermatitis herpetiformis, "
            "and Pneumocystis jirovecii prophylaxis; topical gel is used for acne vulgaris.\n"
            "2. Verify exact approved indications for this formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Dosing and administration depend strictly on formulation (oral systemic vs topical dermatologic) and indication.\n"
            "2. Check G6PD status before systemic oral therapy where indicated. Verify exact indication, route, and dosing "
            "against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    745: {  # Lacosamide
        "summary": (
            "Lacosamide is an antiepileptic drug available in oral (tablets/solution) and intravenous formulations "
            "for partial-onset seizures and related indications."
        ),
        "how_to_take": (
            "1. Lacosamide is supplied in both oral and intravenous formulations; IV is used when oral administration is "
            "temporarily not feasible.\n"
            "2. Verify indication-specific starting dose, titration, hepatic/renal adjustments, and maximum daily dose "
            "against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    546: {  # Diazepam
        "summary": (
            "Diazepam is a benzodiazepine available in oral, intravenous/intramuscular, rectal, and intranasal formulations "
            "for anxiety, muscle spasm, alcohol withdrawal, and seizure emergencies."
        ),
        "what_it_is_for": (
            "1. Used for anxiety disorders, acute alcohol withdrawal, skeletal muscle spasm, status epilepticus/acute "
            "seizure clusters, and procedural sedation, depending on formulation and route.\n"
            "2. Verify approved indications for this formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Diazepam dosing varies strictly by route (oral, IV/IM, rectal, or intranasal) and clinical indication.\n"
            "2. Use the lowest effective dose for the shortest duration; avoid abrupt discontinuation after prolonged use. "
            "Verify exact mg dose and maximum limits against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    727: {  # Sumatriptan succinate
        "summary": (
            "Sumatriptan succinate is a 5-HT1B/1D receptor agonist (triptan) available in oral, intranasal, and subcutaneous "
            "formulations for acute migraine (and SC for cluster headache)."
        ),
        "how_to_take": (
            "1. Sumatriptan is available in oral tablets, intranasal spray, and subcutaneous injection; dosing and maximum "
            "24-hour limits differ strictly by route.\n"
            "2. Verify exact route-specific mg dose, repeat interval, and 24-hour maximum against official prescribing "
            "guidelines (EDA / UK BNF). Contraindicated in ischemic heart disease or uncontrolled hypertension."
        ),
    },
    1452: {  # Tretinoin
        "summary": (
            "Tretinoin is a retinoid available as topical dermatologic preparations (e.g., acne vulgaris) and, separately, "
            "as systemic oral capsules for oncology indications (acute promyelocytic leukemia)."
        ),
        "what_it_is_for": (
            "1. Topical tretinoin (cream, gel, lotion) is used for acne vulgaris and photoaging.\n"
            "2. Systemic oral tretinoin is used strictly under specialist supervision for acute promyelocytic leukemia (APL).\n"
            "3. Verify exact formulation and indication against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Topical dermatologic formulations are for external skin application only; avoid eyes, mouth, and broken skin, "
            "and protect treated skin from sunlight.\n"
            "2. Systemic oral oncology dosing differs entirely and requires specialist supervision. Verify exact indication, "
            "route, and dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    53: {  # Pantoprazole
        "summary": (
            "Pantoprazole is a proton pump inhibitor (PPI) available in oral delayed-release and intravenous formulations "
            "for GERD, erosive esophagitis, peptic ulcer disease, and hypersecretory conditions."
        ),
        "what_it_is_for": (
            "1. Indicated for gastroesophageal reflux disease (GERD), erosive esophagitis, peptic ulcer disease, "
            "H. pylori eradication (with antibiotics), and pathological hypersecretory conditions (depending on formulation).\n"
            "2. Verify approved indications for this oral or IV formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Oral delayed-release tablets/granules are generally swallowed whole (do not crush or chew) before a meal; "
            "intravenous formulations are reserved for patients unable to take oral therapy.\n"
            "2. Verify exact indication-specific mg dose and duration against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    457: {  # Cetirizine hydrochloride
        "summary": (
            "Cetirizine hydrochloride is a second-generation H1-receptor antagonist (antihistamine) available in oral tablets, "
            "chewables, and liquid formulations for allergic rhinitis and chronic urticaria."
        ),
        "what_it_is_for": (
            "1. Relief of symptoms of seasonal and perennial allergic rhinitis and chronic idiopathic urticaria in adults, "
            "adolescents, and children.\n"
            "2. Verify approved age limits for this formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Supplied as oral tablets and pediatric oral liquid/drops; dosing varies by age, formulation, and renal function.\n"
            "2. Adjust dose in moderate to severe renal impairment. Verify exact age-appropriate mg dose against official "
            "prescribing guidelines (EDA / UK BNF)."
        ),
    },
    69: {  # Budesonide
        "summary": (
            "Budesonide is a corticosteroid available in inhaled (asthma/COPD), intranasal (allergic rhinitis), oral GI "
            "(Crohn's disease/ulcerative colitis), and rectal formulations."
        ),
        "what_it_is_for": (
            "1. Inhaled budesonide is used for maintenance therapy of asthma/COPD; intranasal spray for allergic rhinitis.\n"
            "2. Oral modified-release capsules/tablets and rectal formulations are used for inflammatory bowel conditions.\n"
            "3. Verify exact formulation and indication against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Dosing and administration depend strictly on route (oral inhalation, intranasal spray, oral GI capsule/tablet, or rectal).\n"
            "2. Rinse mouth after oral inhalation to reduce oral candidiasis risk. Verify exact indication, route, and dosing "
            "against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    432: {  # Mometasone furoate
        "summary": (
            "Mometasone furoate is a corticosteroid available in topical dermatologic, intranasal, and orally inhaled formulations."
        ),
        "what_it_is_for": (
            "1. Topical preparations treat corticosteroid-responsive inflammatory dermatoses; intranasal spray treats allergic "
            "rhinitis; inhaled formulations are used for maintenance therapy of asthma.\n"
            "2. Verify exact formulation and indication against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Dosing and administration depend strictly on formulation (topical cream/ointment/lotion, nasal spray, or oral inhalation).\n"
            "2. Verify exact indication, route, and dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    2285: {  # Alitretinoin
        "summary": (
            "Alitretinoin is a retinoid available as oral capsules (severe chronic hand eczema) and topical gel (cutaneous Kaposi's sarcoma)."
        ),
        "what_it_is_for": (
            "1. Verify approved indication for this specific oral or topical formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Oral capsules and topical gel have completely distinct dosing and precautions; both require strict pregnancy prevention.\n"
            "2. Verify exact indication, route, and dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    2348: {  # Eflornithine monohydrate chloride
        "summary": (
            "Eflornithine is used topically as a dermatologic cream for reduction of unwanted facial hair; systemic oral/IV "
            "formulations exist strictly for specialist indications."
        ),
        "what_it_is_for": (
            "1. Topical cream is used for reduction of unwanted facial hair in women.\n"
            "2. Verify approved indications for this formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Topical cream is for external skin application only; systemic dosing below does not apply to dermatologic creams.\n"
            "2. Verify exact indication, route, and dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    199: {  # Betaxolol hydrochloride
        "summary": (
            "Betaxolol hydrochloride is a cardioselective beta-1 blocker available in oral tablets (hypertension) and "
            "ophthalmic eye drops (glaucoma / ocular hypertension)."
        ),
        "what_it_is_for": (
            "1. Oral tablets are used for hypertension; ophthalmic drops are used to lower elevated intraocular pressure.\n"
            "2. Verify approved indications for this formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Dosing differs strictly between oral tablets and ophthalmic solution; do not confuse routes.\n"
            "2. Verify exact indication, route, and dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    2185: {  # Moxifloxacin hydrochloride
        "summary": (
            "Moxifloxacin hydrochloride is a fluoroquinolone antibacterial supplied in ophthalmic eye drops as well as "
            "systemic oral/IV formulations."
        ),
        "what_it_is_for": (
            "1. Ophthalmic solution is used for bacterial conjunctivitis; systemic oral/IV formulations treat susceptible "
            "bacterial infections.\n"
            "2. Verify approved indications for this formulation against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Dosing differs strictly between ophthalmic drops and systemic oral/IV formulations.\n"
            "2. Verify exact indication, route, and dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    453: {  # Fexofenadine hydrochloride
        "summary": (
            "Fexofenadine hydrochloride is a non-sedating H1-receptor antagonist (antihistamine) indicated for allergic "
            "rhinitis and chronic idiopathic urticaria."
        ),
        "what_it_is_for": (
            "1. Relief of symptoms associated with seasonal allergic rhinitis (sneezing, runny nose, itchy/watery eyes, itchy throat) "
            "and chronic idiopathic urticaria.\n"
            "2. Single-ingredient fexofenadine does not contain a decongestant; verify indication against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Administer orally with water (avoid fruit juices such as grapefruit, orange, or apple juice near dosing as they reduce absorption).\n"
            "2. Verify exact age-appropriate mg dose and renal impairment adjustment against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    861: {  # Amikacin (replace ARIKAYCE inhaled-only label)
        "summary": (
            "Amikacin is an aminoglycoside antibiotic supplied primarily as injectable (IV/IM) formulations for serious "
            "Gram-negative infections; a specialized liposomal inhaled formulation exists for refractory MAC lung disease."
        ),
        "what_it_is_for": (
            "1. Injectable amikacin (IV/IM) treats serious susceptible Gram-negative bacterial infections under specialist/hospital care.\n"
            "2. Liposomal inhaled suspension is reserved strictly for refractory Mycobacterium avium complex (MAC) lung disease.\n"
            "3. Verify exact formulation and indication against official prescribing guidelines (EDA / UK BNF)."
        ),
        "how_to_take": (
            "1. Injectable amikacin dosing is individualized by body weight, indication, renal function (CrCl), and therapeutic drug monitoring.\n"
            "2. Adjust dose and interval in renal impairment; verify exact weight-based dosing and peak/trough monitoring targets "
            "against official prescribing guidelines (EDA / UK BNF)."
        ),
        "serious_side_effects": (
            "1. Nephrotoxicity: Monitor renal function (serum creatinine/CrCl) and hydration closely; risk increases with high trough levels, prolonged therapy, or concomitant nephrotoxins.\n"
            "2. Ototoxicity and vestibular toxicity: Can cause irreversible hearing loss, tinnitus, vertigo, or balance impairment; monitor auditory/vestibular function.\n"
            "3. Neuromuscular blockade and respiratory paralysis: Use caution in myasthenia gravis, Parkinson's disease, or concomitant neuromuscular blocking agents.\n"
            "4. Fetal harm: Aminoglycosides can cause congenital deafness when administered during pregnancy."
        ),
        "who_can_cannot_take": (
            "1. Contraindicated in patients with known hypersensitivity to amikacin or other aminoglycosides.\n"
            "2. Use with extreme caution in renal impairment, pre-existing auditory/vestibular disorders, myasthenia gravis, or pregnancy."
        ),
    },
    752: {  # Carbamazepine
        "how_to_take": (
            "1. Carbamazepine dosing is individualized by indication (epilepsy, trigeminal neuralgia, or bipolar disorder), "
            "formulation (immediate-release vs modified-release), and serum monitoring where indicated.\n"
            "2. Start low and titrate gradually to minimize CNS side effects; do not discontinue abruptly in epilepsy.\n"
            "3. Verify exact indication-specific mg dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
        "pregnancy_breastfeeding": (
            "1. Teratogenicity warning: Carbamazepine increases the risk of neural tube defects (including spina bifida) "
            "and other major congenital malformations during pregnancy.\n"
            "2. Advise specialist review and appropriate folic acid supplementation before and during pregnancy; "
            "do not abruptly discontinue antiepileptic therapy without specialist guidance.\n"
            "3. Carbamazepine passes into breast milk; monitor breastfed infants for sedation, poor feeding, or jaundice."
        ),
    },
    1245: {  # Ibuprofen
        "pregnancy_breastfeeding": (
            "1. Use of NSAIDs, including ibuprofen, from about 20 weeks of gestation can cause fetal renal dysfunction "
            "leading to oligohydramnios and neonatal renal impairment.\n"
            "2. Avoid ibuprofen at 30 weeks of gestation and later (third trimester) due to the risk of premature closure "
            "of the fetal ductus arteriosus.\n"
            "3. Limit dose and duration between 20 and 30 weeks if clinically required; consult a specialist before use in pregnancy."
        ),
        "interactions": (
            "1. Anticoagulants (e.g., warfarin), antiplatelets, and SSRIs/SNRIs: increased risk of gastrointestinal bleeding.\n"
            "2. Low-dose aspirin: ibuprofen may interfere with aspirin's antiplatelet cardioprotective effect.\n"
            "3. ACE inhibitors, ARBs, and diuretics: reduced antihypertensive effect and increased risk of acute kidney injury.\n"
            "4. Lithium and methotrexate: NSAIDs may reduce renal clearance and increase toxicity risk."
        ),
    },
    246: {  # Enalapril maleate
        "pregnancy_breastfeeding": (
            "1. Fetal toxicity warning: When pregnancy is detected, discontinue enalapril as soon as possible.\n"
            "2. Drugs acting directly on the renin-angiotensin system (ACE inhibitors) can cause fetal injury and death "
            "(including renal failure, oligohydramnios, hypotension, and skull hypoplasia) during the second and third trimesters."
        ),
    },
    52: {  # Omeprazole
        "what_it_is_for": (
            "1. Omeprazole is a proton pump inhibitor (PPI) indicated for active duodenal ulcer, active benign gastric ulcer, "
            "gastroesophageal reflux disease (GERD), erosive esophagitis, H. pylori eradication (with antibiotics), "
            "and pathological hypersecretory conditions."
        ),
        "how_to_take": (
            "1. Take oral delayed-release capsules or tablets before a meal (typically 30 to 60 minutes prior to eating).\n"
            "2. Swallow delayed-release capsules/tablets whole; do not crush or chew enteric-coated granules.\n"
            "3. Verify indication-specific adult and pediatric mg dose and treatment duration against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    1075: {  # Gliclazide
        "how_to_take": (
            "1. Risk of hypoglycemia: take with food (typically at breakfast for modified-release tablets) and maintain regular meal timing.\n"
            "2. Adjust dose cautiously in elderly patients and those with renal or hepatic impairment; verify exact mg dose "
            "and formulation (IR vs MR) against official prescribing guidelines (EDA / UK BNF)."
        ),
        "serious_side_effects": (
            "1. Hypoglycemia (may be severe or prolonged, particularly in elderly, malnourished, or renally/hepatically impaired patients).\n"
            "2. Rare hypersensitivity, hematologic reactions, or hepatic dysfunction; monitor blood glucose closely."
        ),
        "who_can_cannot_take": (
            "1. Contraindicated in type 1 diabetes mellitus, diabetic ketoacidosis, severe renal or hepatic insufficiency, "
            "and hypersensitivity to sulfonylureas.\n"
            "2. Use with caution in elderly patients and G6PD deficiency."
        ),
        "interactions": (
            "1. Drugs that may potentiate hypoglycemia include insulin, other antidiabetics, beta-blockers (may mask symptoms), "
            "ACE inhibitors, sulfonamides, salicylates, and azole antifungals (e.g., miconazole/fluconazole).\n"
            "2. Corticosteroids, thiazide diuretics, and danazol may increase blood glucose."
        ),
        "food_alcohol": (
            "1. Take with or without food as directed by formulation (consistent meal intake reduces hypoglycemia risk).\n"
            "2. Avoid excessive alcohol intake, which increases the risk of severe hypoglycemia."
        ),
    },
    915: {  # Metronidazole
        "summary": (
            "Metronidazole is a nitroimidazole antibacterial and antiprotozoal used for anaerobic bacterial infections "
            "and protozoal infections (such as trichomoniasis, amoebiasis, and giardiasis); verify indication-specific "
            "dosing against official prescribing guidelines (EDA / UK BNF)."
        ),
    },
    684: {  # Paracetamol
        "summary": (
            "Analgesic and antipyretic used for the temporary relief of mild to moderate pain and reduction of fever."
        ),
        "what_it_is_for": (
            "1. Temporary relief of minor aches and pains including headache, muscular aches, backache, "
            "minor arthritis pain, toothache, and menstrual cramps.\n"
            "2. Temporary reduction of fever and relief of aches associated with the common cold."
        ),
    },
    452: {  # Loratadine
        "summary": (
            "Second-generation non-sedating antihistamine used for the temporary relief of hay fever "
            "and upper respiratory allergy symptoms."
        ),
        "what_it_is_for": (
            "1. Temporary relief of runny nose, sneezing, itchy or watery eyes, and itching of the nose "
            "or throat due to hay fever or other upper respiratory allergies."
        ),
    },
    454: {  # Brompheniramine maleate
        "summary": (
            "First-generation antihistamine used for the temporary relief of allergic rhinitis "
            "and upper respiratory allergy symptoms."
        ),
        "what_it_is_for": (
            "1. Temporary relief of sneezing, runny nose, itchy or watery eyes, and itching of the nose "
            "or throat due to hay fever or other upper respiratory allergies."
        ),
    },
    455: {  # Chlorphenamine maleate
        "summary": (
            "First-generation antihistamine used for the temporary relief of allergy and common cold symptoms "
            "such as sneezing and runny nose."
        ),
        "what_it_is_for": (
            "1. Temporary relief of sneezing, runny nose, itchy or watery eyes, and itching of the nose "
            "or throat due to hay fever, allergies, or the common cold.\n"
            "2. Commonly included in multi-ingredient cold preparations; verify whether this product contains "
            "additional decongestants, antitussives, or analgesics."
        ),
    },
    318: {  # Phenylephrine hydrochloride
        "summary": (
            "Alpha-1 adrenergic nasal decongestant used for the temporary relief of nasal and sinus congestion."
        ),
        "what_it_is_for": (
            "1. Temporary relief of nasal congestion and sinus congestion or pressure due to the common cold, "
            "hay fever, or other upper respiratory allergies.\n"
            "2. Often combined with other active ingredients in multi-symptom cold and flu products; "
            "check the full product label."
        ),
    },
    348: {  # Aspirin
        "summary": (
            "Salicylate analgesic, antipyretic, and antiplatelet agent used for mild to moderate pain, "
            "fever, and cardiovascular risk reduction depending on dose."
        ),
        "what_it_is_for": (
            "1. Temporary relief of minor aches and pains (such as headache, muscular aches, toothache, "
            "minor arthritis pain, and menstrual cramps) and temporary reduction of fever.\n"
            "2. Low-dose regimens are also used under medical supervision for antiplatelet cardiovascular "
            "protection; avoid in children and teenagers under 16 years due to Reye's syndrome risk."
        ),
    },
    521: {  # Pseudoephedrine hydrochloride
        "summary": (
            "Sympathomimetic nasal decongestant used for the temporary relief of nasal and sinus congestion."
        ),
        "what_it_is_for": (
            "1. Temporary relief of nasal congestion due to the common cold, hay fever, or other upper "
            "respiratory allergies.\n"
            "2. Temporary relief of sinus congestion and pressure."
        ),
    },
    634: {  # Caffeine
        "summary": (
            "Central nervous system stimulant used to help restore mental alertness or wakefulness during "
            "fatigue or drowsiness, and as an analgesic adjuvant."
        ),
        "what_it_is_for": (
            "1. Helps restore mental alertness or wakefulness when experiencing fatigue or drowsiness.\n"
            "2. Frequently included as an adjuvant in combination headache or cold-and-flu analgesic products."
        ),
    },
    2006: {  # Naproxen sodium
        "summary": (
            "Nonsteroidal anti-inflammatory drug (NSAID) used for the temporary relief of minor aches, "
            "pains, inflammation, and fever."
        ),
        "what_it_is_for": (
            "1. Temporary relief of minor aches and pains including minor arthritis pain, muscular aches, "
            "backache, menstrual cramps, headache, toothache, and aches associated with the common cold.\n"
            "2. Temporary reduction of fever."
        ),
    },
    508: {  # Guaifenesin
        "summary": (
            "Expectorant used to help loosen phlegm (mucus) and thin bronchial secretions to make coughs "
            "more productive."
        ),
        "what_it_is_for": (
            "1. Helps loosen phlegm (mucus) and thin bronchial secretions to make coughs more productive "
            "during chest congestion."
        ),
    },
    21: {  # Calcium carbonate
        "summary": (
            "Antacid and calcium supplement used for the relief of acid indigestion, heartburn, "
            "and sour stomach."
        ),
        "what_it_is_for": (
            "1. Relief of acid indigestion, heartburn, sour stomach, and upset stomach associated with "
            "excess gastric acid.\n"
            "2. Also used as a dietary calcium supplement where clinically indicated."
        ),
    },
    804: {  # Nicotine
        "summary": (
            "Nicotine replacement therapy (NRT) agent used to reduce withdrawal symptoms and cravings "
            "associated with smoking cessation."
        ),
        "what_it_is_for": (
            "1. Reduces withdrawal symptoms, including nicotine craving, associated with quitting smoking."
        ),
    },
    2219: {  # Salicylic acid
        "summary": (
            "Topical keratolytic agent used in the treatment of acne and hyperkeratotic skin conditions."
        ),
        "what_it_is_for": (
            "1. Topical treatment of acne and scaly or hyperkeratotic skin conditions depending on "
            "formulation and concentration."
        ),
    },
    1633: {  # Sodium fluoride
        "summary": (
            "Fluoride compound used for the prevention of dental caries (cavities)."
        ),
        "what_it_is_for": (
            "1. Aids in the prevention of dental cavities when used in appropriate dental preparations."
        ),
    },
}

# Wrong-drug / vet / cosmetic / homeopathic oil contaminations to clear to concise neutral reference text.
NEUTRALIZE_IDS = {
    2560,  # Magnesium (had Esomeprazole GERD/EE/Child-Pugh label)
    3119,  # Lysine (had Ibuprofen Lysine PDA neonate label)
    315,   # Metaraminol (had veterinary dog text)
    2490,  # Zinc (underarm deodorant)
    119,   # Zinc oxide (underarm/almond allergen)
    2083,  # Hyaluronic acid sodium (underarm deodorant)
    2554,  # Aloe Vera (underarm deodorant)
    1644,  # Vitamin A (underarm deodorant)
    2497,  # Chamomile (underarm deodorant)
    2829,  # Shea Butter (underarm deodorant)
    2600,  # Jojoba Oil (Sea Jewels Lemon Balm)
    2820,  # Argan Oil (Sea Jewels Lemon Balm)
    2530,  # Propolis
    2622,  # Royal Jelly
    2552,  # Sulphur
    2551,  # Lemon Oil
    2639,  # Eugenol
    4408,  # Silicon
    3902,  # Silicon Dioxide
    2804,  # Paraffin
    4165,  # Eugenia
    4438,  # Zincoxide
    7556,  # Colloidal Silver
    2181,  # Disodium edetate
    4197,  # Soybean Oil
}


def load_helpers():
    spec = importlib.util.spec_from_file_location(
        "s15", ROOT / "scripts/15_clinical_safety_remediation.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lexicons, orig_dose_extractor = mod.load_script10_lexicons()
    return mod.extract_keywords_safe, lexicons, orig_dose_extractor


def extract_keywords_clean(text, section_key, extract_fn, lexicons, orig_dose_extractor):
    """Wrap script 15 keyword extraction with false-badge guards for Fix 7."""
    kws = extract_fn(text, section_key, lexicons, orig_dose_extractor)
    if not text or not kws:
        return kws
    low = text.lower()
    out = []
    for kw in kws:
        # Suppress Asthma / COPD when bronchospasm only appears inside an allergy/hypersensitivity clause.
        if kw == "Asthma / COPD" and "asthma" not in low and "copd" not in low:
            # Check if every bronchospasm mention sits inside a hypersensitivity/anaphylaxis/allergic context
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", low) if "bronchospasm" in s]
            if sents and all(
                re.search(r"hypersensitiv|anaphyla|allerg|angioedema|urticaria|skin reaction", s)
                for s in sents
            ):
                continue
        # Suppress Severe Hypotension when triggered only by anaphylactic shock inside allergy warnings.
        if kw == "Severe Hypotension":
            stripped = re.sub(r"\banaphylactic\s+shock\b", "", low)
            if not re.search(r"\b(?:severe hypotension|symptomatic hypotension|syncope|orthostatic|cardiogenic shock|hypotension|shock)\b", stripped):
                continue
        out.append(kw)
    return out


def derive_canonical_route(trade_name: str, current_route: str) -> str:
    """Fix clear trade-name vs stored route conflicts using canonical routes."""
    tl = (trade_name or "").lower()
    cur = current_route or "Other"
    # Preserve genuine dual-pack combo products (oral capsule + external cream).
    if ("capsule" in tl or "oral" in tl) and "cream" in tl:
        return cur
    if "cream of magnesia" in tl:
        return cur
    if re.search(r"\beye\s*drops?\b|\beye\s*oint\w*\.?\b|\bophth\w*\s+(?:sol|oint|drops?)\b", tl):
        return "Ophthalmic (Eye)"
    if re.search(r"\bear\s*drops?\b|\botic\s+(?:sol|drops?)\b", tl):
        return "Otic (Ear)"
    if re.search(r"\bnasal\s+spray\b|\bnasal\s+drops?\b", tl):
        return "Nasal"
    if re.search(r"\bbreezhaler\b|\bevohaler\b|\bturbuhaler\b|\brespimat\b|\bdiskus\b|\binhaler\b|\binh\.\s*caps?\b|\binhalation\s+pdr\b|\bnebul\w*\b", tl):
        return "Inhalation"
    if re.search(r"\bsyrup\b|\bsusp\.?\b|\boral\s+drops?\b|\boral\s+sol\.?\b|\belixir\b", tl):
        if cur in ("Oral (Tablets / Capsules)", "Other", "Injection", "Topical"):
            return "Oral (Syrup / Suspension)"
    if re.search(r"\bvial\b|\bpref\.\s*syr|\bampoules?\b|\bamps?\.\b", tl):
        if cur in ("Oral", "Oral (Tablets / Capsules)", "Other"):
            return "Injection"
    if re.search(r"\b(?:cream|oint\.?|emulgel|lotion|shampoo)\b", tl):
        if cur in ("Oral", "Oral (Tablets / Capsules)", "Oral (Syrup / Suspension)", "Injection", "Other"):
            return "Topical"
    if re.search(r"\b\d+\s*(?:f\.?c\.?\s*)?tabs?\.?\b|\bcaps\.?\b", tl):
        if cur in ("Injection", "Topical", "Ophthalmic (Eye)") and not re.search(r"\b(?:vial|amp|cream|oint|eye|inh\.?)\b", tl):
            return "Oral (Tablets / Capsules)"
    return cur


LEADING_NUM_RE = re.compile(r"^\s*\d+[\.\)](?:\s+|$)")
EMPTY_OR_STUB_RE = re.compile(r"^[\d\.\)\-\u2022:;,\s]*$")


def strip_all_leading_numbers(line: str) -> str:
    cur = line.strip()
    while True:
        nxt = LEADING_NUM_RE.sub("", cur, count=1).strip()
        if nxt == cur:
            break
        cur = nxt
    return cur


def normalize_numbered_field(val: str, is_summary: bool = False):
    """Strip repeated leading numbers, discard number/punctuation stubs, renumber sequentially."""
    if not val:
        return None
    raw_lines = [strip_all_leading_numbers(ln) for ln in val.split("\n")]
    kept = []
    for ln in raw_lines:
        ln = re.sub(r"^\s*\]\s*", "", ln).strip()
        if not ln or EMPTY_OR_STUB_RE.match(ln):
            continue
        if is_summary:
            kept.append(ln)
            continue
        if ln[0].islower():
            ln = ln[0].upper() + ln[1:]
        kept.append(ln)
    if not kept:
        return None
    if is_summary:
        return " ".join(kept)
    return "\n".join(f"{idx}. {ln}" for idx, ln in enumerate(kept, 1))


def clean_junk_and_initials(text: str, field: str, drug_name: str, iid: int) -> str:
    if not text:
        return text
    s = html.unescape(text)
    # Strip HTML tags while preserving inner text (e.g., 5-HT<sub>4</sub> -> 5-HT4)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"</?(?:sub|sup|b|i|em|strong|p|div|span|ul|ol|li|a)(?:\s+[^>]*)?>", "", s, flags=re.I)
    # Strip non-clinical URLs & US toll-free poison/registry numbers
    s = re.sub(r"\s*(?:at\s+)?https?://(?:cir-reports\.cir-safety\.org|\S*aedpregnancyregistry\.org\S*|\S+)\.?", "", s, flags=re.I)
    s = re.sub(r"\b(?:calling\s+(?:toll[- ]free\s+)?)?1-8(?:00|88|77|66|55|44)-\d{3}-\d{4}\b", "contacting your local poison control center", s, flags=re.I)
    s = re.sub(r"call(?:ing)?\s+(?:the\s+)?(?:national\s+)?poison\s+control\s+center\s+(?:at\s+)?contacting your local poison control center", "contact your local poison control center or emergency medical services", s, flags=re.I)
    s = re.sub(r"\bcontacting your local poison control center\s+or\s+visiting\s+the\s+website,?\s*", "your specialist or local pregnancy registry", s, flags=re.I)
    s = re.sub(r"\bcontact\s+contacting your local poison control center\b", "contact your local poison control center", s, flags=re.I)
    # Strip Word / template boilerplate
    s = re.sub(r"\bClick here to enter Warnings\b\s*", "", s, flags=re.I)
    s = re.sub(r"\bError!\s*Hyperlink reference not valid\.?", "", s, flags=re.I)
    # Strip stray FDA inline section refs and symbols
    s = re.sub(r"\(\s*\d+(?:\.\d+)+(?:\s*,\s*\d+(?:\.\d+)*)*\s*\)?", "", s)
    s = re.sub(r"\(\s*\)", "", s)
    s = re.sub(r"[†‡●■▪◉•]", " ", s)
    s = re.sub(r"(?:^|\s)\*\s+", " ", s)
    # Ciprofloxacin exact concatenated numeric dose ranges (and similar verified tokens)
    if iid == 917:
        s = s.replace("3050 mL/min", "30-50 mL/min")
        s = s.replace("529 mL/min", "5-29 mL/min")
        s = s.replace("250500 mg", "250-500 mg")
        s = re.sub(r"\s+Plague\.$", ".", s)
    # Extra dropped initials
    for pat, repl in EXTRA_CONTEXT_RULES:
        s = pat.sub(repl, s)
    def _wm(m):
        return m.group(1) + EXTRA_DROPPED_MAP.get(m.group(2), m.group(2))
    s = re.sub(rf"({BOUNDARY})([A-Z][a-z]{{3,22}})\b", _wm, s)
    # Bare leading "® is indicated" or "Is contraindicated"
    s = re.sub(r"^\s*®\s+is\s+indicated\b", f"{drug_name} is indicated", s)
    s = re.sub(r"^(\d+\.\s*)?®\s+is\s+indicated\b", lambda m: f"{m.group(1) or ''}{drug_name} is indicated", s)
    s = re.sub(r"^(1\.\s*)Is\s+contraindicated\b", lambda m: f"{m.group(1) or ''}{drug_name} is contraindicated", s)
    # Strip repeated leading bullet numbers BEFORE splitting sentences so "1. Adults" never splits into "1.\nAdults".
    pre_lines = []
    for raw_ln in s.split("\n"):
        ln_clean = strip_all_leading_numbers(raw_ln)
        if not ln_clean or EMPTY_OR_STUB_RE.match(ln_clean):
            continue
        pre_lines.append(ln_clean)
    s = "\n".join(pre_lines)
    # Split fused adult/pediatric dosing sentences onto separate bullets
    if field == "how_to_take":
        s = re.sub(
            r"(\.)\s+(?=(?:Adults?(?:\s+and\s+(?:adolescents|children)\s+\d+|\s*:|\s+patients?)|"
            r"Pediatric(?:\s+patients?|\s+starting|\s+dosing|\s*:)|"
            r"The\s+usual\s+initial\s+antihypertensive))",
            "\n",
            s,
        )
    # Normalize per-line whitespace, remove empty noise headers & fix spacing
    raw_lines = [strip_all_leading_numbers(ln) for ln in s.split("\n") if ln.strip()]
    kept = []
    for ln in raw_lines:
        ln = re.sub(r"[ \t]{2,}", " ", ln)
        ln = re.sub(r"\s+([,.;:])", r"\1", ln)
        ln = re.sub(r"^\s*\]\s*", "", ln)
        ln = ln.strip(" -*;:,/")
        if not ln or EMPTY_OR_STUB_RE.match(ln):
            continue
        if NOISE_HEADER_LINES.match(ln):
            continue
        if field == "summary":
            kept.append(ln)
            continue
        if ln[0].islower():
            ln = ln[0].upper() + ln[1:]
        if ln[-1] not in ".!?)":
            ln += "."
        kept.append(ln)

    if not kept:
        return None
    if field == "summary":
        joined = " ".join(kept)
        if joined and joined[0].islower():
            joined = joined[0].upper() + joined[1:]
        if joined and joined[-1] not in ".!?)":
            joined += "."
        return joined
    # Merge dangling colon-header lines cleanly with the following bullet(s).
    merged = []
    i = 0
    while i < len(kept):
        cur = kept[i]
        if DANGLING_HEADER_RE.search(cur) and i + 1 < len(kept):
            nxt = kept[i + 1]
            cur_stem = cur[:-1].rstrip()
            if nxt[0].isupper() and not re.match(r"^[A-Z][A-Z0-9\s]+$", nxt[:8]):
                nxt_join = nxt
            else:
                nxt_join = nxt
            merged.append(f"{cur_stem}: {nxt_join}")
            i += 2
            continue
        # Drop pure trailing dangling fragment if nothing follows (except short legitimate sentences).
        if DANGLING_HEADER_RE.search(cur) and len(cur) < 70 and i == len(kept) - 1:
            if len(merged) >= 1:
                i += 1
                continue
        merged.append(cur)
        i += 1
    if not merged:
        return None
    return "\n".join(f"{idx}. {ln}" for idx, ln in enumerate(merged, 1))


def restore_dangling_from_raw(en_val: str, raw_val: str, field: str) -> str:
    """If summary or core field still ends with a dangling header, pull continuation from raw."""
    if not en_val or not raw_val:
        return en_val
    if not DANGLING_HEADER_RE.search(en_val.strip()):
        return en_val
    # Clean raw string minimally
    r = html.unescape(raw_val)
    r = re.sub(r"\(\s*\d+(?:\.\d+)+(?:\s*,\s*\d+(?:\.\d+)*)*\s*\)", "", r)
    r = re.sub(r"\[see [^\]]+\]", "", r, flags=re.I)
    r = re.sub(r"[•▪●■†‡]", " ", r)
    r = re.sub(r"\s+", " ", r).strip()

    stem = en_val.strip().split("\n")[-1]
    stem = re.sub(r"^\d+\.\s*", "", stem).rstrip(". ")
    key = stem[-28:].lower() if len(stem) >= 20 else stem.lower()
    pos = r.lower().find(key)
    if pos < 0:
        return en_val
    tail = r[pos + len(key):].lstrip(" :;,-")
    if len(tail) < 12:
        return en_val
    # Take up to the first full sentence (or ~200 chars at sentence boundary)
    m = re.match(r"^(.{12,220}?[.!?])(?:\s|$)", tail)
    if m:
        cont = m.group(1).strip()
        lines = en_val.split("\n")
        prefix = re.match(r"^(\d+\.\s*)", lines[-1])
        pstr = prefix.group(1) if prefix else ""
        lines[-1] = f"{pstr}{stem}: {cont}"
        return "\n".join(lines)
    return en_val


def priority_score(ing_id: int, ing_name: str, has_mono: int, has_bnf: bool):
    """Lower tuple = higher clinical priority for primary ingredient/BNF assignment."""
    nl = (ing_name or "").lower().strip()
    if ing_id in COMBO_PREFERRED_IDS:
        tier = -10
    elif ing_id in ANCHOR_PRIMARY_IDS:
        tier = 0
    elif nl in LOW_PRIORITY_NAMES:
        tier = LOW_PRIORITY_NAMES[nl]
    elif any(k in nl for k in ("vitamin ", "extract", "oil", "menthol", "camphor", "caffeine", "ascorbic")):
        tier = 78
    elif "/" in nl and has_mono:
        tier = 5
    else:
        tier = 20
    return (tier, 0 if has_bnf else 1, 0 if has_mono else 1, ing_id)


def main():
    extract_fn, lexicons, orig_dose_extractor = load_helpers()

    conn = sqlite3.connect(OUT_DB)
    raw_conn = sqlite3.connect(f"file:{RAW_DB}?mode=ro", uri=True)
    conn.execute("PRAGMA journal_mode=OFF;")
    conn.execute("PRAGMA synchronous=OFF;")

    # Ensure display_order column exists on product_ingredients (idempotent).
    pi_cols = [r[1] for r in conn.execute("PRAGMA table_info(product_ingredients)").fetchall()]
    if "display_order" not in pi_cols:
        conn.execute("ALTER TABLE product_ingredients ADD COLUMN display_order INTEGER NOT NULL DEFAULT 100")

    # --------------------------------------------------------------
    # 1. Major single-ingredient BNF misclassifications
    # --------------------------------------------------------------
    # Move Ibuprofen (1245) -> 10/1001/100101 (NSAIDs)
    conn.execute(
        "UPDATE ingredients SET bnf_chapter_code='10', bnf_section_code='1001', bnf_paragraph_code='100101' WHERE id=1245"
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='10', bnf_section_code='1001', bnf_paragraph_code='100101'
        WHERE id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=1245)
        """
    )
    # Move Celecoxib (722) -> 10/1001/100101 (NSAIDs)
    conn.execute(
        "UPDATE ingredients SET bnf_chapter_code='10', bnf_section_code='1001', bnf_paragraph_code='100101' WHERE id=722"
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='10', bnf_section_code='1001', bnf_paragraph_code='100101'
        WHERE id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=722)
        """
    )
    # Move Prednisolone (122) -> 06/0603/060302 (Systemic Corticosteroids); keep rectal products in 01/0107/010702.
    conn.execute(
        "UPDATE ingredients SET bnf_chapter_code='06', bnf_section_code='0603', bnf_paragraph_code='060302' WHERE id=122"
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='06', bnf_section_code='0603', bnf_paragraph_code='060302'
        WHERE id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=122)
          AND COALESCE(route, '') <> 'Rectal'
          AND LOWER(trade_name) NOT LIKE '%supp%'
          AND LOWER(trade_name) NOT LIKE '%enema%'
        """
    )
    # Move Budesonide (69) ingredient & inhaled/nasal/spray products -> 03/0302/030200; keep oral GI & rectal in 01/0105/010502.
    conn.execute(
        "UPDATE ingredients SET bnf_chapter_code='03', bnf_section_code='0302', bnf_paragraph_code='030200' WHERE id=69"
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='03', bnf_section_code='0302', bnf_paragraph_code='030200'
        WHERE id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=69)
          AND (
              COALESCE(route, '') IN ('Inhalation', 'Nasal', 'Spray')
              OR LOWER(trade_name) LIKE '%inhal%'
              OR LOWER(trade_name) LIKE '%turbuhaler%'
              OR LOWER(trade_name) LIKE '%pulmicort%'
              OR LOWER(trade_name) LIKE '%nasal%'
              OR LOWER(trade_name) LIKE '%nebul%'
              OR LOWER(trade_name) LIKE '%symbicort%'
              OR LOWER(trade_name) LIKE '%rhinocort%'
          )
          AND LOWER(trade_name) NOT LIKE '%entocort%'
          AND LOWER(trade_name) NOT LIKE '%cortiment%'
          AND LOWER(trade_name) NOT LIKE '%budenofalk%'
          AND COALESCE(route, '') <> 'Rectal'
        """
    )

    # Move Doxylamine Succinate (3770) -> 03/0304/030401 (Antihistamines); combo loop moves
    # products whose primary active is Doxylamine (e.g. doxylamine+pyridoxine antiemetics) while
    # keeping Paracetamol-anchored cold/flu products in 10/1004/040701.
    conn.execute(
        "UPDATE ingredients SET bnf_chapter_code='03', bnf_section_code='0304', bnf_paragraph_code='030401' WHERE id=3770"
    )

    # Fix misplaced ingredients/products in BNF 020602 (Calcium-channel blockers), 020400, and 040701.
    moved_ingredients = []
    moved_products = []

    def _move_ing(ing_id, ch, sec, par):
        row = conn.execute(
            "SELECT id, display_name, bnf_chapter_code, bnf_section_code, bnf_paragraph_code FROM ingredients WHERE id=?",
            (ing_id,),
        ).fetchone()
        if row and (row[2], row[3], row[4]) != (ch, sec, par):
            conn.execute(
                "UPDATE ingredients SET bnf_chapter_code=?, bnf_section_code=?, bnf_paragraph_code=? WHERE id=?",
                (ch, sec, par, ing_id),
            )
            moved_ingredients.append((row[0], row[1], f"{row[2]}/{row[3]}/{row[4]}", f"{ch}/{sec}/{par}"))

    def _move_prods(where_sql, params, ch, sec, par):
        rows = conn.execute(
            f"SELECT id, market, trade_name, bnf_chapter_code, bnf_section_code, bnf_paragraph_code "
            f"FROM products WHERE ({where_sql}) AND (bnf_chapter_code<>? OR bnf_section_code<>? OR bnf_paragraph_code<>?)",
            (*params, ch, sec, par),
        ).fetchall()
        for r in rows:
            conn.execute(
                "UPDATE products SET bnf_chapter_code=?, bnf_section_code=?, bnf_paragraph_code=? WHERE id=?",
                (ch, sec, par, r[0]),
            )
            moved_products.append((r[0], r[1], r[2], f"{r[3]}/{r[4]}/{r[5]}", f"{ch}/{sec}/{par}"))

    # Trimetazidine (287): metabolic antianginal, NOT a CCB -> 02/0206/020603 (Other antianginal drugs).
    _move_ing(287, "02", "0206", "020603")
    _move_prods(
        "id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=287)",
        (),
        "02",
        "0206",
        "020603",
    )
    # Benazepril (3035): ACE inhibitor -> 02/0205/020505; move non-CCB products (Cibadrex, Unitense)
    # while keeping genuine Amlodipine+Benazepril combos in 02/0206/020602.
    _move_ing(3035, "02", "0205", "020505")
    _move_prods(
        "id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=3035) "
        "AND id NOT IN (SELECT product_id FROM product_ingredients WHERE ingredient_id IN (285, 286, 288, 289, 290, 291, 292, 293, 294, 295, 296)) "
        "AND LOWER(scientific_name) NOT LIKE '%amlodipine%' "
        "AND LOWER(scientific_name) NOT LIKE '%lercanidipine%' "
        "AND LOWER(scientific_name) NOT LIKE '%nifedipine%'",
        (),
        "02",
        "0205",
        "020505",
    )
    # Hydrochlorothiazide12. (3606) -> 02/0202/020201 (Thiazides); keep triple-combo product BLOKATENS HCT in 020505.
    _move_ing(3606, "02", "0202", "020201")
    # Chlorthalidone (3255) -> 02/0202/020201 (Thiazides); combos with Atenolol/Azilsartan stay in 020400/020505.
    _move_ing(3255, "02", "0202", "020201")
    # Skeletal muscle relaxants in 040701: Chlorzoxazone (4327) & Orphenadrin (6491) -> 10/1002/100202.
    # Move standalone Orphenadrin (NORFLEX) products to 10/1002/100202; analgesic combos remain with Paracetamol/NSAIDs.
    _move_ing(4327, "10", "1002", "100202")
    _move_ing(6491, "10", "1002", "100202")
    _move_prods(
        "id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=6491) "
        "AND scientific_name NOT LIKE '%+%'",
        (),
        "10",
        "1002",
        "100202",
    )
    # --------------------------------------------------------------
    # 2. Fix trade-name vs stored route conflicts across all products
    # --------------------------------------------------------------
    route_updates = []
    for pid, tn, cur_route in conn.execute("SELECT id, trade_name, route FROM products").fetchall():
        new_route = derive_canonical_route(tn, cur_route)
        if new_route != cur_route:
            route_updates.append((new_route, pid))
    conn.executemany("UPDATE products SET route = ? WHERE id = ?", route_updates)

    # --------------------------------------------------------------
    # 3. Combination-product primary ingredient priority & BNF hijack fix
    # --------------------------------------------------------------
    ing_meta = {
        r[0]: (r[1], r[2], r[3], r[4], r[5])
        for r in conn.execute(
            "SELECT id, display_name, has_monograph, bnf_chapter_code, bnf_section_code, bnf_paragraph_code FROM ingredients"
        ).fetchall()
    }
    prod_rows = conn.execute(
        "SELECT id, market, trade_name, route, bnf_chapter_code, bnf_section_code, bnf_paragraph_code FROM products"
    ).fetchall()
    pi_by_prod = defaultdict(list)
    for pid, iid in conn.execute("SELECT product_id, ingredient_id FROM product_ingredients").fetchall():
        pi_by_prod[pid].append(iid)

    pi_order_updates = []
    prod_bnf_updates = []
    for pid, mkt, tn, route, ch, sec, par in prod_rows:
        linked = pi_by_prod.get(pid, [])
        if not linked:
            continue
        ranked = sorted(
            linked,
            key=lambda iid: priority_score(
                iid,
                ing_meta[iid][0],
                ing_meta[iid][1],
                ing_meta[iid][2] is not None,
            ),
        )
        for order_idx, iid in enumerate(ranked):
            pi_order_updates.append((order_idx, pid, iid))

        if len(ranked) > 1:
            primary_id = ranked[0]
            p_name, p_mono, p_ch, p_sec, p_par = ing_meta[primary_id]
            # Pick highest-priority ingredient that actually has a BNF classification.
            best_bnf = next(
                (ing_meta[i][2:5] for i in ranked if ing_meta[i][2] is not None),
                (ch, sec, par),
            )
            new_ch, new_sec, new_par = best_bnf
            # Special safety check: never leave an electrolyte/vitamin/cold/pain/cosmetic combo under ADHD 0404.
            if new_sec == "0404":
                non_caff = [
                    ing_meta[i][2:5]
                    for i in ranked
                    if i != 634 and ing_meta[i][2] is not None and ing_meta[i][3] != "0404"
                ]
                if non_caff:
                    new_ch, new_sec, new_par = non_caff[0]
                elif "caffeine" in (tn or "").lower() or 634 in linked:
                    # Electrolyte/cosmetic/supplement containing caffeine with no CNS drug -> 09/0906/090603
                    new_ch, new_sec, new_par = ("09", "0906", "090603")
            # For multi-ingredient EG products where the existing product BNF was hijacked by a low-priority ingredient
            # (or previously in 0404/0701/0304 due to Caffeine/Chlorphenamine/etc. over Paracetamol/Ibuprofen), update it!
            if (new_ch, new_sec, new_par) != (ch, sec, par):
                if mkt == "EG" or sec == "0404":
                    prod_bnf_updates.append((new_ch, new_sec, new_par, pid))

    conn.executemany(
        "UPDATE product_ingredients SET display_order = ? WHERE product_id = ? AND ingredient_id = ?",
        pi_order_updates,
    )
    conn.executemany(
        "UPDATE products SET bnf_chapter_code = ?, bnf_section_code = ?, bnf_paragraph_code = ? WHERE id = ?",
        prod_bnf_updates,
    )

    # Specifically ensure LIMITLESS HYDRATE CHARGE (41713) is under 09/0902/090201 (Fluids & Electrolytes).
    conn.execute(
        "UPDATE products SET bnf_chapter_code='09', bnf_section_code='0902', bnf_paragraph_code='090201' WHERE id=41713"
    )
    # Specifically ensure zero Paracetamol/Ibuprofen/Cold/Vitamin/Electrolyte combos remain under 0404.
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='09', bnf_section_code='0902', bnf_paragraph_code='090201'
        WHERE bnf_section_code='0404'
          AND id NOT IN (
              SELECT pi.product_id FROM product_ingredients pi
              WHERE pi.ingredient_id IN (637, 639, 636, 641, 642, 643, 644, 645)
          )
          AND (LOWER(scientific_name) LIKE '%sodium%' OR LOWER(scientific_name) LIKE '%potassium%')
        """
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='10', bnf_section_code='1004', bnf_paragraph_code='040701'
        WHERE bnf_section_code='0404'
          AND id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=684)
        """
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='10', bnf_section_code='1001', bnf_paragraph_code='100101'
        WHERE bnf_section_code='0404'
          AND id IN (SELECT product_id FROM product_ingredients WHERE ingredient_id=1245)
        """
    )
    conn.execute(
        """
        UPDATE products SET bnf_chapter_code='09', bnf_section_code='0906', bnf_paragraph_code='090603'
        WHERE bnf_section_code='0404'
          AND scientific_name LIKE '%+%'
          AND id NOT IN (
              SELECT pi.product_id FROM product_ingredients pi
              JOIN ingredients i ON i.id = pi.ingredient_id
              WHERE i.bnf_section_code = '0404' AND i.id <> 634
          )
        """
    )

    # Create index for fast primary-ordered lookups on product_ingredients.
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_pi_prod_order ON product_ingredients(product_id, display_order)"
    )

    # --------------------------------------------------------------
    # 4. Monograph overrides, neutralizations, junk cleanup & badge recompute
    # --------------------------------------------------------------
    raw_monos = {
        r[0]: {f: (v or "") for f, v in zip(TEXT_FIELDS, r[1:])}
        for r in raw_conn.execute(
            f"SELECT ingredient_id, {', '.join(TEXT_FIELDS)} FROM ingredient_monographs WHERE lang='en'"
        ).fetchall()
    }
    ing_names = {r[0]: r[1] for r in conn.execute("SELECT id, display_name FROM ingredients").fetchall()}
    rows = conn.execute(
        f"SELECT ingredient_id, {', '.join(TEXT_FIELDS)}, keywords_json FROM monographs ORDER BY ingredient_id"
    ).fetchall()

    mono_updates = []
    override_count = 0
    neutral_count = 0
    cleaned_count = 0

    for row in rows:
        iid = row[0]
        dname = ing_names.get(iid, f"Ingredient {iid}")
        vals = {f: v for f, v in zip(TEXT_FIELDS, row[1:-1])}
        orig = dict(vals)
        raw_m = raw_monos.get(iid, {})

        # Step 4a: Clean junk, URLs, phones, HTML, dropped initials, fused adult/ped lines, dangling headers.
        for f in TEXT_FIELDS:
            if vals[f]:
                vals[f] = clean_junk_and_initials(vals[f], f, dname, iid)
                if vals[f] and f in ("summary", "what_it_is_for", "how_to_take", "who_can_cannot_take"):
                    vals[f] = restore_dangling_from_raw(vals[f], raw_m.get(f, ""), f)

        # Step 4b: Apply verified route-neutral / high-alert monograph overrides.
        touched_override = False
        if iid in MONOGRAPH_OVERRIDES:
            for col, new_text in MONOGRAPH_OVERRIDES[iid].items():
                vals[col] = new_text
            touched_override = True
            override_count += 1
        elif iid in NEUTRALIZE_IDS:
            vals["summary"] = (
                f"{dname}: verify official prescribing or product labeling for approved indications, "
                "route-specific dosing, and safety profile (EDA / UK BNF)."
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
                vals[col] = None
            vals["how_to_take"] = ROUTE_VERIFY_LINE
            touched_override = True
            neutral_count += 1

        # Step 4b2: Global idempotent normalization across ALL 11 fields.
        for f in TEXT_FIELDS:
            vals[f] = normalize_numbered_field(vals[f], is_summary=(f == "summary"))

        # Step 4c: Recompute keywords_json cleanly with Fix 7 false-badge guards across ALL 2,425 monographs.
        kw_map = {}
        for k in SECTION_LIMITS:
            val = vals[k]
            if val:
                kws = extract_keywords_clean(val, k, extract_fn, lexicons, orig_dose_extractor)
                if kws:
                    kw_map[k] = kws
        # Preserve explicit Pain Relief badge on Codeine (avoid respiratory depression -> Depression).
        if iid == 488:
            kw_map["what_it_is_for"] = ["Pain Relief"]
        new_kw = json.dumps(kw_map, ensure_ascii=True)

        if touched_override or new_kw != (row[-1] or "{}") or any(vals[f] != orig[f] for f in TEXT_FIELDS):
            if any(vals[f] != orig[f] for f in TEXT_FIELDS):
                cleaned_count += 1
            mono_updates.append(tuple(vals[f] for f in TEXT_FIELDS) + (new_kw, iid))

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
        mono_updates,
    )

    # --------------------------------------------------------------
    # 5. Recompute cached BNF chapter/section/paragraph & ingredient counts
    # --------------------------------------------------------------
    conn.execute(
        """
        UPDATE bnf_chapters SET
            eg_count = (SELECT COUNT(*) FROM products p WHERE p.bnf_chapter_code = bnf_chapters.code AND p.market = 'EG'),
            uk_count = (SELECT COUNT(*) FROM products p WHERE p.bnf_chapter_code = bnf_chapters.code AND p.market = 'UK')
        """
    )
    conn.execute(
        """
        UPDATE bnf_sections SET
            eg_count = (SELECT COUNT(*) FROM products p WHERE p.bnf_section_code = bnf_sections.code AND p.market = 'EG'),
            uk_count = (SELECT COUNT(*) FROM products p WHERE p.bnf_section_code = bnf_sections.code AND p.market = 'UK')
        """
    )
    conn.execute(
        """
        UPDATE bnf_paragraphs SET
            eg_count = (SELECT COUNT(*) FROM products p WHERE p.bnf_paragraph_code = bnf_paragraphs.code AND p.market = 'EG'),
            uk_count = (SELECT COUNT(*) FROM products p WHERE p.bnf_paragraph_code = bnf_paragraphs.code AND p.market = 'UK')
        """
    )
    conn.execute(
        """
        UPDATE ingredients SET
            eg_product_count = (SELECT COUNT(*) FROM product_ingredients pi JOIN products p ON p.id = pi.product_id WHERE pi.ingredient_id = ingredients.id AND p.market = 'EG'),
            uk_product_count = (SELECT COUNT(*) FROM product_ingredients pi JOIN products p ON p.id = pi.product_id WHERE pi.ingredient_id = ingredients.id AND p.market = 'UK')
        """
    )

    conn.commit()
    conn.execute("ANALYZE;")
    conn.execute("VACUUM;")
    raw_conn.close()
    conn.close()

    # Atomic re-compression into Flutter asset
    temp = ASSET_GZ.with_suffix(".tmp")
    with OUT_DB.open("rb") as src, gzip.open(temp, "wb", compresslevel=9) as dst:
        shutil.copyfileobj(src, dst)
    temp.replace(ASSET_GZ)

    print(f"Moved ingredients: {len(moved_ingredients)}")
    for mi in moved_ingredients:
        print(f"  ING [{mi[0]}] {mi[1]}: {mi[2]} -> {mi[3]}")
    print(f"Moved products (explicit BNF fixes): {len(moved_products)}")
    for mp in moved_products:
        print(f"  PROD [{mp[0]}] ({mp[1]}) {mp[2]}: {mp[3]} -> {mp[4]}")
    print(f"Route conflicts fixed: {len(route_updates)}")
    print(f"Combo product BNF chapters updated: {len(prod_bnf_updates)}")
    print(f"product_ingredients display_order rows set: {len(pi_order_updates)}")
    print(f"Monographs updated (incl. keywords): {len(mono_updates)} (text changed: {cleaned_count}, overrides: {override_count}, neutralized: {neutral_count})")


if __name__ == "__main__":
    main()
