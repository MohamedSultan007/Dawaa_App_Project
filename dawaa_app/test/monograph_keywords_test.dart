import 'dart:convert';

import 'package:dawaa_app/data/models.dart';
import 'package:dawaa_app/data/monograph_keywords.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

typedef Section = MonographSectionType;

void main() {
  final extract = MonographKeywordExtractor.extract;
  late Database db;
  setUpAll(() async {
    sqfliteFfiInit();
    db = await databaseFactoryFfi.openDatabase(
      '/home/mohameds/dawaa/data_pipeline/output/dawaa_en.db',
      options: OpenDatabaseOptions(readOnly: true),
    );
  });
  tearDownAll(() => db.close());

  for (final (name, disallowed, dose) in [
    ('metformin hydrochloride', 'zituvimet|sitagliptin', '500 mg Twice Daily'),
    ('amoxicillin', 'clavulan', '750-1750 mg/day'),
  ]) {
    test('$name has a single-substance label and correct dose units', () async {
      final row = (await db.rawQuery(
        'SELECT m.*, i.display_name AS ingredient_name FROM monographs m '
        'JOIN ingredients i ON i.id = m.ingredient_id WHERE i.canonical_name = ?',
        [name],
      )).single;
      final notes = ClinicalMonograph.fromMap(row);
      final text = row.values.join(' ').toLowerCase();
      expect(text, isNot(matches(RegExp(disallowed))));
      expect(row['source'], 'openFDA / DailyMed');
      expect(row['summary'].toString().toLowerCase(), contains(name));
      expect(row['what_it_is_for'], startsWith('1. '));
      expect(row['how_to_take'], startsWith('1. '));
      expect(notes.keywordsFor('how_to_take'), contains(dose));
      expect(notes.keywordsFor('how_to_take'), isNot(contains('30-45 ml')));
    });
  }

  for (final entry in const {
    'Amlodipine': 'Calcium Blocker',
    'Amoxicillin': 'Bacterial Infections',
    'Metformin hydrochloride': 'Biguanide',
    'Omeprazole': 'PPI',
    'Domperidone': 'Nausea & Vomiting',
  }.entries) {
    test('${entry.key} reads stored keywords and numbered sections', () async {
      final row = (await db.rawQuery(
        'SELECT m.*, i.display_name AS ingredient_name FROM monographs m JOIN ingredients i ON i.id=m.ingredient_id WHERE i.display_name_lc = ?',
        [entry.key.toLowerCase()],
      )).single;
      final notes = ClinicalMonograph.fromMap(row);
      expect(notes.sectionKeywords, jsonDecode(row['keywords_json'] as String));
      expect(notes.keywordsFor('what_it_is_for'), contains(entry.value));
      for (final section in Section.values) {
        final text = row[section.sectionKey] as String?;
        if (text == null || text.trim().isEmpty) continue;
        expect(
          text.toLowerCase(),
          isNot(contains('clinical trials are conducted under')),
        );
        expect(text.toLowerCase(), isNot(contains('1-800-fda')));
        expect(text, startsWith('1. '), reason: section.sectionKey);
        final keywords = MonographKeywordExtractor.forSection(
          notes,
          section,
          text,
        );
        expect(keywords, notes.keywordsFor(section.sectionKey));
        expect(keywords.length, lessThanOrEqualTo(5));
        expect(keywords.every((label) => label.trim().isNotEmpty), isTrue);
      }
    });
  }

  ClinicalMonograph fixture(Object? data) => ClinicalMonograph.fromMap({
    'ingredient_id': -23,
    'ingredient_name': 'Test',
    'keywords_json': data,
  });

  test('Missing and malformed maps allow only dictionary matches', () {
    for (final raw in [null, '', ' ', 42, '{', '[]', '{}']) {
      final notes = fixture(raw);
      expect(notes.sectionKeywords, isEmpty);
      final keywords = MonographKeywordExtractor.forSection(
        notes,
        Section.common,
        'Clinical Trials Nausea SampleDrug Glucose',
      );
      expect(keywords, ['Nausea']);
      expect(
        MonographKeywordExtractor.forSection(
          notes,
          Section.common,
          'Clinical Trials Nausea SampleDrug Glucose',
        ),
        same(keywords),
      );
    }
  });

  test('Partial maps suppress guessing and protect stored labels', () {
    final notes = fixture(
      '{"common_side_effects":["Skin Rash",null,42,""],"other":false}',
    );
    expect(notes.keywordsFor('common_side_effects'), ['Skin Rash']);
    expect(
      MonographKeywordExtractor.forSection(notes, Section.common, 'Nausea'),
      ['Skin Rash'],
    );
    expect(
      MonographKeywordExtractor.forSection(
        notes,
        Section.warnings,
        'Anaphylaxis',
      ),
      isEmpty,
    );
    expect(() => notes.sectionKeywords.clear(), throwsUnsupportedError);
    expect(
      () => notes.keywordsFor('common_side_effects').clear(),
      throwsUnsupportedError,
    );
  });

  test(
    'Terms respect section, priority, case, boundaries and updated content',
    () {
      expect(extract(Section.common, '  '), isEmpty);
      expect(
        extract(
          Section.common,
          'Patients taking medication should also consult their doctor.',
        ),
        isEmpty,
      );
      expect(
        extract(
          Section.common,
          'RASH, rash, pruritus, headache, dizziness, nausea, fatigue.',
        ),
        ['Rash', 'Pruritus', 'Headache', 'Dizziness', 'Nausea'],
      );
      expect(
        extract(
          Section.warnings,
          'Pancreatitis, angioedema and GI bleeding.',
        ).first,
        'Angioedema',
      );
      expect(extract(Section.common, 'Thrashing'), isEmpty);
      expect(
        extract(
          Section.indications,
          'mlodipine is indicated for hypertension.',
        ),
        ['Hypertension'],
      );
      final labels = extract(Section.common, 'Nausea', ingredientId: -1);
      expect(() => labels.clear(), throwsUnsupportedError);
      expect(extract(Section.common, 'Flushing', ingredientId: -1), [
        'Flushing',
      ]);
      expect(
        extract(Section.food, 'With or without food.'),
        isNot(contains('Take With Food')),
      );
      expect(
        extract(Section.overdose, 'No specific antidote is known.'),
        isEmpty,
      );
    },
  );

  test('Context and negation do not become instructions', () {
    expect(
      extract(Section.food, 'Do not take with food.'),
      isNot(contains('Take With Food')),
    );
    expect(
      extract(Section.pregnancy, 'Not excreted in milk.'),
      isNot(contains('Excreted in Milk')),
    );
    expect(extract(Section.dosage, '500 mg/5 mL'), isEmpty);
    expect(
      extract(
        Section.interactions,
        'Amoxicillin and clavulanate potassium with warfarin.',
      ),
      isNot(contains('Potassium')),
    );
  });

  test('Numeric strengths are never guessed from prose', () {
    expect(
      extract(Section.dosage, '5-10 mg orally every 6 to 8 hours with food.'),
      ['Oral', 'With Food'],
    );
    expect(extract(Section.dosage, 'Max 4 g/day'), isEmpty);
  });

  test('Pediatric Dose badge rejects 12+ and prohibition wording', () {
    final adult12 = extract(
      Section.dosage,
      'Adults and children 12 years and over: 500 mg every 6 hours.',
    );
    expect(adult12, contains('Adults & 12+'));
    expect(adult12, isNot(contains('Pediatric Dose')));

    final prohibit1 = extract(
      Section.dosage,
      'Do not use in children under 12 years.',
    );
    expect(prohibit1, contains('Pediatric Caution'));
    expect(prohibit1, isNot(contains('Pediatric Dose')));

    final prohibit2 = extract(
      Section.dosage,
      'Not recommended in pediatric patients.',
    );
    expect(prohibit2, contains('Pediatric Caution'));
    expect(prohibit2, isNot(contains('Pediatric Dose')));

    final genuine = extract(
      Section.dosage,
      'In pediatric patients aged 2 to 11 years: 10 mg/kg/day.',
    );
    expect(genuine, contains('Pediatric Dose'));
  });

  test('Allergy bronchospasm and anaphylactic shock do not trigger Asthma or Hypotension', () {
    final ppi = extract(
      Section.contraindications,
      'Hypersensitivity reactions may include anaphylaxis, anaphylactic shock, angioedema, bronchospasm, acute interstitial nephritis, and urticaria.',
    );
    expect(ppi, isNot(contains('Asthma')));
    expect(ppi, isNot(contains('COPD')));
    expect(ppi, isNot(contains('Hypotension')));
    expect(ppi, contains('Anaphylaxis'));
  });
}
