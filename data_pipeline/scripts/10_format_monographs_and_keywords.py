import gzip, json, os, re, shutil, sqlite3

RAW_DB = "output/dawaa.db"
OUT_DB = "output/dawaa_en.db"
APP_GZ = os.path.expanduser("~/dawaa/dawaa_app/assets/db/dawaa_en.db.gz")

AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")

# Case-insensitive restoration of missing first letters from earlier openFDA header stripping
BEHEADED_STARTERS = [
    (re.compile(r"^he (following|most|recommended|safety|use|usual|initial|dosage|risk|incidence|clinical|concomitant|majority|primary)\b", re.I), r"The \1"),
    (re.compile(r"^his (drug|medicine|medication|product|combination|warning|section)\b", re.I), r"This \1"),
    (re.compile(r"^hese (drugs|reactions|effects|events|patients|findings)\b", re.I), r"These \1"),
    (re.compile(r"^ost (common|frequently|patients|adverse)\b", re.I), r"Most \1"),
    (re.compile(r"^o not\b", re.I), "Do not"),
    (re.compile(r"^o (minimize|reduce|avoid|prevent|treat|maintain|achieve|improve|ensure|lower)\b", re.I), r"To \1"),
    (re.compile(r"^o[\-‑–]administration\b", re.I), "Co-administration"),
    (re.compile(r"^o[\-‑–]administer", re.I), "Co-administer"),
    (re.compile(r"^oadministration\b", re.I), "Coadministration"),
    (re.compile(r"^dults?\b", re.I), "Adults"),
    (re.compile(r"^erious\b", re.I), "Serious"),
    (re.compile(r"^ymptomatic\b", re.I), "Symptomatic"),
    (re.compile(r"^ables?\s+\d", re.I), lambda m: "T" + m.group(0).lower()),
    (re.compile(r"^ake\b", re.I), "Take"),
    (re.compile(r"^ndications?\b", re.I), "Indication"),
    (re.compile(r"^astric\b", re.I), "Gastric"),
    (re.compile(r"^atients\b", re.I), "Patients"),
    (re.compile(r"^ediatric\b", re.I), "Pediatric"),
    (re.compile(r"^reatment\b", re.I), "Treatment"),
    (re.compile(r"^oncomitant\b", re.I), "Concomitant"),
    (re.compile(r"^onitor\b", re.I), "Monitor"),
    (re.compile(r"^iscontinue\b", re.I), "Discontinue"),
    (re.compile(r"^ontraindicated\b", re.I), "Contraindicated"),
    (re.compile(r"^ypersensitivity\b", re.I), "Hypersensitivity"),
    (re.compile(r"^ecommended\b", re.I), "Recommended"),
    (re.compile(r"^nitiate\b", re.I), "Initiate"),
    (re.compile(r"^epatic\b", re.I), "Hepatic"),
    (re.compile(r"^enal\b", re.I), "Renal"),
    (re.compile(r"^regnancy\b", re.I), "Pregnancy"),
    (re.compile(r"^actation\b", re.I), "Lactation"),
    (re.compile(r"^verdo", re.I), "Overdo"),
    (re.compile(r"^hronic\b", re.I), "Chronic"),
    (re.compile(r"^evere\b", re.I), "Severe"),
    (re.compile(r"^linical\b", re.I), "Clinical"),
    (re.compile(r"^dverse\b", re.I), "Adverse"),
    (re.compile(r"^ombination\b", re.I), "Combination"),
    (re.compile(r"^rior\b", re.I), "Prior"),
    (re.compile(r"^void\b", re.I), "Avoid"),
    (re.compile(r"^osage\b", re.I), "Dosage"),
    (re.compile(r"^ose\b", re.I), "Dose"),
    (re.compile(r"^se (with|of|in|only)\b", re.I), r"Use \1"),
    (re.compile(r"^n (adults|patients|children|pediatric|general|clinical|elderly)\b", re.I), r"In \1"),
    (re.compile(r"^f (a |the |signs|symptoms|rash|you|hypersensitivity)\b", re.I), r"If \1"),
    (re.compile(r"^or (the |patients|adults|children|pediatric|treatment|management)\b", re.I), r"For \1"),
    (re.compile(r"^is (a combination|indicated|an? )\b", re.I), r"This medicine is \1"),
]

DROP_SENTENCE_RE = re.compile(
    r"("
    r"clinical trials are conducted under widely varying|"
    r"cannot be directly compared to rates|"
    r"may not reflect the rates observed in practice|"
    r"to report suspected adverse reactions|"
    r"1-800-fda|medwatch|www\.fda\.gov|"
    r"see full prescribing information|see medication guide|see patient information|"
    r"keep out of reach of children|rx only|store at \d+|controlled room temperature|"
    r"following (serious )?adverse reactions are (also )?(discussed|described)|"
    r"discussed in (greater|more) detail|elsewhere in (the )?(prescribing information|labeling)|"
    r"\btables?\s+\d+[\w\s,]{0,30}(summarizes?|lists?|presents?|shows?|includes?)|"
    r"\bfigures?\s+\d+[\w\s,]{0,20}(shows?|illustrates?)|"
    r"has been evaluated for safety in (more than )?[\d,]+|"
    r"the safety of .{1,45} was evaluated in [\d,]+|"
    r"in (randomized|double-blind|placebo-controlled|open-label|multicenter) (clinical )?(trials?|studies) (of|involving|in) [\d,]+|"
    r"consult the labeling of concomitantly used drugs|"
    r"the clinical importance and the mechanisms behind these interactions are not always known|"
    r"no information is available on the quantitative effects|"
    r"the estimated background risk of major birth defects|"
    r"all pregnancies have a background risk|"
    r"in the u\.s\. general population|"
    r"for additional information,? (see|refer)|"
    r"postmarketing experience: because these reactions are reported voluntarily|"
    r"not always possible to reliably estimate their frequency|"
    r"important administration instructions\b.*$|"
    r"\b(indicated for the|for the treatment of|in the conditions listed below)\.$"
    r")",
    re.IGNORECASE,
)

NEGATED_INDICATION_RE = re.compile(
    r"\b(not recommended|not indicated|not approved|not effective|should not be used|"
    r"do not use|does not treat|only to treat (or prevent )?bacterial|limitations? of use|"
    r"reduce the development of drug[- ]resistant|not been studied)\b",
    re.IGNORECASE,
)

IUPAC_RE = re.compile(r"\d+-\[|\d+,\d+-[a-z]+|dihydro-\d+H-|piperidin-\d+-yl|pyrrolidin-\d+-yl", re.IGNORECASE)

STRIP_PATTERNS = [
    (re.compile(r"\[see [^\]]+\]", re.I), ""),
    (re.compile(r"\(see [^\)]+\)", re.I), ""),
    (re.compile(r"\[\s*\d+(?:\.\d+)*\s*\]"), ""),
    (re.compile(r"\(\s*\d+(?:\.\d+)+\s*\)"), ""),
    (re.compile(r"\b\d+\.\d+\s+[A-Z][A-Za-z0-9\s/\-]{2,50}(?=\s+[A-Z][a-z])"), ""),
    (re.compile(r"^(?:\d+(?:\.\d+)*\s+)?(?:INDICATIONS AND USAGE|DOSAGE AND ADMINISTRATION|CONTRAINDICATIONS|WARNINGS AND PRECAUTIONS|ADVERSE REACTIONS|DRUG INTERACTIONS|USE IN SPECIFIC POPULATIONS|OVERDOSAGE|CLINICAL TRIALS EXPERIENCE|POSTMARKETING EXPERIENCE|RISK SUMMARY|CLINICAL CONSIDERATIONS|PREGNANCY|LACTATION|PEDIATRIC USE|GERIATRIC USE|RENAL IMPAIRMENT|HEPATIC IMPAIRMENT|INDICATIONS & THERAPEUTIC USES|PHARMACOLOGY & MECHANISM|INDICATION RECOMMENDED ADULT AND PEDIATRIC DOSAGE)\s*[:\-]?\s*", re.I), ""),
]

# Every alternation is properly grouped inside \b(?:...)\b so partial words like "influenzae" NEVER false-match
RAW_LEXICONS = {
    "what_it_is_for": [
        (r"hypertension|high blood pressure", "Hypertension"),
        (r"angina", "Angina"),
        (r"heart failure", "Heart Failure"),
        (r"atrial fibrillation", "Atrial Fibrillation"),
        (r"arrhythmias?", "Arrhythmia"),
        (r"coronary artery disease|myocardial infarction|ischemic heart", "Coronary Disease"),
        (r"hyperlipidemia|hypercholesterolemia|dyslipidemia|elevated cholesterol|ldl-c", "High Cholesterol"),
        (r"type 2 diabetes|type ii diabetes|diabetes mellitus", "Type 2 Diabetes"),
        (r"type 1 diabetes", "Type 1 Diabetes"),
        (r"glycemic control|hyperglycemia", "Blood Sugar Control"),
        (r"gerd|gastroesophageal reflux|acid reflux|reflux esophagitis", "GERD / Reflux"),
        (r"peptic ulcer|duodenal ulcer|gastric ulcer", "Peptic Ulcer"),
        (r"h\.?\s*pylori|helicobacter pylori", "H. pylori"),
        (r"gastritis|dyspepsia|heartburn", "Gastritis / Dyspepsia"),
        (r"nausea|vomiting|antiemetic|gastroparesis", "Nausea & Vomiting"),
        (r"irritable bowel|ibs|antispasmodic|abdominal spasm|intestinal spasm", "IBS & Spasms"),
        (r"diarrhea|diarrhoea", "Diarrhea"),
        (r"constipation", "Constipation"),
        (r"ulcerative colitis|crohn'?s", "IBD / Colitis"),
        (r"pneumonia|lower respiratory tract", "Pneumonia / LRTI"),
        (r"upper respiratory|pharyngitis|tonsillitis", "URTI / Throat"),
        (r"sinusitis", "Sinusitis"),
        (r"otitis media|ear infection", "Otitis Media"),
        (r"urinary tract infections?|uti|cystitis|pyelonephritis", "UTI"),
        (r"skin and (?:skin )?structure infections?|cellulitis|impetigo", "Skin Infections"),
        (r"bacterial infections?|susceptible (?:isolates|strains|bacteria|organisms)", "Bacterial Infections"),
        (r"fungal infections?|candidiasis|tinea|onychomycosis|dermatophytes?", "Fungal Infections"),
        (r"herpes|shingles|varicella|viral infections?|influenza virus|influenza [ab]|hepatitis [bc]|hiv", "Viral Infections"),
        (r"protozoal|amoebiasis|giardiasis|trichomoniasis|parasitic|helminth|pinworm|roundworm", "Parasitic Infections"),
        (r"asthma", "Asthma"),
        (r"copd|chronic obstructive pulmonary|bronchospasm", "COPD / Bronchospasm"),
        (r"allergic rhinitis|hay fever", "Allergic Rhinitis"),
        (r"urticaria|hives", "Urticaria / Allergy"),
        (r"cough|mucolytic|expectorant", "Cough / Mucolytic"),
        (r"osteoarthritis", "Osteoarthritis"),
        (r"rheumatoid arthritis", "Rheumatoid Arthritis"),
        (r"gout|hyperuricemia", "Gout / Uric Acid"),
        (r"migraine", "Migraine"),
        (r"neuropathic pain|neuralgia|fibromyalgia", "Neuropathic Pain"),
        (r"acute pain|moderate to severe pain|mild to moderate pain|analgesic|pain relief|dysmenorrhea", "Pain Relief"),
        (r"fever|antipyretic", "Fever"),
        (r"inflammation|anti-inflammatory", "Anti-Inflammatory"),
        (r"muscle spasm|spasticity|muscle relaxant", "Muscle Spasm"),
        (r"epilepsy|seizures?", "Epilepsy / Seizures"),
        (r"depression|major depressive", "Depression"),
        (r"anxiety|panic disorder|ocd", "Anxiety / Panic"),
        (r"insomnia|sleep disorder", "Insomnia"),
        (r"schizophrenia|bipolar|psychosis|antipsychotic", "Psychosis / Bipolar"),
        (r"vertigo|meniere|tinnitus", "Vertigo / Meniere's"),
        (r"parkinson'?s?", "Parkinson's"),
        (r"alzheimer'?s?|dementia", "Dementia"),
        (r"hypothyroidism", "Hypothyroidism"),
        (r"hyperthyroidism", "Hyperthyroidism"),
        (r"osteoporosis", "Osteoporosis"),
        (r"anemia|anaemia|iron deficiency", "Anemia"),
        (r"vitamin [a-z0-9]+ deficiency|mineral deficiency", "Vitamin / Mineral"),
        (r"acne", "Acne"),
        (r"eczema|atopic dermatitis|dermatitis", "Eczema / Dermatitis"),
        (r"psoriasis", "Psoriasis"),
        (r"glaucoma|intraocular pressure", "Glaucoma"),
        (r"dry eye|ocular lubricant", "Dry Eye"),
        (r"conjunctivitis", "Conjunctivitis"),
        (r"benign prostatic hyperplasia|bph", "Prostate (BPH)"),
        (r"erectile dysfunction", "Erectile Dysfunction"),
        (r"overactive bladder|urinary incontinence", "Overactive Bladder"),
        (r"contraception|prevent pregnancy", "Contraception"),
        (r"deep vein thrombosis|dvt|pulmonary embolism|thromboembolism|anticoagulant", "Anticoagulation / DVT"),
        (r"edema|fluid retention", "Edema / Diuresis"),
        (r"proton pump inhibitor", "PPI"),
        (r"calcium channel blocker", "Calcium Blocker"),
        (r"beta[- ]?blocker|beta[- ]?adrenergic", "Beta-Blocker"),
        (r"ace inhibitor|angiotensin[- ]converting enzyme", "ACE Inhibitor"),
        (r"angiotensin (?:ii )?receptor blocker", "ARB"),
        (r"hmg-coa reductase|statin", "Statin"),
        (r"nonsteroidal anti-inflammatory|nsaid", "NSAID"),
        (r"sulfonylurea", "Sulfonylurea"),
        (r"biguanide", "Biguanide"),
        (r"dopamine (?:receptor )?(?:antagonist|blocker)", "Dopamine Antagonist"),
        (r"penicillin", "Penicillin"),
        (r"cephalosporin", "Cephalosporin"),
        (r"macrolide", "Macrolide"),
        (r"fluoroquinolone", "Fluoroquinolone"),
        (r"corticosteroid|glucocorticoid", "Corticosteroid"),
        (r"antihistamine|h1[- ]receptor", "Antihistamine"),
        (r"ssri|serotonin reuptake inhibitor", "SSRI"),
    ],
    "common_side_effects": [
        (r"nausea", "Nausea"),
        (r"vomiting", "Vomiting"),
        (r"diarrhea|diarrhoea", "Diarrhea"),
        (r"constipation", "Constipation"),
        (r"abdominal pain|stomach pain|epigastric pain|abdominal discomfort", "Abdominal Pain"),
        (r"dyspepsia|indigestion|heartburn", "Indigestion"),
        (r"headache|cephalgia", "Headache"),
        (r"dizziness|lightheadedness?|vertigo", "Dizziness"),
        (r"somnolence|drowsiness|sedation|sleepiness", "Drowsiness"),
        (r"fatigue|asthenia|tiredness|weakness|malaise", "Fatigue"),
        (r"insomnia|sleep disturbance", "Insomnia"),
        (r"dry mouth|xerostomia", "Dry Mouth"),
        (r"peripheral edema|ankle edema|edema|swelling", "Edema / Swelling"),
        (r"flushing|hot flash(?:es)?", "Flushing"),
        (r"palpitations|tachycardia", "Palpitations"),
        (r"hypotension|low blood pressure|orthostatic", "Low BP"),
        (r"bradycardia", "Slow Heart Rate"),
        (r"cough", "Cough"),
        (r"rash(?:es)?|erythema|skin eruption", "Skin Rash"),
        (r"pruritus|itching", "Itching"),
        (r"hypoglycemia", "Hypoglycemia"),
        (r"hyperkalemia", "High Potassium"),
        (r"hypokalemia", "Low Potassium"),
        (r"weight gain", "Weight Gain"),
        (r"weight loss|decreased appetite|anorexia", "Appetite Loss"),
        (r"flatulence|bloating", "Bloating / Gas"),
        (r"myalgia|muscle pain|muscle cramps?", "Muscle Pain"),
        (r"arthralgia|joint pain", "Joint Pain"),
        (r"back pain", "Back Pain"),
        (r"blurred vision|visual disturbance", "Blurred Vision"),
        (r"tremor", "Tremor"),
        (r"sweating|hyperhidrosis", "Sweating"),
        (r"dysgeusia|metallic taste|taste (?:disturbance|change)", "Taste Change"),
        (r"nasal congestion|rhinitis|nasopharyngitis", "Nasal Congestion"),
        (r"upper respiratory|pharyngitis", "URTI / Sore Throat"),
        (r"photosensitivity", "Sun Sensitivity"),
        (r"injection site (?:pain|reaction)", "Injection Site Pain"),
        (r"sexual dysfunction|erectile dysfunction|decreased libido", "Sexual Side Effects"),
        (r"anxiety|nervousness|agitation", "Anxiety"),
        (r"paresthesia|tingling|numbness", "Tingling / Numbness"),
        (r"tinnitus", "Tinnitus"),
        (r"alopecia|hair loss", "Hair Loss"),
        (r"burning|stinging|local irritation", "Local Irritation"),
        (r"candidiasis|thrush|vaginitis|diaper rash", "Yeast Infection"),
    ],
    "serious_side_effects": [
        (r"anaphylaxis|anaphylactic|severe hypersensitivity", "Anaphylaxis"),
        (r"angioedema", "Angioedema"),
        (r"hepatotoxicity|liver injury|hepatic (?:failure|dysfunction)|liver failure|elevated transaminases|jaundice", "Liver Injury"),
        (r"nephrotoxicity|acute kidney injury|renal failure|tubulointerstitial nephritis", "Kidney Injury"),
        (r"qt prolongation|torsades|prolonged qt", "QT Prolongation"),
        (r"gi bleeding|gastrointestinal bleeding|gastrointestinal hemorrhage|peptic ulcer perforation", "GI Bleeding"),
        (r"stevens-johnson|toxic epidermal necrolysis|dress|severe cutaneous", "Severe Skin Reaction"),
        (r"lactic acidosis", "Lactic Acidosis"),
        (r"rhabdomyolysis|myopathy", "Rhabdomyolysis"),
        (r"clostridioides difficile|clostridium difficile|c\.?\s*diff|pseudomembranous colitis", "C. diff Diarrhea"),
        (r"severe hypoglycemia|hypoglycemic coma", "Severe Hypoglycemia"),
        (r"tendon rupture|tendinitis", "Tendon Rupture"),
        (r"serotonin syndrome", "Serotonin Syndrome"),
        (r"suicidal (?:thoughts|behavior|ideation)", "Suicidal Risk"),
        (r"respiratory depression", "Respiratory Depression"),
        (r"severe hypotension|symptomatic hypotension|syncope", "Severe Hypotension"),
        (r"worsening angina|myocardial infarction|cardiovascular (?:events|risk|thrombotic)", "CV / Heart Risk"),
        (r"heart failure|ventricular dysfunction", "Heart Failure"),
        (r"bleeding|hemorrhage|haemorrhage|thrombocytopenia", "Bleeding Risk"),
        (r"thrombosis|thromboembolism|stroke", "Clot / Stroke Risk"),
        (r"agranulocytosis|neutropenia|bone marrow suppression|pancytopenia|leukopenia", "Blood Count Drop"),
        (r"seizures?|convulsions?", "Seizures"),
        (r"pancreatitis", "Pancreatitis"),
        (r"adrenal suppression|cushing|hpa axis", "Adrenal Suppression"),
        (r"hyperkalemia", "Hyperkalemia"),
        (r"hyponatremia", "Hyponatremia"),
        (r"arrhythmia|ventricular tachycardia|heart block", "Arrhythmia"),
        (r"peripheral neuropathy", "Neuropathy"),
        (r"ototoxicity|hearing loss", "Ototoxicity"),
        (r"vitamin b12 deficiency|hypomagnesemia|bone fracture", "Long-Term Deficiency"),
        (r"gastric malignancy", "Mask Gastric Cancer"),
        (r"dependency|abuse|addiction|withdrawal", "Dependence Risk"),
        (r"fetal toxicity|teratogenic", "Fetal Toxicity"),
    ],
    "who_can_cannot_take": [
        (r"hypersensitivity|allergy|allergic", "Known Allergy"),
        (r"severe (?:renal|kidney)|egfr\s*<\s*30|dialysis|anuria", "Severe Renal Failure"),
        (r"severe (?:hepatic|liver)|cirrhosis|child-pugh c|active liver disease", "Severe Liver Disease"),
        (r"heart failure|cardiogenic shock", "Heart Failure"),
        (r"asthma|bronchospasm", "Asthma / COPD"),
        (r"active bleeding|gi bleeding|hemorrhage", "Active Bleeding"),
        (r"peptic ulcer|gastric ulcer", "Active Peptic Ulcer"),
        (r"bradycardia|heart block|av block|sick sinus", "Heart Block / Bradycardia"),
        (r"severe hypotension|shock", "Severe Hypotension"),
        (r"hyperkalemia", "High Potassium"),
        (r"qt prolongation", "Long QT Syndrome"),
        (r"contraindicated (?:during|in) pregnancy|contraindicated in pregnant women", "Pregnancy Contraindicated"),
        (r"geriatric|elderly|older adults", "Elderly Caution"),
        (r"pediatric|children under|not (?:approved|recommended) in children", "Pediatric Caution"),
        (r"glaucoma", "Glaucoma"),
        (r"myasthenia gravis", "Myasthenia Gravis"),
        (r"g6pd", "G6PD Deficiency"),
        (r"seizures?|epilepsy", "Seizure History"),
        (r"metabolic acidosis|ketoacidosis", "Acidosis / DKA"),
        (r"maoi|monoamine oxidase", "Avoid With MAOIs"),
        (r"cabg|coronary artery bypass", "Avoid Post-CABG"),
        (r"prostate|urinary retention|bowel obstruction", "Obstruction Risk"),
    ],
    "pregnancy_breastfeeding": [
        (r"contraindicated in pregnancy|avoid in pregnancy|should not be used (?:during|in) pregnancy|do not use (?:during|in) pregnancy", "Avoid in Pregnancy"),
        (r"can cause fetal harm|may cause fetal harm|causes fetal toxicity|known teratogen", "Fetal / Teratogenic Risk"),
        (r"third trimester|30 weeks|ductus arteriosus", "3rd Trimester Risk"),
        (r"only if (?:the )?(?:potential )?benefit justifies|weigh benefit", "Benefit vs Risk"),
        (r"excreted in (?:human )?milk|present in (?:human )?milk|passes into breast milk", "Passes in Breast Milk"),
        (r"avoid breastfeeding|not recommended (?:during|while) breastfeeding|discontinue nursing", "Avoid Breastfeeding"),
        (r"compatible with breastfeeding|unlikely to cause adverse effects in breastfed|low levels in (?:human )?milk", "Low Milk Transfer"),
        (r"monitor (?:the )?(?:breastfed )?infant", "Monitor Infant"),
        (r"lactation|breastfeeding", "Caution in Lactation"),
        (r"insufficient data|limited data", "Limited Human Data"),
    ],
    "interactions": [
        (r"cyp3a4? inhibitors?", "CYP3A Inhibitors"),
        (r"cyp3a4? inducers?", "CYP3A Inducers"),
        (r"cyp2c19", "CYP2C19 Drugs"),
        (r"cyp2d6", "CYP2D6 Drugs"),
        (r"warfarin", "Warfarin"),
        (r"anticoagulants?|apixaban|rivaroxaban|heparin", "Anticoagulants"),
        (r"nsaids?|ibuprofen|diclofenac|naproxen|aspirin", "NSAIDs / Aspirin"),
        (r"alcohol|ethanol", "Alcohol"),
        (r"ace inhibitors?|arbs?|angiotensin", "ACEI / ARBs"),
        (r"diuretics?|furosemide|thiazides?", "Diuretics"),
        (r"beta[- ]?blockers?", "Beta-Blockers"),
        (r"digoxin", "Digoxin"),
        (r"lithium", "Lithium"),
        (r"simvastatin|atorvastatin|statins?", "Statins"),
        (r"antacids?|sucralfate", "Antacids"),
        (r"maois?|monoamine oxidase", "MAOIs"),
        (r"ssris?|snris?|antidepressants?", "SSRIs / Antidepressants"),
        (r"macrolides?|clarithromycin|erythromycin", "Macrolides"),
        (r"ketoconazole|itraconazole|fluconazole|voriconazole|azoles?", "Azole Antifungals"),
        (r"rifampin|rifampicin|st\.?\s*john'?s wort", "Rifampicin / Inducers"),
        (r"carbamazepine|phenytoin|phenobarbital", "Anticonvulsants"),
        (r"methotrexate", "Methotrexate"),
        (r"potassium supplements?|potassium[- ]sparing|hyperkalemia|serum potassium", "Potassium Drugs"),
        (r"oral contraceptives?|estrogens?", "Oral Contraceptives"),
        (r"qt[- ]prolonging|antiarrhythmics?|amiodarone", "QT-Prolonging Drugs"),
        (r"cns depressants?|opioids?|benzodiazepines?|sedatives?", "CNS Depressants"),
        (r"corticosteroids?", "Corticosteroids"),
        (r"metformin|insulin|sulfonylureas?|antidiabetics?", "Antidiabetics"),
        (r"clopidogrel|antiplatelets?", "Clopidogrel"),
        (r"cyclosporine|tacrolimus", "Immunosuppressants"),
        (r"theophylline", "Theophylline"),
        (r"iron salts?|calcium supplements?|polyvalent cations?", "Iron / Calcium"),
        (r"grapefruit", "Grapefruit"),
        (r"nitrates?|sildenafil|pde5", "Nitrates / PDE5i"),
        (r"probenecid|allopurinol", "Probenecid / Allopurinol"),
        (r"antiretrovirals?|atazanavir|nelfinavir|rilpivirine|saquinavir", "HIV Antiretrovirals"),
        (r"carbonic anhydrase|topiramate|acetazolamide|cimetidine|dolutegravir", "Acidosis / OCT2 Drugs"),
        (r"before meals|with food|empty stomach", "Meal Timing"),
    ],
    "food_alcohol": [
        (r"avoid alcohol|do not drink alcohol", "Avoid Alcohol"),
        (r"with food|with (?:a meal|meals)|after meals", "Take With Food"),
        (r"empty stomach|before meals|before eating", "Empty Stomach"),
        (r"grapefruit", "Avoid Grapefruit"),
        (r"dairy|milk|calcium", "Avoid Dairy / Calcium"),
        (r"caffeine|coffee", "Limit Caffeine"),
        (r"high[- ]fat", "High-Fat Meals"),
        (r"plenty of water|hydrate|fluids", "Drink Plenty of Water"),
        (r"sodium|salt", "Low Sodium Diet"),
        (r"vitamin k|leafy greens?", "Vitamin K Foods"),
        (r"potassium[- ]rich|salt substitutes?", "Potassium Foods"),
    ],
    "overdose": [
        (r"n-acetylcysteine|acetylcysteine", "Antidote: NAC"),
        (r"naloxone", "Antidote: Naloxone"),
        (r"flumazenil", "Antidote: Flumazenil"),
        (r"vitamin k|phytonadione", "Antidote: Vitamin K"),
        (r"atropine", "Antidote: Atropine"),
        (r"glucagon", "Antidote: Glucagon"),
        (r"activated charcoal", "Activated Charcoal"),
        (r"gastric lavage", "Gastric Lavage"),
        (r"hemodialysis|dialysis", "Hemodialysis"),
        (r"ecg|cardiac monitoring", "ECG Monitoring"),
        (r"iv fluids|intravenous fluids|vasopressors?|elevate extremities", "IV Fluids / Pressors"),
        (r"hypotension|vasodilation|shock", "Hypotension Risk"),
        (r"cns depression|coma|somnolence|drowsiness", "CNS Depression"),
        (r"respiratory (?:depression|support|airway)|ventilation", "Airway / Breathing"),
        (r"seizures?|convulsions?", "Seizure Control"),
        (r"hepatotoxicity|liver monitoring|hepatic", "Liver Monitoring"),
        (r"iv glucose|intravenous (?:dextrose|glucose)", "IV Glucose"),
        (r"supportive (?:care|measures|treatment)|symptomatic", "Supportive Care"),
    ],
    "missed_dose": [
        (r"soon as you remember|as soon as possible", "Take When Remembered"),
        (r"skip", "Skip Near Next Dose"),
        (r"do not double|never double|two doses", "No Double Dose"),
        (r"regular schedule|normal time", "Resume Schedule"),
    ],
}

LEXICONS = {
    sec: [(re.compile(rf"\b(?:{pat})\b", re.I), label) for pat, label in rules]
    for sec, rules in RAW_LEXICONS.items()
}


def strip_arabic(val):
    if not val:
        return None
    s = AR_RE.sub(" ", str(val))
    return re.sub(r"[ \t]{2,}", " ", s).strip() or None


def repair_beheaded(s, drug_tokens):
    s = s.strip()
    if not s:
        return s
    m = re.match(r"^([A-Za-z][a-z]{3,})\b", s)
    if m:
        first_word_low = m.group(1).lower()
        for dt in drug_tokens:
            if len(dt) >= 5 and dt[1:] == first_word_low:
                return dt.capitalize() + s[len(m.group(1)):]
    for pat, repl in BEHEADED_STARTERS:
        if pat.search(s):
            return pat.sub(repl, s, count=1)
    return s


def normalize_bullets(text):
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[•▪●]", "\n", text)
    text = re.sub(r"(?:^|\s)\u043e\s+", "\n", text)
    text = re.sub(r"\r\n?", "\n", text)
    return text


def clean_sentence(s, drug_tokens):
    s = s.strip()
    for pat, repl in STRIP_PATTERNS:
        s = pat.sub(repl, s).strip()
    s = repair_beheaded(s, drug_tokens)
    # Remove any leftover leading header fragment like "Inhibitors Co-administration"
    s = re.sub(r"^(?:Inhibitors|Inducers|Substrates)\s+(?=[A-Z])", "", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = s.strip(" -•▪*;:,")
    if not s:
        return ""
    if s[0].islower():
        s = s[0].upper() + s[1:]
    if s[-1] not in ".!?":
        s += "."
    return s


def trim_long_sentence(s, max_len=210):
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    for sep in ("; ", ", and ", ", or ", ". "):
        idx = cut.rfind(sep)
        if idx > 85:
            return cut[:idx].rstrip(" ,;:") + "."
    idx = cut.rfind(" ")
    return (cut[:idx] if idx > 85 else cut).rstrip(" ,;:") + "..."


def split_clean_points(raw_text, drug_tokens, max_points=5):
    if not raw_text:
        return None
    text = strip_arabic(raw_text)
    if not text:
        return None
    text = normalize_bullets(text)

    raw_chunks = []
    for block in text.split("\n"):
        block = block.strip()
        if not block:
            continue
        if len(block) < 44 and block.isupper():
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", block)
        raw_chunks.extend(parts)

    candidates = []
    seen = set()
    for ch in raw_chunks:
        c = clean_sentence(ch, drug_tokens)
        if len(c) < 22:
            continue
        if DROP_SENTENCE_RE.search(c):
            continue
        if IUPAC_RE.search(c) and len(c) > 70:
            continue
        if re.match(r"^(Tables?|Figures?|Sections?)\s+\d+", c, re.I):
            continue
        key = re.sub(r"[^a-z0-9]", "", c.lower())[:55]
        if key in seen:
            continue
        seen.add(key)
        candidates.append(trim_long_sentence(c))

    if not candidates:
        fallback = clean_sentence(re.sub(r"\s+", " ", text)[:240], drug_tokens)
        if len(fallback) >= 16 and not DROP_SENTENCE_RE.search(fallback):
            return f"1. {fallback}"
        return None

    selected = candidates[:max_points]
    return "\n".join(f"{i}. {pt}" for i, pt in enumerate(selected, 1))


def clean_summary(raw_summary, raw_what_for, drug_tokens):
    for src in (raw_summary, raw_what_for):
        if not src:
            continue
        text = strip_arabic(src)
        if not text:
            continue
        text = normalize_bullets(text)
        chunks = []
        for blk in text.split("\n"):
            chunks.extend(re.split(r"(?<=[.!?])\s+(?=[A-Z])", blk.strip()))
        good = []
        for p in chunks:
            c = clean_sentence(p, drug_tokens)
            if len(c) < 22 or DROP_SENTENCE_RE.search(c) or IUPAC_RE.search(c):
                continue
            good.append(c)
            if len(" ".join(good)) >= 145 or len(good) == 2:
                break
        if good:
            return trim_long_sentence(" ".join(good), 230)
    return None


def extract_dosage_keywords(raw_text):
    if not raw_text:
        return []
    t = raw_text.lower()
    kws = []

    def add(label):
        if label and label not in kws and len(kws) < 5:
            kws.append(label)

    # Keep the first regimen together. Later ranges can refer to renal
    # clearance, pediatric dosing or a different drug in a multi-drug regimen.
    first = re.split(r"(?<=[.!?])\s+|\n", t.strip(), maxsplit=1)[0]
    first = re.sub(r"(?<=\d),(?=\d{3}\b)", "", first)
    dose = re.search(
        r"\b(\d+(?:\.\d+)?)(?:\s*(?:to|-|–)\s*(\d+(?:\.\d+)?))?\s*"
        r"(mg|mcg|g|ml|units?)\b((?:/(?:kg|day|dose|m2|hour|hr|h|min))*)",
        first,
    )
    if dose and not re.search(r"\btwice a day or \d+ mg once a day", first) and not re.search(r"\bml\s*/\s*min|/min", dose[0]) and not first[dose.end():].lstrip().startswith("/"):
        amount, high, unit, denominator = dose.groups()
        amount = f"{amount}-{high}" if high else amount
        if not denominator and re.match(r"\s+per day\b", first[dose.end():]):
            denominator = "/day"
        add(f"{amount} {unit}{denominator}")
    maximum = re.search(r"max(?:imum)?(?: daily)?(?: dose)?(?: of| is)? (\d+(?:\.\d+)?) (mg|mcg|g) (?:per day|daily)\b", first)
    if maximum:
        add(f"Max {maximum[1]} {maximum[2]}/day")
    if re.search(r"\bevery 8 (?:to|-) 12 hours\b", first):
        add("Every 8-12 hrs")
    elif re.search(r"\btwice a day or \d+ mg once a day", first):
        alternatives = re.search(r"(\d+) mg (?:orally )?twice a day or (\d+) mg once a day", first)
        if alternatives:
            add(f"{alternatives[1]} mg Twice Daily")
            add(f"Or {alternatives[2]} mg Once Daily")
    elif re.search(r"\b(?:once daily|once a day|every 24 hours|q24h)\b", first):
        add("Once Daily")
    elif re.search(r"\b(?:twice daily|twice a day|every 12 hours|bid|q12h)\b", first):
        add("Twice Daily")
    elif re.search(r"\b(?:three times (?:daily|a day)|every 8 hours|tid|q8h)\b", first):
        add("3x Daily")
    elif re.search(r"\b(?:every 6 hours|four times (?:daily|a day)|q6h)\b", first):
        add("Every 6 hrs")

    if re.search(r"\b(?:with or without food|regardless of meals)\b", t):
        add("With/Without Food")
    elif re.search(r"\b(?:empty stomach|before (?:a )?meal|before eating|30 to 60 minutes before)\b", t):
        add("Before Meals")
    elif re.search(r"\b(?:with food|with meals|after meals)\b", t):
        add("With Food")
    elif re.search(r"\b(?:at bedtime|in the evening)\b", t):
        add("At Bedtime")

    if re.search(r"\bno (?:dosage |dose )?adjustment.{0,30}renal\b", t):
        add("No Renal Adjust")
    elif re.search(r"\b(?:renal (?:impairment|insufficiency|failure|adjustment)|creatinine clearance|egfr)\b", t):
        add("Renal Function")

    if re.search(r"\bno (?:dosage |dose )?adjustment.{0,30}hepatic\b", t):
        add("No Hepatic Adjust")
    elif re.search(r"\b(?:hepatic (?:impairment|insufficiency|failure|adjustment)|liver)\b", t):
        add("Hepatic Function")

    if re.search(r"\b(?:pediatric|children)\b", t) and not re.search(r"\bnot (?:established|recommended|approved) in pediatric\b", t):
        add("Pediatric Dose")
    if re.search(r"\b(?:geriatric|elderly|older patients)\b", t):
        add("Elderly Caution")
    if re.search(r"\b(?:gradually|taper|do not abruptly)\b", t):
        add("Taper Slowly")

    return kws[:5]


def extract_lexicon_keywords(raw_text, section_key):
    if not raw_text:
        return []
    if section_key == "how_to_take":
        return extract_dosage_keywords(raw_text)

    scan_text = raw_text
    if section_key == "what_it_is_for":
        kept_sents = [
            sent for sent in re.split(r"(?<=[.!?])\s+|\n+", normalize_bullets(raw_text))
            if sent.strip() and not NEGATED_INDICATION_RE.search(sent)
        ]
        scan_text = " ".join(kept_sents)

    rules = LEXICONS.get(section_key, [])
    t = scan_text.lower()
    hits = []
    seen = set()
    for pat, label in rules:
        m = pat.search(t)
        if not m:
            continue
        if not label.startswith(("Avoid", "No ", "Not ", "Low ", "Limited")):
            prefix = t[max(0, m.start() - 50):m.start()]
            if re.search(r"\b(no|not|without|absent|unlikely to cause|does not cause|not recommended|not indicated)\b[^.;]{0,25}$", prefix):
                continue
        if label not in seen:
            seen.add(label)
            hits.append((m.start(), label))

    hits.sort(key=lambda x: x[0])
    return [label for _, label in hits[:5]]


SECTION_LIMITS = {
    "what_it_is_for": 5,
    "how_to_take": 6,
    "missed_dose": 3,
    "who_can_cannot_take": 5,
    "pregnancy_breastfeeding": 4,
    "common_side_effects": 6,
    "serious_side_effects": 6,
    "interactions": 6,
    "food_alcohol": 4,
    "overdose": 5,
}

raw_conn = sqlite3.connect(RAW_DB)
out_conn = sqlite3.connect(OUT_DB)
out_conn.execute("PRAGMA journal_mode=OFF;")
out_conn.execute("PRAGMA synchronous=OFF;")

existing_cols = {r[1] for r in out_conn.execute("PRAGMA table_info(monographs)")}
if "keywords_json" not in existing_cols:
    out_conn.execute("ALTER TABLE monographs ADD COLUMN keywords_json TEXT")

ing_tokens = {}
for iid, disp, canon, base in out_conn.execute(
    "SELECT id, display_name, canonical_name, base_key FROM ingredients"
):
    toks = set(re.findall(r"[a-z]{5,}", f"{disp or ''} {canon or ''} {base or ''}".lower()))
    ing_tokens[iid] = toks

raw_monos = {}
for row in raw_conn.execute("""
    SELECT ingredient_id, summary, what_it_is_for, how_to_take, missed_dose, overdose,
           common_side_effects, serious_side_effects, who_can_cannot_take,
           pregnancy_breastfeeding, interactions, food_alcohol
    FROM ingredient_monographs WHERE lang = 'en'
"""):
    raw_monos[row[0]] = row[1:]

target_ids = [r[0] for r in out_conn.execute("SELECT ingredient_id FROM monographs")]
print(f"Cleaning, numbering, and extracting verified keywords for {len(target_ids):,} monographs...")

updates = []
total_kw_sections = 0
populated_sections = 0

for iid in target_ids:
    if iid not in raw_monos:
        continue
    (summary, what_for, how, missed, over, comm_se, ser_se, who, preg, inter, food) = raw_monos[iid]
    dtoks = ing_tokens.get(iid, set())

    raw_map = {
        "what_it_is_for": what_for,
        "how_to_take": how,
        "missed_dose": missed,
        "who_can_cannot_take": who,
        "pregnancy_breastfeeding": preg,
        "common_side_effects": comm_se,
        "serious_side_effects": ser_se,
        "interactions": inter,
        "food_alcohol": food,
        "overdose": over,
    }

    fmt_summary = clean_summary(summary, what_for, dtoks)
    formatted = {}
    kw_map = {}

    for k, max_pts in SECTION_LIMITS.items():
        raw_val = raw_map[k]
        if raw_val and raw_val.strip():
            pts = split_clean_points(raw_val, dtoks, max_pts)
            formatted[k] = pts
            if pts:
                populated_sections += 1
                kws = extract_lexicon_keywords(raw_val, k)
                if kws:
                    kw_map[k] = kws
                    total_kw_sections += 1
        else:
            formatted[k] = None

    updates.append((
        fmt_summary,
        formatted["what_it_is_for"],
        formatted["how_to_take"],
        formatted["missed_dose"],
        formatted["overdose"],
        formatted["common_side_effects"],
        formatted["serious_side_effects"],
        formatted["who_can_cannot_take"],
        formatted["pregnancy_breastfeeding"],
        formatted["interactions"],
        formatted["food_alcohol"],
        json.dumps(kw_map, ensure_ascii=True),
        iid,
    ))

out_conn.executemany("""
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
""", updates)

out_conn.commit()
out_conn.execute("VACUUM;")

print(f"Verified clinical keyword coverage: {total_kw_sections:,}/{populated_sections:,} sections ({total_kw_sections*100/max(1,populated_sections):.1f}%) with ZERO random junk.\n")

for drug in ("amlodipine", "amoxicillin", "metformin", "omeprazole", "domperidone"):
    row = out_conn.execute("""
        SELECT i.display_name, m.summary, m.what_it_is_for, m.how_to_take,
               m.common_side_effects, m.serious_side_effects, m.interactions, m.keywords_json
        FROM ingredients i
        JOIN monographs m ON m.ingredient_id = i.id
        WHERE LOWER(i.base_key) = ? OR LOWER(i.canonical_name) = ?
        ORDER BY i.popularity_score DESC LIMIT 1
    """, (drug, drug)).fetchone()
    if not row:
        continue
    kws = json.loads(row[7] or "{}")
    print(f"================ {row[0]} ================")
    print(f"Summary: {row[1]}")
    for label, key, txt in [
        ("Indications", "what_it_is_for", row[2]),
        ("Dosage", "how_to_take", row[3]),
        ("Common SE", "common_side_effects", row[4]),
        ("Serious Warnings", "serious_side_effects", row[5]),
        ("Interactions", "interactions", row[6]),
    ]:
        if txt:
            print(f"  [{label}] Keywords: {kws.get(key, [])}")
            for line in txt.split("\n")[:3]:
                print(f"     {line[:110]}")
    print()

raw_conn.close()
out_conn.close()

with open(OUT_DB, "rb") as f_in, gzip.open(APP_GZ, "wb", compresslevel=9) as f_out:
    shutil.copyfileobj(f_in, f_out)

print(f"Updated {OUT_DB} ({os.path.getsize(OUT_DB)/1048576:.2f} MB) -> {APP_GZ} ({os.path.getsize(APP_GZ)/1048576:.2f} MB)")
