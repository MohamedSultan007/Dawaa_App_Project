import 'models.dart';

enum MonographSectionType {
  indications('what_it_is_for'),
  dosage('how_to_take'),
  missed('missed_dose'),
  contraindications('who_can_cannot_take'),
  pregnancy('pregnancy_breastfeeding'),
  common('common_side_effects'),
  warnings('serious_side_effects'),
  interactions('interactions'),
  food('food_alcohol'),
  overdose('overdose');

  const MonographSectionType(this.sectionKey);
  final String sectionKey;
}

typedef _Section = MonographSectionType;

// Literal terms retain their clinical spelling. Longer phrases take precedence
// over nested terms at the same position.
const _terms = {
  _Section.indications: [
    'Cancer',
    'Metastatic Cancer',
    'Breast Cancer',
    'Prostate Cancer',
    'Lung Cancer',
    'Melanoma',
    'Leukemia',
    'Lymphoma',
    'Chemotherapy',
    'Anesthesia',
    'Local Anesthesia',
    'Sedation',
    'Anticoagulant',
    'Bladder Calculi',
    'Hyperhidrosis',
    'Antibiotic',
    'HIV',
    'Hepatitis C',
    'Antifungal',
    'Antiviral',
    'Contraception',
    'Contraceptive',
    'Immunosuppressant',
    'Schizophrenia',
    'Bipolar Disorder',
    'Multiple Sclerosis',
    'Opioid',
    'Antidepressant',
    'Hypertension',
    'Angina',
    'Heart Failure',
    'Arrhythmia',
    'Atrial Fibrillation',
    'Hyperlipidemia',
    'Type 2 Diabetes',
    'Hyperglycemia',
    'Bacterial Infections',
    'Respiratory Infection',
    'UTI',
    'Skin Infection',
    'Otitis Media',
    'Sinusitis',
    'GERD',
    'Reflux',
    'Peptic Ulcer',
    'Duodenal Ulcer',
    'Gastric Ulcer',
    'H. pylori',
    'Gastritis',
    'Nausea',
    'Vomiting',
    'IBS',
    'Spasms',
    'Diarrhea',
    'Constipation',
    'Asthma',
    'COPD',
    'Allergic Rhinitis',
    'Urticaria',
    'Pain',
    'Fever',
    'Inflammation',
    'Osteoarthritis',
    'Rheumatoid Arthritis',
    'Gout',
    'Migraine',
    'Neuropathic Pain',
    'Epilepsy',
    'Depression',
    'Anxiety',
    'Insomnia',
    'Psychosis',
    'Vertigo',
    "Parkinson's",
    'Hypothyroidism',
    'Hyperthyroidism',
    'Osteoporosis',
    'Anemia',
    'Vitamin Deficiency',
    'Acne',
    'Eczema',
    'Psoriasis',
    'Fungal Infection',
    'Viral Infection',
    'Glaucoma',
    'Dry Eye',
    'BPH',
    'Edema',
    'Anticoagulation',
    'Thrombosis',
    'PPI',
    'Beta-Blocker',
    'ACE Inhibitor',
    'ARB',
    'CCB',
    'Statin',
    'NSAID',
    'Penicillin',
    'Cephalosporin',
    'Macrolide',
    'Fluoroquinolone',
    'Sulfonylurea',
    'Biguanide',
    'Antihistamine',
    'Bronchodilator',
    'Corticosteroid',
    'Diuretic',
    'SSRI',
    'Antiemetic',
    'Antispasmodic',
    'Dyspepsia',
    'Heartburn',
    'Epigastric Pain',
    'Coronary Artery Disease',
  ],
  _Section.dosage: [
    '3x Daily',
    'Single Dose',
    'Four Times Daily',
    'As Needed',
    'Sublingual',
    'Subcutaneous',
    'Inhalation',
    'Ophthalmic',
    'Eye Drops',
    'Infusion',
    'Once Daily',
    'Twice Daily',
    'With Food',
    'Before Meals',
    'Empty Stomach',
    'At Bedtime',
    'Oral',
    'IV',
    'IM',
    'Topical',
    'Renal Adjustment',
    'Hepatic Adjustment',
    'Elderly Caution',
    'Taper Gradually',
  ],
  _Section.missed: [
    'Missed Dose',
    'Next Dose',
    'No Double Dose',
    'Resume Schedule',
    'Consult Doctor',
  ],
  _Section.contraindications: [
    'Hypersensitivity',
    'Severe Renal Failure',
    'Severe Liver Disease',
    'Heart Failure',
    'Asthma',
    'COPD',
    'GI Bleeding',
    'Peptic Ulcer',
    'Bradycardia',
    'Heart Block',
    'Hypotension',
    'Hyperkalemia',
    'QT Prolongation',
    'Active Bleeding',
    'Elderly Caution',
    'Pediatric Caution',
    'Glaucoma',
    'Myasthenia Gravis',
    'G6PD Deficiency',
    'Porphyria',
    'Seizure History',
    'Anaphylaxis',
    'Renal Impairment',
    'Hepatic Impairment',
  ],
  _Section.pregnancy: [
    'Avoid in Pregnancy',
    'Teratogenic Risk',
    'Use if Needed',
    'Generally Compatible',
    'Excreted in Milk',
    'Avoid Breastfeeding',
    'Monitor Infant',
    'Fetal Risk',
    'Consult Specialist',
    'LactMed',
    'Fetal Exposure',
    'Maternal Exposure',
    'Animal Studies',
    'Human Data',
    'Organogenesis',
    'Limited Data',
    'Pregnancy Category',
    'Breast Milk',
    'Human Milk',
    'Lactation',
    'Third Trimester',
    'Pregnancy Registry',
  ],
  _Section.common: [
    'Nausea',
    'Vomiting',
    'Diarrhea',
    'Constipation',
    'Abdominal Pain',
    'Dyspepsia',
    'Headache',
    'Dizziness',
    'Drowsiness',
    'Fatigue',
    'Insomnia',
    'Dry Mouth',
    'Rash',
    'Pruritus',
    'Peripheral Edema',
    'Edema',
    'Flushing',
    'Palpitations',
    'Hypotension',
    'Dry Cough',
    'Hypoglycemia',
    'Hyperkalemia',
    'Hypokalemia',
    'Weight Gain',
    'Weight Loss',
    'Blurred Vision',
    'Tinnitus',
    'Myalgia',
    'Arthralgia',
    'Back Pain',
    'Tremor',
    'Sweating',
    'Nasal Congestion',
    'Flatulence',
    'Taste Changes',
    'Photosensitivity',
    'Injection Site Pain',
    'Alopecia',
    'Anxiety',
    'Confusion',
    'Visual Changes',
    'Heartburn',
    'Loss of Appetite',
    'Somnolence',
    'Asthenia',
    'Vertigo',
    'Dysgeusia',
    'Dysphagia',
    'Gastritis',
    'Bloating',
    'Abdominal Distension',
    'Abdominal Discomfort',
    'Anorexia',
    'Increased Appetite',
    'Dry Skin',
    'Erythema',
    'Urticaria',
    'Dermatitis',
    'Acne',
    'Muscle Spasms',
    'Muscle Weakness',
    'Leg Cramps',
    'Neck Pain',
    'Chest Pain',
    'Hot Flushes',
    'Paresthesia',
    'Hypoesthesia',
    'Depression',
    'Agitation',
    'Nervousness',
    'Sleep Disturbance',
    'Nightmares',
    'Malaise',
    'Fever',
    'Chills',
    'Cough',
    'Dyspnea',
    'Rhinitis',
    'Sinusitis',
    'Nasopharyngitis',
    'Pharyngitis',
    'Bronchitis',
    'Epistaxis',
    'Dry Eye',
    'Eye Pain',
    'Tachycardia',
    'Bradycardia',
    'Hypertension',
    'Hyperglycemia',
    'Hyponatremia',
    'Anemia',
    'Neutropenia',
    'Thrombocytopenia',
    'Dysuria',
    'Polyuria',
    'Proteinuria',
    'Menstrual Disorders',
    'Erectile Dysfunction',
    'Decreased Libido',
    'Candidiasis',
    'Injection Site Reaction',
    'Local Irritation',
    'Vaginitis',
    'Abdominal Cramps',
  ],
  _Section.warnings: [
    'Anaphylaxis',
    'Angioedema',
    'Hepatotoxicity',
    'Nephrotoxicity',
    'QT Prolongation',
    'GI Bleeding',
    'Stevens-Johnson',
    'Lactic Acidosis',
    'Rhabdomyolysis',
    'Serotonin Syndrome',
    'Suicidal Risk',
    'Respiratory Depression',
    'Severe Hypoglycemia',
    'Seizures',
    'Thrombosis',
    'Tendon Rupture',
    'Adrenal Suppression',
    'Severe Hypotension',
    'Heart Failure',
    'Bleeding Risk',
    'Agranulocytosis',
    'Arrhythmia',
    'Pancreatitis',
    'Ototoxicity',
    'Boxed Warning',
    'Liver Injury',
    'Hypotension',
    'Angina',
    'Myocardial Infarction',
    'Hypersensitivity',
    'Hepatic Dysfunction',
    'Cholestatic Jaundice',
    'Gastric Malignancy',
    'Nephritis',
    'Severe Rash',
    'Aortic Stenosis',
    'Renal Failure',
    'Acute Kidney Injury',
    'Hepatitis',
  ],
  _Section.interactions: [
    'CYP3A4 Inducers',
    'CYP3A Inducers',
    'CYP3A4 Substrates',
    'CYP2D6 Inhibitors',
    'Anticholinergics',
    'Benzodiazepines',
    'Opioids',
    'Sedatives',
    'Antihypertensives',
    'Antibiotics',
    'Antidepressants',
    'Antipsychotics',
    'Oral Anticoagulants',
    'CYP3A4 Inhibitors',
    'CYP3A Inhibitors',
    'CYP2D6 Substrates',
    'Warfarin',
    'Anticoagulants',
    'NSAIDs',
    'Alcohol',
    'ACE Inhibitors',
    'ARBs',
    'Diuretics',
    'Beta-Blockers',
    'Digoxin',
    'Lithium',
    'Statins',
    'Antacids',
    'SSRIs',
    'MAOIs',
    'Macrolides',
    'Azole Antifungals',
    'Rifampicin',
    'Carbamazepine',
    'Phenytoin',
    'Methotrexate',
    'Potassium',
    'Oral Contraceptives',
    'QT-Prolonging Drugs',
    'CNS Depressants',
    'Corticosteroids',
    'Metformin',
    'Insulin',
    'Clopidogrel',
    'Cyclosporine',
    'Theophylline',
    'Iron',
    'Calcium',
    'Grapefruit',
    'Simvastatin',
    'Probenecid',
    'Tacrolimus',
    'Allopurinol',
    'Before Meals',
    'Hypoglycemia',
    'Food Intake',
    'Rilpivirine',
    'Ritonavir',
    'Antiretrovirals',
  ],
  _Section.food: [
    'Avoid Alcohol',
    'Empty Stomach',
    'Avoid Grapefruit',
    'Limit Caffeine',
    'High-Fat Meal',
    'Avoid Dairy',
    'Low Sodium',
    'Before Meals',
    'After Meals',
    'Food Intake',
    'Meal Timing',
    'Grapefruit',
    'Alcohol',
    'Caffeine',
    'Dairy Products',
  ],
  _Section.overdose: [
    'Airway',
    'Oxygen',
    'Ventilation',
    'Decontamination',
    'Poison Control',
    'Cardiac Monitoring',
    'Supportive Care',
    'Activated Charcoal',
    'Gastric Lavage',
    'Monitor ECG',
    'Monitor Vitals',
    'IV Fluids',
    'Hypotension',
    'CNS Depression',
    'Respiratory Support',
    'Hemodialysis',
    'Specific Antidote',
    'Naloxone',
    'N-Acetylcysteine',
    'Flumazenil',
    'Vitamin K',
    'Atropine',
    'Seizure Control',
    'Liver Monitoring',
    'Emergency Care',
    'Tachycardia',
    'Vasodilation',
    'Confusion',
    'Drowsiness',
    'Electrolytes',
    'Crystalluria',
    'Renal Failure',
    'Dialysis',
    'Symptomatic Treatment',
  ],
};

const _meals = {
  'before a meal': 'Before Meals',
  'before meal': 'Before Meals',
  'with or without food': 'Food Optional',
  'without regard to meals': 'Meal Independent',
  'at the start of a meal': 'Meal Start',
};

const _aliases = {
  _Section.indications: {
    'high blood pressure': 'Hypertension',
    'type ii diabetes': 'Type 2 Diabetes',
    'niddm': 'Type 2 Diabetes',
    'urinary tract infection': 'UTI',
    'respiratory tract infection': 'Respiratory Infection',
    'skin structure infection': 'Skin Infection',
    'gastroesophageal reflux disease': 'GERD',
    'helicobacter pylori': 'H. pylori',
    'irritable bowel syndrome': 'IBS',
    'benign prostatic hyperplasia': 'BPH',
    'proton pump inhibitor': 'PPI',
    'calcium channel blocker': 'CCB',
    'angiotensin converting enzyme inhibitor': 'ACE Inhibitor',
    'angiotensin receptor blocker': 'ARB',
    'nonsteroidal anti-inflammatory drug': 'NSAID',
    'selective serotonin reuptake inhibitor': 'SSRI',
    'nausea and vomiting': 'Nausea & Vomiting',
    'pain and fever': 'Pain & Fever',
    'beta blocker': 'Beta-Blocker',
  },
  _Section.dosage: {
    ..._meals,
    'once a day': 'Once Daily',
    'twice a day': 'Twice Daily',
    'three times daily': '3x Daily',
    'three times a day': '3x Daily',
    'orally': 'Oral',
    'intravenous': 'IV',
    'intramuscular': 'IM',
    'renal impairment': 'Renal Impairment',
    'hepatic impairment': 'Hepatic Impairment',
    'tapering': 'Tapering',
  },
  _Section.missed: {
    'missed doses': 'Missed Dose',
    'miss a dose': 'Missed Dose',
    'as soon as they remember': 'Take When Remembered',
    'skip the dose': 'Skip Dose',
    'almost time for the next dose': 'Near Next Dose',
    'do not take an extra dose': 'No Extra Dose',
    'as soon as you remember': 'Take When Remembered',
    'when you remember': 'Take When Remembered',
    'as soon as possible': 'Prompt Dosing',
    'skip the missed dose if it is almost time for the next dose':
        'Skip Near Next',
    'skip the missed dose': 'Skip Missed Dose',
    'skip this dose': 'Skip Missed Dose',
    'do not double': 'No Double Dose',
    'never double': 'No Double Dose',
    'do not take two doses': 'No Double Dose',
    'regular dosing schedule': 'Regular Schedule',
    'next scheduled dose': 'Next Dose',
    'consult your doctor': 'Consult Doctor',
  },
  _Section.contraindications: {
    'known sensitivity': 'Hypersensitivity',
    'sensitivity to': 'Hypersensitivity',
    'severe renal impairment': 'Severe Renal Impairment',
    'gastrointestinal bleeding': 'GI Bleeding',
    'history of seizures': 'Seizure History',
    'avoid during pregnancy': 'Pregnancy Avoid',
    'contraindicated in pregnancy': 'Pregnancy Avoid',
  },
  _Section.pregnancy: {
    'limited available data': 'Limited Data',
    'avoid during pregnancy': 'Avoid in Pregnancy',
    'contraindicated in pregnancy': 'Avoid in Pregnancy',
    'excreted in human milk': 'Excreted in Milk',
    'excreted in breast milk': 'Excreted in Milk',
    'monitor the infant': 'Monitor Infant',
    'use only if clearly needed': 'Use if Needed',
    'caution during lactation': 'Caution in Lactation',
    'third trimester risk': '3rd Trimester Risk',
    '3rd trimester': 'Third Trimester',
    'fetal harm': 'Fetal Harm',
    'breast-feeding': 'Breastfeeding',
  },
  _Section.common: {
    'itching': 'Pruritus',
    'hair loss': 'Alopecia',
    'muscle pain': 'Myalgia',
    'joint pain': 'Arthralgia',
    'diarrhoea': 'Diarrhea',
    'oedema': 'Edema',
    'sleepiness': 'Drowsiness',
  },
  _Section.warnings: {
    'gastrointestinal bleeding': 'GI Bleeding',
    'anaphylactic reaction': 'Anaphylaxis',
    'prolongation of the qt interval': 'QT Prolongation',
    'bone marrow suppression': 'Bone Marrow Risk',
    'suicidal ideation': 'Suicidal Risk',
    'suicidal thoughts': 'Suicidal Risk',
    'clostridium difficile-associated diarrhea': 'C. diff Diarrhea',
    'c. difficile-associated diarrhea': 'C. diff Diarrhea',
    'seizure': 'Seizures',
  },
  _Section.interactions: {
    ..._meals,
    'rifampin': 'Rifampicin',
    'beta blockers': 'Beta-Blockers',
    'ciclosporin': 'Cyclosporine',
  },
  _Section.food: {
    ..._meals,
    'avoid food or drink containing grapefruit': 'Avoid Grapefruit',
    'without regard to food': 'Food Optional',
    'with or without meals': 'Meal Optional',
    'take with food': 'Take With Food',
    'with food': 'With Food',
    'with meals': 'Take With Food',
    'drink plenty of water': 'Hydrate Well',
    'foods high in potassium': 'Potassium Foods',
    'foods rich in vitamin k': 'Vitamin K Foods',
    'do not drink alcohol': 'Avoid Alcohol',
  },
  _Section.overdose: {
    'supportive and symptomatic therapy': 'Supportive Care',
    'supportive treatment': 'Supportive Care',
    'supportive therapy': 'Supportive Care',
    'supportive measures': 'Supportive Care',
    'treat symptomatically': 'Symptomatic Care',
    'ecg monitoring': 'ECG Monitoring',
    'vital signs': 'Vital Signs',
    'intravenous fluids': 'IV Fluids',
    'haemodialysis': 'Hemodialysis',
    'acetylcysteine': 'N-Acetylcysteine',
  },
};

class _Dictionary {
  _Dictionary(this.terms);
  final Map<String, String> terms;
  late final pattern = RegExp(
    r'\b(?:' +
        (terms.keys.toList()..sort((a, b) => b.length.compareTo(a.length)))
            .map(RegExp.escape)
            .join('|') +
        r')\b',
  );
}

abstract final class MonographKeywordExtractor {
  static final _cache = <(int, _Section), (String, List<String>)>{};
  static final _dictionaries = <_Section, _Dictionary>{};
  static final _space = RegExp(r'\s+');
  static final _dash = RegExp('[‐‑–—]');
  static final _negative = RegExp(
    r'\b(?:no|not|never|without|unlikely|absence of|avoid|neither|denies|lack of|no evidence of)\b(?: [a-z-]+){0,4} $',
  );
  static final _sentenceSplit = RegExp(r'(?<=[.!?])\s+|\n+');
  static final _adult12 = RegExp(
    r'\b(?:adults?\s+and\s+(?:children|adolescents?|pediatric\s+patients?)\s+(?:aged\s+)?(?:12|ten|\d{2})\s+years?(?:\s+of\s+age)?\s+and\s+(?:over|older)|'
    r'(?:children|patients|adolescents?)\s+(?:aged\s+)?12\s+years?(?:\s+of\s+age)?\s+and\s+(?:over|older)|'
    r'aged?\s+12\s+years?\s+and\s+(?:over|older))\b',
    caseSensitive: false,
  );
  static final _pedProhibit = RegExp(
    r'\b(?:do\s+not\s+use\s+in\s+(?:children|pediatric)|'
    r'not\s+(?:recommended|established|approved|indicated|studied|safe)\s+(?:in|for)\s+(?:children|pediatric)|'
    r'contraindicated\s+(?:in|for)\s+(?:all\s+)?(?:children|pediatric)|'
    r'children\s+(?:under|younger\s+than|less\s+than)\s+\d+\s+(?:years?|months?)\s*[:,\-]?\s*(?:ask|consult|do\s+not|contraindicated|avoid|not)|'
    r'under\s+\d+\s+years?\s*[:,\-]?\s*(?:ask|consult|do\s+not))\b',
    caseSensitive: false,
  );
  static final _pedGenuineUnder12 = RegExp(
    r'\b(?:'
    r'mg/kg(?:/day|/dose)?|'
    r'mcg/kg(?:/day|/dose)?|'
    r'neonat(?:e|es|al)|'
    r'infants?(?!\s+formula)|'
    r'(?:children|pediatric\s+patients?)\s+(?:aged\s+)?(?:\d+\s*(?:to|-)\s*(?:under\s+)?(?:1[01]|[1-9])\s*(?:years?|months?)|(?:[1-9]|1[01])\s+years?\s+(?:and\s+older|of\s+age|to\s+\d+)|over\s+\d+\s+months?)|'
    r'polyarticular\s+juvenile'
    r')\b',
    caseSensitive: false,
  );
  static List<String> forSection(
    ClinicalMonograph monograph,
    MonographSectionType section,
    String text,
  ) {
    if (monograph.sectionKeywords.isNotEmpty) {
      return monograph.keywordsFor(section.sectionKey);
    }
    return extract(section, text, ingredientId: monograph.ingredientId);
  }

  static List<String> extract(
    MonographSectionType section,
    String text, {
    int? ingredientId,
  }) {
    if (text.trim().isEmpty) return const [];
    if (ingredientId == null) return _extract(section, text);
    final key = (ingredientId, section);
    final hit = _cache.remove(key);
    if (hit != null && hit.$1 == text) {
      _cache[key] = hit;
      return hit.$2;
    }
    final result = _extract(section, text);
    if (_cache.length >= 256) _cache.remove(_cache.keys.first);
    _cache[key] = (text, result);
    return result;
  }

  static _Dictionary _dictionary(_Section section) {
    final terms = <String, String>{};
    for (final label in _terms[section]!) {
      final key = label.toLowerCase();
      terms[key] = label;
      if (key.endsWith('s') && section == _Section.interactions) {
        terms[key.substring(0, key.length - 1)] = label;
      }
    }
    terms.addAll(_aliases[section] ?? const {});
    if (section == _Section.indications) {
      for (final entry in terms.entries.toList()) {
        if (!entry.key.endsWith('s')) terms['${entry.key}s'] = entry.value;
      }
      terms['bacterial infection'] = 'Bacterial Infections';
    }
    return _Dictionary(terms);
  }

  static List<String> _extract(_Section section, String raw) {
    final text = raw
        .trim()
        .toLowerCase()
        .replaceAll(_space, ' ')
        .replaceAll(_dash, '-');
    final dictionary = _dictionaries.putIfAbsent(
      section,
      () => _dictionary(section),
    );
    final hits = <String, (int, int, String)>{};
    void add(Match match, String label, [int priority = 1]) {
      if (label.length > 24 || label.split(' ').length > 3) return;
      final key = label.toLowerCase();
      if (hits.containsKey(key)) return;
      final before = text.substring(
        (match.start - 70).clamp(0, match.start),
        match.start,
      );
      if (_negative.hasMatch(before)) return;
      if (label == 'Potassium' && before.endsWith('clavulanate ')) return;
      if ((label == 'Asthma' || label == 'COPD') &&
          match[0] == 'bronchospasm' &&
          !text.contains('asthma') &&
          !text.contains('copd')) {
        final sents = text
            .split(_sentenceSplit)
            .where((s) => s.contains('bronchospasm'))
            .toList();
        final allergyOnly =
            sents.isNotEmpty &&
            sents.every(
              (s) =>
                  s.contains('hypersensitiv') ||
                  s.contains('anaphyla') ||
                  s.contains('allerg') ||
                  s.contains('angioedema') ||
                  s.contains('urticaria'),
            );
        if (allergyOnly) return;
      }
      if (label == 'Hypotension' &&
          match[0] == 'shock' &&
          before.endsWith('anaphylactic ')) {
        return;
      }
      hits[key] = (priority, match.start, label);
    }

    for (final match in dictionary.pattern.allMatches(text)) {
      final label = dictionary.terms[match[0]]!;
      final critical =
          section == _Section.warnings &&
          const {
            'Anaphylaxis',
            'Angioedema',
            'Stevens-Johnson',
            'Boxed Warning',
            'Respiratory Depression',
          }.contains(label);
      add(match, label, critical ? 0 : 1);
      if (hits.length >= 5 && section != _Section.warnings) {
        break;
      }
    }
    final ordered = hits.values.toList()
      ..sort((a, b) {
        final priority = a.$1.compareTo(b.$1);
        return priority == 0 ? a.$2.compareTo(b.$2) : priority;
      });
    final labels = ordered.take(5).map((item) => item.$3).toList();
    if (section == _Section.dosage) {
      var hasAdult12 = false;
      var hasPedCaution = false;
      var hasGenuinePed = false;
      for (final sentence in raw.split(_sentenceSplit)) {
        final s = sentence.trim();
        if (s.isEmpty) continue;
        final prohibit = _pedProhibit.hasMatch(s);
        final adult12 = _adult12.hasMatch(s);
        if (adult12) hasAdult12 = true;
        if (prohibit) hasPedCaution = true;
        if (_pedGenuineUnder12.hasMatch(s) && !prohibit && !adult12) {
          hasGenuinePed = true;
        }
      }
      void appendUnique(String tag) {
        if (!labels.contains(tag) && labels.length < 5) labels.add(tag);
      }
      if (hasGenuinePed) {
        appendUnique('Pediatric Dose');
      } else if (hasAdult12) {
        appendUnique('Adults & 12+');
      }
      if (hasPedCaution) {
        appendUnique('Pediatric Caution');
      }
    }
    return List.unmodifiable(labels);
  }
}
