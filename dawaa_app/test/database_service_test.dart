import 'dart:io';

import 'package:dawaa_app/data/database_service.dart';
import 'package:dawaa_app/data/models.dart';
import 'package:dawaa_app/data/dosage_form.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

const dbPath = '/home/mohameds/dawaa/data_pipeline/output/dawaa_en.db';

void expectBrandOrder(List<ProductItem> products) {
  for (var index = 1; index < products.length; index++) {
    final previous = products[index - 1];
    final current = products[index];
    if (previous.popularityScore != current.popularityScore) {
      expect(previous.popularityScore, greaterThan(current.popularityScore));
    } else if (previous.priceEgp != current.priceEgp) {
      expect(
        previous.priceEgp ?? double.infinity,
        lessThan(current.priceEgp ?? double.infinity),
      );
    } else {
      expect(
        previous.tradeName.compareTo(current.tradeName),
        lessThanOrEqualTo(0),
      );
    }
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final service = DatabaseService.instance;
  late Database reference;

  setUpAll(() async {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfi;
    reference = await databaseFactory.openDatabase(
      dbPath,
      options: OpenDatabaseOptions(readOnly: true, singleInstance: false),
    );
  });

  tearDownAll(() => reference.close());
  tearDown(service.close);

  test(
    'Concurrent initialization extracts once and replaces a truncated cache',
    () async {
      final directory = await Directory.systemTemp.createTemp('dawaa_test_');
      final originalPath = await databaseFactory.getDatabasesPath();
      try {
        await databaseFactory.setDatabasesPath(directory.path);
        final legacy = [
          for (final version in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
            File('${directory.path}/dawaa_en_v$version.db'),
        ];
        for (final old in legacy) {
          await old.writeAsString('old');
        }
        final file = File('${directory.path}/dawaa_en_v12.db');
        for (var attempt = 0; attempt < 2; attempt++) {
          if (attempt == 1) await file.writeAsString('truncated');
          var extracting = false;
          final first = service.init(onExtracting: () => extracting = true);
          expect(service.init(), same(first));
          await first;
          expect(extracting, isTrue);
          for (final old in legacy) {
            expect(await old.exists(), isFalse);
          }
          expect((await service.getStats()).totalProducts, 51021);
          expect(await file.length(), await File(dbPath).length());
          expect(await File('${file.path}.tmp').exists(), isFalse);
          await service.close();
        }
        final timestamp = await file.lastModified();
        await service.init(
          onExtracting: () =>
              fail('Valid database must not be extracted again.'),
        );
        expect(await file.lastModified(), timestamp);
      } finally {
        await service.close();
        await databaseFactory.setDatabasesPath(originalPath);
        await directory.delete(recursive: true);
      }
    },
  );

  group('Prebuilt database', () {
    setUp(() => service.initWithPath(dbPath));

    test(
      'SQL and local form rules agree across both markets and all forms',
      () async {
        for (final market in ['EG', 'UK']) {
          final rows = await reference.rawQuery(
            'SELECT * FROM products WHERE market = ?',
            [market],
          );
          final local = {
            for (final row in rows)
              row['id'] as int: classifyProductDosageForm(
                ProductItem.fromMap(row),
              ),
          };
          for (final form in DosageFormFilter.values.skip(1)) {
            final rule = form.predicate;
            final hits = await reference.rawQuery(
              'SELECT p.id FROM products p WHERE p.market = ? AND ${rule.sql}',
              [market, ...rule.args],
            );
            final ids = hits.map((row) => row['id']).toSet();
            final expected = local.keys
                .where((id) => local[id]!.contains(form))
                .toSet();
            expect(ids.difference(expected), isEmpty, reason: '$market $form');
            expect(expected.difference(ids), isEmpty, reason: '$market $form');
          }
        }
      },
    );

    test(
      'Injection results exclude topical routes and shampoos in all chapters',
      () async {
        const form = DosageFormFilter.injections;
        const excluded = {
          'Topical',
          'Medicated Soap',
          'Ophthalmic (Eye)',
          'Otic (Ear)',
          'Nasal',
          'Rectal',
          'Vaginal',
        };
        final matches = <int, ProductItem>{};
        for (final chapter in await service.getChapters()) {
          final products = await service.getProductsByChapter(
            chapter.code,
            marketFilter: 'ALL',
            dosageForm: form,
            limit: 51021,
          );
          for (final product in products) {
            matches[product.id] = product;
          }
        }
        final rows = await reference.rawQuery('SELECT * FROM products');
        expect(rows, hasLength(51021));
        for (final row in rows) {
          final product = ProductItem.fromMap(row);
          if (!excluded.contains(product.route) &&
              !product.tradeName.toLowerCase().contains('shampoo')) {
            continue;
          }
          expect(
            matches.containsKey(product.id),
            isFalse,
            reason: product.tradeName,
          );
          expect(
            classifyProductDosageForm(product),
            isNot(contains(form)),
            reason: product.tradeName,
          );
        }
        for (final id in [10797, 23517, 12260]) {
          // Ceftriaxone vial, diclofenac ampoule, insulin injection.
          expect(matches, contains(id));
          expect(classifyProductDosageForm(matches[id]!), contains(form));
        }
      },
    );

    test('SQL and Dart apply the same injection token boundaries', () async {
      final rule = DosageFormFilter.injections.predicate;
      final sample = (await reference.rawQuery(
        'SELECT * FROM products LIMIT 1',
      )).single;
      for (final (name, route, expected) in [
        ('Drug 10 mg AMP.', 'Other', true),
        ('AMP 10 ml', 'Other', true),
        ('Drug amps', 'Other', true),
        ('Drug-ampule', 'Other', true),
        ('Drug (ampoules)', 'Other', true),
        ('Drug / inj.', 'Other', true),
        ('Drug vial', 'Other', true),
        ('Drug infusion', 'Other', true),
        ('Drug syringe', 'Other', true),
        ('Cramps', 'Other', false),
        ('Ampicillin', 'Other', false),
        ('Example', 'Other', false),
        ('Drug shampoo', 'Injection', false),
        ('Drug amp', 'Topical', false),
        ('Drug injection', 'Medicated Soap', false),
        ('Drug vial', 'Ophthalmic (Eye)', false),
        ('Drug', 'Injection', true),
      ]) {
        final result = await reference.rawQuery(
          'SELECT 1 FROM (SELECT ? AS route, ? AS trade_name_lc) p WHERE ${rule.sql}',
          [route, name.toLowerCase(), ...rule.args],
        );
        expect(result.isNotEmpty, expected, reason: name);
        final product = ProductItem.fromMap({
          ...sample,
          'route': route,
          'trade_name': name,
        });
        expect(
          classifyProductDosageForm(product)
              .contains(DosageFormFilter.injections),
          expected,
          reason: name,
        );
      }
    });

    test('Form availability is cached per subgroup and products keep popularity order across pages', () async {
      final forms = await service.getAvailableDosageFormsForChapter('05');
      expect(forms.first, DosageFormFilter.all);
      expect(
        await service.getAvailableDosageFormsForChapter('05'),
        same(forms),
      );
      final subgroup = await service.getAvailableDosageFormsForChapter(
        '05',
        sectionCode: '0504',
      );
      expect(subgroup, isNot(contains(DosageFormFilter.drops)));
      for (final form in [
        DosageFormFilter.tabletsCapsules,
        DosageFormFilter.injections,
        DosageFormFilter.drops,
        DosageFormFilter.topical,
      ]) {
        expect(forms, contains(form));
        final first = await service.getProductsByChapter(
          '05',
          dosageForm: form,
          limit: 3,
        );
        final next = await service.getProductsByChapter(
          '05',
          dosageForm: form,
          limit: 3,
          offset: 3,
        );
        final products = [...first, ...next];
        expect(products.map((p) => p.id).toSet(), hasLength(6));
        for (final p in products) {
          expect(p.market, 'EG');
          expect(classifyProductDosageForm(p), contains(form));
        }
        final scores = products.map((p) => p.popularityScore).toList();
        expect(
          scores,
          orderedEquals([...scores]..sort((a, b) => b.compareTo(a))),
        );
      }
      expect(
        await service.getAvailableDosageFormsForChapter(
          '16',
          marketFilter: 'UK',
        ),
        [DosageFormFilter.all],
      );
    });

    test(
      'Ingredient matches require a linked form in the selected market',
      () async {
        for (final market in ['EG', 'UK', 'ALL']) {
          final ingredients = await service.getIngredientsByChapter(
            '05',
            sectionCode: '0501',
            query: 'amoxicillin',
            dosageForm: DosageFormFilter.injections,
            marketFilter: market,
          );
          expect(ingredients.map((i) => i.id).contains(821), market != 'UK');
        }
      },
    );

    test(
      'Oversized pages bypass retention and recent normal pages stay cached',
      () async {
        final first = await service.getProductsByChapter('05', limit: 201);
        expect(first, hasLength(201));
        final page = await service.getProductsByChapter('05');
        final again = await service.getProductsByChapter('05', limit: 201);
        expect(again, isNot(same(first)));
        expect(again.map((p) => p.id), orderedEquals(first.map((p) => p.id)));
        expect(await service.getProductsByChapter('05'), same(page));
        for (var offset = 1; offset <= 48; offset++) {
          await service.getProductsByChapter('05', limit: 1, offset: offset);
        }
        expect(await service.getProductsByChapter('05'), isNot(same(page)));
      },
    );

    test('Dataset totals match the release', () async {
      final stats = await service.getStats();
      expect(stats.totalProducts, 51021);
      expect(stats.egProducts, 25070);
      expect(stats.ukProducts, 25951);
      expect(stats.totalIngredients, 7787);
      expect(stats.totalMonographs, 2425);
      expect(stats.totalChapters, 16);
    });

    test('BNF hierarchy leads to products and ingredients', () async {
      final chapters = await service.getChapters();
      expect(chapters, hasLength(16));
      for (var index = 0; index < chapters.length; index++) {
        expect(chapters[index].displayOrder, index + 1);
        expect(chapters[index].isOtcChapter, index == 15);
      }
      expect(chapters.last.name, 'OTC & Skin/Hair Care');
      expect(chapters.first.name, 'Infections & Antibiotics');
      expect(chapters.map((c) => c.totalCount).reduce((a, b) => a + b), 51021);
      final sections = await service.getSections('01');
      expect(
        sections.map((s) => s.displayOrder),
        orderedEquals(List.generate(sections.length, (i) => i + 1)),
      );
      final section = sections.singleWhere((s) => s.code == '0101');
      final paragraphs = await service.getParagraphs(section.code);
      final paragraph = paragraphs.first;
      expect(paragraph.sectionCode, section.code);
      expect(paragraph.chapterCode, '01');
      expect(section.totalCount, greaterThanOrEqualTo(paragraph.totalCount));
      final products = await service.getProductsByParagraph(
        paragraph.code,
        limit: 500,
      );
      expect(products, isNotEmpty);
      expect(products, hasLength(paragraph.totalCount));
      expect(products.map((p) => p.market).toSet(), {'EG', 'UK'});
      for (var index = 1; index < products.length; index++) {
        final previous = products[index - 1];
        final current = products[index];
        if (previous.popularityScore == current.popularityScore) {
          expect(
            previous.tradeName.compareTo(current.tradeName),
            lessThanOrEqualTo(0),
          );
        } else {
          expect(
            previous.popularityScore,
            greaterThan(current.popularityScore),
          );
        }
      }
      for (final product in products) {
        expect(product.chapterName, 'GI & Hepatology');
        expect(product.sectionName, section.name);
        expect(product.paragraphName, paragraph.name);
      }
      final uk = await service.getProductsByParagraph(
        paragraph.code,
        marketFilter: 'UK',
        limit: 5,
      );
      expect(uk, hasLength(5));
      expect(uk.every((p) => p.market == 'UK'), isTrue);
      final ingredients = await service.getIngredientsByParagraph(
        paragraph.code,
      );
      expect(ingredients, isNotEmpty);
      expect(
        ingredients.every((i) => i.bnfParagraphCode == paragraph.code),
        isTrue,
      );
      for (var n = 1; n < ingredients.length; n++) {
        final previous = ingredients[n - 1];
        final current = ingredients[n];
        if (current.popularityScore != previous.popularityScore) {
          expect(
            previous.popularityScore,
            greaterThan(current.popularityScore),
          );
        } else if (current.hasMonograph == previous.hasMonograph) {
          expect(
            current.productCount,
            lessThanOrEqualTo(previous.productCount),
          );
        } else {
          expect(previous.hasMonograph, isTrue);
        }
      }
    });

    for (final name in ['amlodipine', 'amoxicillin']) {
      test('$name matches both markets and honors strict filters', () async {
        final results = await service.searchProducts(name, marketFilter: 'ALL');
        expect(results.map((p) => p.market).toSet(), {'EG', 'UK'});
        expect(results.first.tradeName.toLowerCase(), startsWith(name));
        for (final market in ['EG', 'UK']) {
          final filtered = await service.searchProducts(
            name,
            marketFilter: market,
            limit: 8,
          );
          expect(filtered, hasLength(8));
          expect(filtered.every((p) => p.market == market), isTrue);
        }
      });
    }

    test(
      'Both SQL searches handle punctuation and keywords literally',
      () async {
        for (final query in [
          'co-amoxiclav',
          '500mg/5ml',
          '(test) OR NOT',
          '"AND"',
          'a+b: c*',
          "x' OR 1=1 --",
        ]) {
          await service.searchProducts(query);
          await service.searchIngredients(query);
        }
        for (final query in ['', '   ', '()-*/"']) {
          expect(await service.searchProducts(query), isEmpty);
          expect(await service.searchIngredients(query), isEmpty);
        }
        expect(
          await service.searchProducts('co-amoxiclav', marketFilter: 'ALL'),
          isNotEmpty,
        );
        expect(
          await service.searchProducts('500mg/5ml', marketFilter: 'ALL'),
          isNotEmpty,
        );
      },
    );

    for (final name in ['domperidone', 'gliclazide', 'mebeverine']) {
      test('$name resolves to a populated monograph', () async {
        final matches = await service.searchIngredients(name);
        final match = matches.first;
        expect(match.canonicalName, startsWith(name));
        expect(match.hasMonograph, isTrue);
        expect(match.productCount, greaterThan(0));
        final detail = (await service.getIngredientDetail(match.id))!;
        expect(detail.ingredient.id, match.id);
        expect(detail.monograph!.ingredientId, match.id);
        expect(detail.monograph!.ingredientName, match.displayName);
        expect(detail.monograph!.hasAnyContent, isTrue);
        expect(detail.egProducts.every((p) => p.isEgypt), isTrue);
        expect(detail.ukProducts.every((p) => p.market == 'UK'), isTrue);
        expect(detail.egProducts.length, lessThanOrEqualTo(100));
        expect(detail.ukProducts.length, lessThanOrEqualTo(100));
        expect(
          detail.egProducts.length + detail.ukProducts.length,
          greaterThan(0),
        );
        expectBrandOrder(detail.egProducts);
        expectBrandOrder(detail.ukProducts);
      });
    }

    test(
      'Ingredient details default to the first 100 ranked products per market',
      () async {
        final limited = (await service.getIngredientDetail(285))!;
        final full = (await service.getIngredientDetail(
          285,
          includeAll: true,
        ))!;
        expect(limited.egProducts, hasLength(100));
        expect(full.egProducts, hasLength(192));
        expect(
          limited.egProducts.map((p) => p.id),
          orderedEquals(full.egProducts.take(100).map((p) => p.id)),
        );
        expectBrandOrder(full.egProducts);
        expectBrandOrder(full.ukProducts);
      },
    );

    test(
      'Specialty queries cache pages and order both markets by popularity',
      () async {
        final page = await service.getProductsByChapter('05');
        expect(page, hasLength(60));
        expect(page.every((p) => p.isEgypt), isTrue);
        expect(await service.getProductsByChapter('05'), same(page));
        final second = await service.getProductsByChapter('05', offset: 60);
        final all = [...page, ...second];
        expect(all.map((p) => p.id).toSet(), hasLength(120));
        final scores = all.map((p) => p.popularityScore).toList();
        expect(
          scores,
          orderedEquals([...scores]..sort((a, b) => b.compareTo(a))),
        );
        final ingredients = await service.getIngredientsByChapter('05');
        expect(ingredients.first.displayName, 'Ciprofloxacin');
        expect(ingredients.first.topEgBrands, contains('CIPROFAR'));
        expect(ingredients.first.egProductCount, 81);
        final uk = await service.getIngredientsByChapter(
          '05',
          marketFilter: 'UK',
        );
        expect(uk, isNotEmpty);
        expect(uk.every((i) => i.ukProductCount > 0), isTrue);
        expect(
          await service.getIngredientsByChapter('16', marketFilter: 'UK'),
          isEmpty,
        );
      },
    );

    test(
      'Search combines brand and scientific tokens and caps results',
      () async {
        final matches = await service.searchProducts('augmentin / amoxicillin');
        expect(matches, isNotEmpty);
        for (final p in matches) {
          final text = '${p.tradeName} ${p.scientificName}'.toLowerCase();
          expect(text, contains('augmentin'));
          expect(text, contains('amoxicillin'));
          expect(p.isEgypt, isTrue);
        }
        final hits = await service.searchProducts('amlodipine', limit: 100);
        expect(hits, hasLength(50));
        expect(hits.first.tradeName, startsWith('AMLODIPINE'));
        expect(
          (await service.searchIngredients('amlodipine')).first.displayName,
          'Amlodipine',
        );
      },
    );

    Future<Set<int>> ingredientIds(int id) async {
      final links = await reference.query(
        'product_ingredients',
        columns: ['ingredient_id'],
        where: 'product_id = ?',
        whereArgs: [id],
      );
      return links.map((row) => row['ingredient_id'] as int).toSet();
    }

    test(
      'Amlodipine equivalents share ingredients and alternatives share none',
      () async {
        final product = (await service.searchProducts(
          'amlodipine',
          marketFilter: 'UK',
        )).first;
        final detail = (await service.getProductDetail(product.id))!;
        final ids = await ingredientIds(product.id);
        expect(ids, hasLength(1));
        expect(detail.ingredients.single.id, ids.single);
        expect(detail.monographs.single.ingredientId, ids.single);
        expect(detail.monographs.single.hasAnyContent, isTrue);
        expect(detail.egEquivalents, isNotEmpty);
        expect(detail.ukEquivalents, isNotEmpty);
        expect(detail.egEquivalents.length, lessThanOrEqualTo(25));
        expect(detail.ukEquivalents.length, lessThanOrEqualTo(25));
        expect(detail.egEquivalents.every((p) => p.isEgypt), isTrue);
        expect(detail.ukEquivalents.every((p) => p.market == 'UK'), isTrue);
        for (final item in [...detail.egEquivalents, ...detail.ukEquivalents]) {
          expect(item.id, isNot(product.id));
          expect(item.tradeName.toUpperCase(), isNot(contains('(CANCELLED)')));
          expect(await ingredientIds(item.id), equals(ids));
        }
        expect(detail.therapeuticAlternatives, isNotEmpty);
        expect(detail.therapeuticAlternatives.length, lessThanOrEqualTo(50));
        for (final item in detail.therapeuticAlternatives) {
          expect(item.bnfParagraphCode, product.bnfParagraphCode);
          expect(item.tradeName.toUpperCase(), isNot(contains('(CANCELLED)')));
          expect((await ingredientIds(item.id)).intersection(ids), isEmpty);
        }
      },
    );

    test(
      'Combination products prioritize the most shared ingredients when non-exact',
      () async {
        final detail = (await service.getProductDetail(
          29734,
          exactIngredients: false,
        ))!;
        final ids = await ingredientIds(detail.product.id);
        expect(ids, hasLength(2));
        for (final group in [detail.egEquivalents, detail.ukEquivalents]) {
          final counts = <int>[];
          for (final item in group) {
            counts.add((await ingredientIds(item.id)).intersection(ids).length);
          }
          expect(counts, isNotEmpty);
          expect(counts.last, greaterThan(0));
          expect(
            counts,
            orderedEquals([...counts]..sort((a, b) => b.compareTo(a))),
          );
        }
        for (final item in detail.therapeuticAlternatives) {
          expect((await ingredientIds(item.id)).intersection(ids), isEmpty);
        }
      },
    );

    test('ID lookup keeps order and duplicates across batches', () async {
      final ids = [3084, 1, 3083, 1, ...List.generate(950, (i) => 950 - i)];
      final products = await service.getProductsByIds(ids);
      expect(products.map((p) => p.id), orderedEquals(ids));
      expect(await service.getProductsByIds([]), isEmpty);
      expect(await service.getProductsByIds([-1]), isEmpty);
      expect(await service.getProductDetail(-1), isNull);
      expect(await service.getIngredientDetail(-1), isNull);
    });

    test(
      'BNF 04.07 analgesics resolve under Pain & Anti-Inflammatories consistently',
      () async {
        final cetal = (await service.searchProducts('CETAL 500 MG')).firstWhere(
          (p) => p.tradeName == 'CETAL 500 MG 20 TABS.',
        );
        expect(cetal.bnfChapterCode, '10');
        expect(cetal.bnfSectionCode, '1004');
        expect(cetal.bnfParagraphCode, '040701');
        expect(cetal.bnfLabel, 'BNF 4.7');
        expect(cetal.bnfLabel, isNot('BNF 10'));
        expect(cetal.chapterName, 'Pain & Anti-Inflammatories');
        expect(cetal.chapterName, isNot('Neurology & Psychiatry'));

        final paracetamol = (await service.searchIngredients(
          'paracetamol',
        )).singleWhere((i) => i.canonicalName == 'paracetamol');
        expect(paracetamol.bnfChapterCode, '10');
        expect(paracetamol.bnfSectionCode, '1004');
        expect(paracetamol.bnfParagraphCode, '040701');

        final chapters = await service.getChapters();
        final pain = chapters.singleWhere((c) => c.code == '10');
        final neuro = chapters.singleWhere((c) => c.code == '04');
        expect(pain.egCount, 1904);
        expect(pain.ukCount, 2700);
        expect(neuro.egCount, 1848);
        expect(neuro.ukCount, 3541);

        final mismatched = await reference.rawQuery('''
          SELECT COUNT(*) AS cnt FROM products p
          JOIN bnf_paragraphs b ON b.code = p.bnf_paragraph_code
          WHERE p.bnf_chapter_code != b.chapter_code
             OR p.bnf_section_code != b.section_code
        ''');
        expect(mismatched.single['cnt'], 0);
        final mismatchedIng = await reference.rawQuery('''
          SELECT COUNT(*) AS cnt FROM ingredients i
          JOIN bnf_paragraphs b ON b.code = i.bnf_paragraph_code
          WHERE i.bnf_chapter_code != b.chapter_code
             OR i.bnf_section_code != b.section_code
        ''');
        expect(mismatchedIng.single['cnt'], 0);
        final neuroSections = await service.getSections('04');
        expect(
          neuroSections.singleWhere((s) => s.code == '0407').name,
          'Neuropathic Pain & Migraine',
        );
      },
    );

    test(
      'Clinical safety remediations hold across monographs and products',
      () async {
        final paracetamol = (await reference.query(
          'monographs',
          where: 'ingredient_id = ?',
          whereArgs: [684],
        )).single;
        final pDose = paracetamol['how_to_take'] as String;
        final pWarn = paracetamol['serious_side_effects'] as String;
        expect(pDose, contains('4,000 mg'));
        expect(pDose, contains('4 g'));
        expect(pDose.toLowerCase(), isNot(contains('10 tablets')));
        expect(pDose.toLowerCase(), isNot(contains('2 tablets')));
        expect(pWarn.toLowerCase(), isNot(contains('10 tablets')));
        expect(pWarn.toLowerCase(), isNot(contains('5 tablets')));
        expect(paracetamol['keywords_json'] as String, contains('Adults & 12+'));
        expect(
          paracetamol['keywords_json'] as String,
          isNot(contains('Pediatric Dose')),
        );

        final mtx = (await reference.query(
          'monographs',
          columns: ['how_to_take'],
          where: 'ingredient_id = ?',
          whereArgs: [1354],
        )).single['how_to_take'] as String;
        expect(mtx, contains('ONCE WEEKLY'));

        for (final id in [762, 598]) {
          final preg = (await reference.query(
            'monographs',
            columns: ['pregnancy_breastfeeding'],
            where: 'ingredient_id = ?',
            whereArgs: [id],
          )).single['pregnancy_breastfeeding'] as String;
          expect(preg.toLowerCase(), contains('teratogenicity'));
        }

        final aspirinContra = (await reference.query(
          'monographs',
          columns: ['who_can_cannot_take'],
          where: 'ingredient_id = ?',
          whereArgs: [348],
        )).single['who_can_cannot_take'] as String;
        expect(aspirinContra, contains("Reye's syndrome"));
        expect(aspirinContra, contains('under 16 years'));

        final truncated = await reference.rawQuery('''
          SELECT COUNT(*) AS cnt FROM monographs
          WHERE how_to_take LIKE '%...%' OR how_to_take LIKE '%\u2026%'
             OR who_can_cannot_take LIKE '%...%' OR who_can_cannot_take LIKE '%\u2026%'
             OR serious_side_effects LIKE '%...%' OR serious_side_effects LIKE '%\u2026%'
             OR pregnancy_breastfeeding LIKE '%...%' OR pregnancy_breastfeeding LIKE '%\u2026%'
             OR interactions LIKE '%...%' OR interactions LIKE '%\u2026%'
             OR overdose LIKE '%...%' OR overdose LIKE '%\u2026%'
        ''');
        expect(truncated.single['cnt'], 0);

        final dirtyNames = await reference.rawQuery('''
          SELECT COUNT(*) AS cnt FROM products
          WHERE UPPER(trade_name) LIKE '%N/A YET%'
             OR UPPER(trade_name) LIKE '%(N/A)%'
        ''');
        expect(dirtyNames.single['cnt'], 0);

        final nefopam = (await reference.query(
          'products',
          columns: ['trade_name'],
          where: 'id = ?',
          whereArgs: [44113],
        )).single['trade_name'] as String;
        expect(nefopam, 'NEFOPAM 20MG/ML 3 AMPS.');
      },
    );

    test(
      'Autocomplete suggestions normalize names, deduplicate variants, and honor mode and market filters',
      () async {
        expect(await service.getSearchSuggestions('   '), isEmpty);
        expect(await service.getSearchSuggestions('()-*/"'), isEmpty);

        final panEg = await service.getSearchSuggestions(
          'pan',
          marketFilter: 'EG',
          limit: 6,
        );
        expect(panEg, hasLength(6));
        expect(panEg.every((s) => !s.isIngredient), isTrue);
        expect(panEg.every((s) => s.market == null && s.subtitle == null), isTrue);
        expect(
          panEg.where((s) => s.text == 'Panadol Extra'),
          hasLength(1),
        );
        expect(panEg.first.text.toLowerCase(), startsWith('pan'));
        expect(
          panEg.map((s) => s.text.toLowerCase()).toSet(),
          hasLength(panEg.length),
        );
        expect(
          panEg.any((s) => RegExp(r'\b(mg|tabs?|caps?)\b', caseSensitive: false).hasMatch(s.text)),
          isFalse,
        );

        final egProducts = await service.getSearchSuggestions(
          'parac',
          marketFilter: 'EG',
          limit: 6,
        );
        expect(egProducts, hasLength(6));
        expect(egProducts.first.text, 'Paracetamol');
        expect(
          egProducts.map((s) => s.text.toLowerCase()).toSet(),
          hasLength(egProducts.length),
        );

        final ukProducts = await service.getSearchSuggestions(
          'amlo',
          marketFilter: 'UK',
          limit: 6,
        );
        expect(ukProducts, hasLength(6));
        expect(ukProducts.first.text.toLowerCase(), startsWith('amlo'));
        expect(ukProducts.every((s) => s.subtitle == null && s.market == null), isTrue);

        final ingredients = await service.getSearchSuggestions(
          'parac',
          ingredients: true,
          limit: 6,
        );
        expect(ingredients, isNotEmpty);
        expect(ingredients.length, lessThanOrEqualTo(6));
        expect(ingredients.first.text, 'Paracetamol');
        expect(ingredients.every((s) => s.isIngredient), isTrue);
        expect(ingredients.every((s) => s.subtitle == null && s.market == null), isTrue);
      },
    );

    test(
      'Dropped-initial and mispaired FDA label remediations are verified',
      () async {
        final fields = [
          'summary',
          'what_it_is_for',
          'how_to_take',
          'missed_dose',
          'overdose',
          'common_side_effects',
          'serious_side_effects',
          'who_can_cannot_take',
          'pregnancy_breastfeeding',
          'interactions',
          'food_alcohol',
        ];
        final allRows = await reference.rawQuery(
          'SELECT ingredient_id, ${fields.join(', ')} FROM monographs',
        );
        final byId = {
          for (final row in allRows)
            row['ingredient_id'] as int: {
              for (final f in fields) f: (row[f] as String?) ?? '',
            },
        };

        // Zero missing-N "Ever share" anywhere across all monographs.
        final missingN = RegExp(r'(?<![Nn])ever\s+share', caseSensitive: false);
        for (final entry in byId.entries) {
          final joined = entry.value.values.join('\n');
          expect(
            missingN.hasMatch(joined),
            isFalse,
            reason: 'Ingredient ${entry.key} contains missing-N ever share',
          );
        }

        // Insulin glargine (1068) and Lispro (1057) explicitly read Never share.
        expect(byId[1068]!['serious_side_effects'], contains('Never share'));
        expect(byId[1068]!['serious_side_effects'], isNot(contains('Ever share')));
        expect(byId[1057]!['serious_side_effects'], contains('Never share'));

        // Mispaired / wrong-formulation label fixes.
        expect(
          byId[2020]!.values.join('\n').toLowerCase(),
          isNot(contains('pump actuations')),
        );
        expect(
          byId[1061]!.values.join('\n').toUpperCase(),
          isNot(contains('AFREZZA')),
        );
        expect(
          byId[762]!.values.join('\n').toLowerCase(),
          isNot(contains('intravenous use only')),
        );
        expect(
          byId[488]!.values.join('\n').toLowerCase(),
          isNot(contains('butalbital')),
        );
        expect(
          byId[679]!.values.join('\n').toLowerCase(),
          isNot(contains('butalbital')),
        );
        expect(
          byId[1559]!.values.join('\n').toLowerCase(),
          isNot(contains('pellets')),
        );
      },
    );

    test(
      'Root-cause clinical safety remediations hold across equivalents, BNFs, and monographs',
      () async {
        // CETAL 500 MG equivalents: strictly pure Paracetamol, no cancelled, oral tablets before syrups/drops.
        final cetal = (await service.getProductDetail(33223, includeAll: true))!;
        expect(cetal.egEquivalents, isNotEmpty);
        for (final eq in cetal.egEquivalents) {
          expect(await ingredientIds(eq.id), equals({684}));
          expect(eq.tradeName.toUpperCase(), isNot(contains('CONGESTAL')));
          expect(eq.tradeName.toUpperCase(), isNot(contains('BUSCOPAN')));
          expect(eq.tradeName.toUpperCase(), isNot(contains('(CANCELLED)')));
        }
        final firstLiquidIdx = cetal.egEquivalents.indexWhere(
          (p) => p.route != cetal.product.route,
        );
        if (firstLiquidIdx >= 0) {
          expect(
            cetal.egEquivalents
                .skip(firstLiquidIdx)
                .any((p) => p.route == cetal.product.route),
            isFalse,
          );
        }

        // AMLODIPINE 10MG equivalents: strictly pure Amlodipine.
        final amlo = (await service.getProductDetail(30013, includeAll: true))!;
        expect(amlo.egEquivalents, isNotEmpty);
        for (final eq in amlo.egEquivalents) {
          expect(await ingredientIds(eq.id), equals({285}));
          expect(eq.tradeName.toUpperCase(), isNot(contains('CONCOR AMLO')));
          expect(eq.tradeName.toUpperCase(), isNot(contains('ALKAPRESS PLUS')));
        }
        // AMLODIPINE 10MG EG alternatives: dihydropyridines (same route/strength) before Verapamil/Diltiazem.
        final amloDefault = (await service.getProductDetail(30013))!;
        final amloDefaultEgAlts = amloDefault.therapeuticAlternatives
            .where((a) => a.isEgypt)
            .toList();
        expect(amloDefaultEgAlts, isNotEmpty);
        expect(
          DatabaseService.isDihydropyridineCcb(amloDefaultEgAlts.first),
          isTrue,
        );
        expect(
          amloDefaultEgAlts.first.tradeName.toUpperCase(),
          contains('10'),
        );
        expect(
          amloDefaultEgAlts.first.tradeName.toUpperCase(),
          isNot(contains('VERAPAMIL')),
        );
        expect(
          amloDefaultEgAlts.first.tradeName.toUpperCase(),
          isNot(contains('DILTIAZEM')),
        );

        final amloEgAlts = amlo.therapeuticAlternatives
            .where((a) => a.isEgypt)
            .toList();
        expect(amloEgAlts, isNotEmpty);
        final firstNonDhpIdx = amloEgAlts.indexWhere((a) {
          final sci = (a.scientificName ?? '').toUpperCase();
          return sci.contains('VERAPAMIL') || sci.contains('DILTIAZEM');
        });
        expect(firstNonDhpIdx, greaterThan(0));
        final sameRouteDhpAfter = amloEgAlts
            .skip(firstNonDhpIdx)
            .any(
              (a) =>
                  a.route == amlo.product.route &&
                  DatabaseService.isDihydropyridineCcb(a),
            );
        expect(sameRouteDhpAfter, isFalse);
        for (final alt in amloEgAlts) {
          expect(alt.bnfParagraphCode, '020602');
          final up = alt.tradeName.toUpperCase();
          expect(up, isNot(contains('CIBADREX')));
          expect(up, isNot(contains('VASTAREL')));
          expect(up, isNot(contains('VASTOR')));
        }
        final cibadrex = (await service.getProductDetail(33420))!.product;
        expect(cibadrex.bnfParagraphCode, '020505');
        final vastarel = (await service.getProductDetail(52601))!.product;
        expect(vastarel.bnfParagraphCode, '020603');
        final vastor = (await service.getProductDetail(52610))!.product;
        expect(vastor.bnfParagraphCode, '020603');
        final norflex = (await service.getProductDetail(44646))!.product;
        expect(norflex.bnfParagraphCode, '100202');

        // PANADOL EXTRA & PANADOL COLD & FLU resolve under Paracetamol, not Caffeine/0404 ADHD.
        for (final pid in [45830, 45828]) {
          final d = (await service.getProductDetail(pid))!;
          expect(d.product.bnfChapterCode, '10');
          expect(d.product.bnfSectionCode, '1004');
          expect(d.product.bnfParagraphCode, '040701');
          expect(d.monographs.first.ingredientId, 684);
          expect(
            d.therapeuticAlternatives.any(
              (a) =>
                  (a.scientificName?.toUpperCase().contains('ATOMOXETINE') ??
                      false) ||
                  (a.scientificName?.toUpperCase().contains('DOXYLAMINE') ??
                      false),
            ),
            isFalse,
          );
        }

        // AUGMENTIN 1 GM defaults to Co-amoxiclav monograph; LIMITLESS HYDRATE CHARGE moved to 09/0902.
        final aug = (await service.getProductDetail(30902))!;
        expect(aug.monographs.first.ingredientId, 824);
        final hydrate = (await service.getProductDetail(41713))!;
        expect(hydrate.product.bnfChapterCode, '09');
        expect(hydrate.product.bnfSectionCode, '0902');

        // BRUFEN 200 MG / Ibuprofen under Pain & Anti-Inflammatories (10/1001/100101), no Oxytocin alternatives.
        final brufen = (await service.getProductDetail(32273))!;
        expect(brufen.product.bnfChapterCode, '10');
        expect(brufen.product.bnfSectionCode, '1001');
        expect(brufen.product.bnfParagraphCode, '100101');
        expect(
          brufen.therapeuticAlternatives.any(
            (a) => a.tradeName.toUpperCase().contains('OXYCINON'),
          ),
          isFalse,
        );

        Future<Map<String, Object?>> mono(int id) async =>
            (await reference.query(
              'monographs',
              where: 'ingredient_id = ?',
              whereArgs: [id],
            )).single;

        final ibu = await mono(1245);
        expect(ibu['pregnancy_breastfeeding'] as String, contains('30 weeks'));

        final amloMono = await mono(285);
        expect(
          amloMono['summary'] as String,
          contains('chronic stable angina'),
        );
        final amloLines = (amloMono['how_to_take'] as String).split('\n');
        final pedLine = amloLines.firstWhere((l) => l.contains('6 to 17 years'));
        expect(pedLine, isNot(contains('10 mg')));

        final cipro = (await mono(917))['how_to_take'] as String;
        expect(cipro, contains('250-500 mg'));
        expect(cipro, contains('30-50 mL/min'));
        expect(cipro, isNot(contains('250500 mg')));
        expect(cipro, isNot(contains('3050 mL/min')));

        final levo = (await mono(777))['how_to_take'] as String;
        expect(levo.toUpperCase(), isNot(contains('DO NOT SWALLOW')));

        final cbz = (await mono(752))['pregnancy_breastfeeding'] as String;
        expect(cbz.toLowerCase(), contains('neural tube defects'));

        final amik = (await mono(861))['serious_side_effects'] as String;
        expect(amik.toLowerCase(), contains('nephrotoxicity'));
        expect(amik.toLowerCase(), contains('ototoxicity'));

        final omep = await mono(52);
        expect(
          omep['keywords_json'] as String,
          isNot(contains('Asthma / COPD')),
        );
      },
    );

    test(
      'All 2,425 monographs have clean sequential numbering without stub lines',
      () async {
        final numberedFields = [
          'what_it_is_for',
          'how_to_take',
          'missed_dose',
          'overdose',
          'common_side_effects',
          'serious_side_effects',
          'who_can_cannot_take',
          'pregnancy_breastfeeding',
          'interactions',
          'food_alcohol',
        ];
        final rows = await reference.rawQuery(
          'SELECT ingredient_id, summary, ${numberedFields.join(', ')} FROM monographs',
        );
        final stubLine = RegExp(r'^\d+\.\s*\d*\.?$');
        final doubleNum = RegExp(r'^\d+\.\s+\d+[\.\)]\s+');
        final sumNum = RegExp(r'^\s*\d+[\.\)]\s+');
        for (final row in rows) {
          final id = row['ingredient_id'] as int;
          final summary = row['summary'] as String?;
          if (summary != null && summary.isNotEmpty) {
            expect(
              sumNum.hasMatch(summary),
              isFalse,
              reason: 'Ingredient $id summary has leading number: $summary',
            );
          }
          for (final f in numberedFields) {
            final text = row[f] as String?;
            if (text == null || text.isEmpty) continue;
            final lines = text.split('\n');
            for (var i = 0; i < lines.length; i++) {
              final ln = lines[i];
              expect(
                stubLine.hasMatch(ln),
                isFalse,
                reason: 'Stub line in [$id:$f]: "$ln"',
              );
              expect(
                doubleNum.hasMatch(ln),
                isFalse,
                reason: 'Double-numbered line in [$id:$f]: "$ln"',
              );
              final match = RegExp(r'^(\d+)\.\s+(.+)$').firstMatch(ln);
              expect(
                match != null && int.parse(match.group(1)!) == i + 1,
                isTrue,
                reason: 'Non-sequential line in [$id:$f]: "$ln"',
              );
            }
          }
        }

        final para = (await reference.query(
          'monographs',
          columns: ['summary', 'what_it_is_for', 'how_to_take'],
          where: 'ingredient_id = ?',
          whereArgs: [684],
        )).single;
        final paraSummary = para['summary'] as String;
        expect(
          paraSummary.toLowerCase(),
          isNot(contains('uses temporarily relieves')),
        );
        expect(
          paraSummary,
          'Analgesic and antipyretic used for the temporary relief of mild to moderate pain and reduction of fever.',
        );
        final paraWifLines = (para['what_it_is_for'] as String).split('\n');
        expect(paraWifLines, hasLength(2));
        expect(paraWifLines[0], startsWith('1. '));
        expect(paraWifLines[0], endsWith('.'));
        expect(paraWifLines[1], startsWith('2. '));
        expect(paraWifLines[1], endsWith('.'));
        final paraLines = (para['how_to_take'] as String).split('\n');
        expect(paraLines, hasLength(4));
        expect(
          paraLines.first,
          startsWith('1. Adults and adolescents 12 years and older:'),
        );
      },
    );

    test(
      'Sampled names and clinical content contain no Arabic characters',
      () async {
        final samples = <String?>[];
        for (final chapter in await service.getChapters()) {
          samples.add(chapter.name);
        }
        for (final name in ['amoxicillin', 'amlodipine', 'mebeverine']) {
          for (final p in await service.searchProducts(name)) {
            samples.addAll([
              p.tradeName,
              p.scientificName,
              p.manufacturer,
              p.route,
              p.drugClass,
              p.chapterName,
              p.sectionName,
              p.paragraphName,
            ]);
          }
          final ingredient = (await service.searchIngredients(name)).first;
          final m = (await service.getIngredientDetail(ingredient.id))!
              .monograph!;
          samples.addAll([
            ingredient.canonicalName,
            m.ingredientName,
            m.summary,
            m.whatItIsFor,
            m.howToTake,
            m.missedDose,
            m.overdose,
            m.commonSideEffects,
            m.seriousSideEffects,
            m.whoCanCannotTake,
            m.pregnancyBreastfeeding,
            m.interactions,
            m.foodAlcohol,
            m.source,
            m.lastReviewed,
          ]);
        }
        expect(
          samples.whereType<String>().join(' '),
          isNot(matches(RegExp(r'[\u0600-\u06FF]'))),
        );
      },
    );
  });
}
