import 'package:dawaa_app/data/database_service.dart';
import 'package:dawaa_app/data/dosage_form.dart';
import 'package:dawaa_app/data/models.dart';
import 'package:dawaa_app/screens/ingredient_detail_screen.dart';
import 'package:dawaa_app/screens/paragraph_drugs_screen.dart';
import 'package:dawaa_app/screens/product_detail_screen.dart';
import 'package:dawaa_app/state/app_settings.dart';
import 'package:dawaa_app/theme/dawaa_theme.dart';
import 'package:dawaa_app/widgets/detail_body.dart';
import 'package:dawaa_app/widgets/monograph_view.dart';
import 'package:dawaa_app/widgets/product_card.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  String firstPoint(String text) =>
      text.trim().split('\n').first.replaceFirst(RegExp(r'^\d+\.\s+'), '');
  final db = DatabaseService.instance;
  late AppSettings settings;
  late int productId;
  late int ingredientId;

  setUpAll(() async {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfiNoIsolate;
    await db.initWithPath(
      '/home/mohameds/dawaa/data_pipeline/output/dawaa_en.db',
    );
    productId = (await db.searchProducts(
      'amlodipine',
      marketFilter: 'UK',
    )).first.id;
    ingredientId = (await db.searchIngredients('amlodipine')).first.id;
  });
  tearDownAll(db.close);
  Future<void> loadSettings() async {
    SharedPreferences.setMockInitialValues({});
    settings = await AppSettings.load();
    addTearDown(settings.dispose);
  }

  Future<void> show(
    WidgetTester tester,
    Widget page, {
    bool dark = false,
  }) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      MaterialApp(
        theme: dark ? DawaaTheme.dark() : DawaaTheme.light(),
        scrollBehavior: const DawaaScrollBehavior(),
        home: page,
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> tap(WidgetTester tester, Finder finder) async {
    await tester.tap(finder);
    await tester.pumpAndSettle();
  }

  testWidgets(
    'Real numbered indications show stored badges and selectable point rows',
    (tester) async {
      final ingredient = (await db.searchIngredients('omeprazole')).first;
      final notes = (await db.getIngredientDetail(ingredient.id))!.monograph!;
      await show(
        tester,
        Scaffold(
          body: SingleChildScrollView(child: MonographView(monograph: notes)),
        ),
      );
      final card = find
          .ancestor(
            of: find.text('Indications & Pharmacology'),
            matching: find.byType(Card),
          )
          .first;
      Finder within(Finder finder) =>
          find.descendant(of: card, matching: finder);
      final labels = tester
          .widgetList<MonographKeywordBadge>(
            within(find.byType(MonographKeywordBadge)),
          )
          .map((badge) => badge.label);
      expect(labels, notes.keywordsFor('what_it_is_for'));
      expect(labels, contains('GERD / Reflux'));
      final lines = notes.whatItIsFor!.split('\n');
      expect(lines, isNotEmpty);
      for (var i = 0; i < lines.length; i++) {
        final badge = within(find.text('${i + 1}'));
        final point = within(find.text(firstPoint(lines[i])));
        expect(badge, findsOneWidget);
        expect(point, findsOneWidget);
        expect(within(find.text(lines[i])), findsNothing);
        expect(
          tester.getCenter(badge).dx,
          lessThan(tester.getTopLeft(point).dx),
        );
        expect(tester.widget<Text>(point).style!.height, 1.48);
        expect(
          find.ancestor(of: point, matching: find.byType(SelectionArea)),
          findsWidgets,
        );
      }
      await tap(tester, find.text('Indications & Pharmacology'));
      expect(within(find.text('1')), findsNothing);
      expect(within(find.text('GERD / Reflux')), findsOneWidget);
    },
  );

  testWidgets(
    'Partial keyword map leaves missing sections untagged and preserves legacy lines',
    (tester) async {
      final notes = ClinicalMonograph.fromMap({
        'ingredient_id': -8,
        'ingredient_name': 'Example',
        'keywords_json': '{"common_side_effects":["Skin Rash"]}',
        'how_to_take': '1. First point.\n\n2.5 mg once daily.\nLegacy text.',
        'serious_side_effects': 'Anaphylaxis',
      });
      await show(
        tester,
        Scaffold(
          body: SingleChildScrollView(child: MonographView(monograph: notes)),
        ),
      );
      expect(find.byType(MonographKeywordBadge), findsNothing);
      expect(find.text('First point.'), findsOneWidget);
      expect(find.text('2.5 mg once daily.'), findsOneWidget);
      expect(find.text('Legacy text.'), findsOneWidget);
      expect(find.text('3'), findsOneWidget);
    },
  );

  for (final dark in [false, true]) {
    testWidgets(
      'Keywords stay above full text in ${dark ? "dark" : "light"} mode',
      (tester) async {
        const common = 'Nausea, vomiting and headache were reported.';
        const warnings = 'Anaphylaxis and angioedema were reported.';
        final notes = ClinicalMonograph.fromMap({
          'ingredient_id': -12,
          'ingredient_name': 'Sample',
          'common_side_effects': common,
          'serious_side_effects': warnings,
          'food_alcohol': 'Consult your doctor.',
        });
        await show(
          tester,
          Scaffold(
            body: SingleChildScrollView(child: MonographView(monograph: notes)),
          ),
          dark: dark,
        );
        final badges = find.byType(MonographKeywordBadge);
        expect(badges, findsNWidgets(5));
        expect(find.text(common), findsNothing);
        expect(find.text(warnings), findsNothing);
        expect(find.byType(Divider), findsNothing);
        for (final (label, heading, body, fill) in [
          (
            'Nausea',
            'Common Side Effects',
            common,
            dark ? 0xFF162C40 : 0xFFE0F2FE,
          ),
          (
            'Anaphylaxis',
            'Serious Warnings & Precautions',
            warnings,
            dark ? 0xFF3A2910 : 0xFFFEF3C7,
          ),
        ]) {
          final tag = find.text(label);
          final box = tester.widget<DecoratedBox>(
            find.ancestor(of: tag, matching: find.byType(DecoratedBox)).first,
          );
          final decoration = box.decoration as BoxDecoration;
          expect(decoration.color, Color(fill));
          expect(decoration.borderRadius, BorderRadius.circular(8));
          expect(
            tester.getTopLeft(tag).dy,
            greaterThan(tester.getBottomLeft(find.text(heading)).dy),
          );
          await tap(tester, tag);
          expect(find.text(body), findsOneWidget);
          expect(
            tester.getTopLeft(find.text(body)).dy,
            greaterThan(tester.getBottomLeft(tag).dy),
          );
          expect(find.byType(Divider), findsOneWidget);
          await tap(tester, find.text(heading));
          expect(find.text(body), findsNothing);
          expect(tag, findsOneWidget);
        }
      },
    );
  }

  testWidgets(
    'Ingredient forms combine with sorting, search and market changes',
    (tester) async {
      await loadSettings();
      await show(
        tester,
        IngredientDetailScreen(ingredientId: 917, settings: settings),
        dark: true,
      );
      for (final (market, label, form) in [
        ('EG', 'Egypt (81)', DosageFormFilter.injections),
        ('UK', 'UK (46)', DosageFormFilter.drops),
      ]) {
        await tap(tester, find.text(label));
        expect(
          tester
              .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'All Forms'))
              .selected,
          isTrue,
        );
        final target = find.text(form.label);
        await Scrollable.of(
          tester.element(target),
          axis: Axis.horizontal,
        ).position.ensureVisible(tester.renderObject(target));
        await tester.pumpAndSettle();
        await tap(tester, target);
        if (market == 'EG') await tap(tester, find.text('Lowest Price'));
        final cards = tester.widgetList<ProductCard>(find.byType(ProductCard));
        expect(cards, isNotEmpty);
        for (final card in cards) {
          expect(card.product.market, market);
          expect(classifyProductDosageForm(card.product), contains(form));
        }
        await tester.enterText(find.byType(TextField), 'zzznomatch');
        await tester.pump();
        expect(find.text('No matching brands found.'), findsOneWidget);
        await tap(tester, find.byTooltip('Clear search'));
        expect(find.byType(ProductCard), findsWidgets);
        expect(
          tester.widget<TextField>(find.byType(TextField)).controller!.text,
          isEmpty,
        );
        expect(
          tester
              .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, form.label))
              .selected,
          isTrue,
        );
      }
    },
  );

  testWidgets(
    'Safety shortcuts reveal only available sections and scroll to warnings',
    (tester) async {
      final notes = ClinicalMonograph.fromMap({
        'ingredient_id': 1,
        'ingredient_name': 'Sample',
        'summary': 'Overview',
        'how_to_take': 'Dosing details. ' * 250,
        'serious_side_effects': 'Warning detail. ' * 140,
        'pregnancy_breastfeeding': '  ',
        'food_alcohol': null,
        'interactions': 'Interaction details.',
      });
      await show(
        tester,
        Scaffold(
          body: DetailBody(
            header: const SizedBox(height: 120),
            tabs: const ['Clinical Info', 'Egypt', 'UK'],
            content: (_) => [
              SliverToBoxAdapter(child: MonographView(monograph: notes)),
            ],
          ),
        ),
      );
      expect(find.text('Dosing'), findsOneWidget);
      expect(find.text('Pregnancy'), findsNothing);
      expect(find.text('Overdose'), findsNothing);
      expect(find.text('Food & Alcohol'), findsNothing);
      expect(find.text('Interactions'), findsOneWidget);
      final heading = find.text('Serious Warnings & Precautions');
      expect(tester.getTopLeft(heading).dy, greaterThan(844));
      expect(find.text(firstPoint(notes.seriousSideEffects!)), findsNothing);
      await tap(tester, find.text('Warnings'));
      expect(find.text(firstPoint(notes.seriousSideEffects!)), findsOneWidget);
      expect(
        tester.getTopLeft(heading).dy,
        greaterThan(tester.getBottomLeft(find.text('Clinical Info')).dy),
      );
      expect(tester.getBottomLeft(heading).dy, lessThan(844));
      expect(heading.hitTestable(), findsOneWidget);
    },
  );

  testWidgets(
    'OpenFDA product, notes, bookmark, summary, related lists and classification',
    (tester) async {
      await loadSettings();
      String? clipboard;
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        (call) async {
          if (call.method == 'Clipboard.setData') {
            clipboard = call.arguments['text'] as String;
          }
          return null;
        },
      );
      addTearDown(
        () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          SystemChannels.platform,
          null,
        ),
      );
      final detail = (await db.getProductDetail(
        productId,
        exactIngredients: true,
        includeAll: true,
      ))!;
      final notes = detail.monographs.single;
      expect(notes.source, 'openFDA / DailyMed');
      await show(
        tester,
        ProductDetailScreen(productId: productId, settings: settings),
      );
      expect(find.text(detail.product.tradeName), findsOneWidget);
      expect(settings.recents, [productId]);
      expect(find.text('Clinical Overview'), findsOneWidget);
      expect(
        find.text(
          'Source: US FDA / NIH monograph — verify against local EDA or UK BNF dosing.',
        ),
        findsOneWidget,
      );
      expect(find.text(firstPoint(notes.whatItIsFor!)), findsOneWidget);
      expect(find.text(firstPoint(notes.howToTake!)), findsOneWidget);
      expect(find.text(firstPoint(notes.seriousSideEffects!)), findsNothing);
      await tap(tester, find.text('Expand all'));
      expect(find.text(firstPoint(notes.seriousSideEffects!)), findsOneWidget);
      await tap(tester, find.text('Collapse all'));
      expect(find.text(firstPoint(notes.howToTake!)), findsNothing);
      expect(find.text(notes.summary!.trim()), findsOneWidget);
      await tap(tester, find.byTooltip('Bookmark'));
      expect(settings.bookmarks, [productId]);
      expect(find.byTooltip('Remove bookmark'), findsOneWidget);
      await tap(tester, find.byTooltip('Copy Summary'));
      expect(clipboard, contains(detail.product.tradeName));
      expect(clipboard, contains('Active Ingredients: Amlodipine'));
      expect(clipboard, contains(detail.product.paragraphName!));
      expect(find.text('Clinical summary copied'), findsOneWidget);
      await tester.pump(const Duration(seconds: 3));
      await tester.pumpAndSettle();
      await tap(tester, find.text('Equivalents (20)'));
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'UK'))
            .selected,
        isTrue,
      );
      expect(find.text('20 UK equivalents'), findsOneWidget);
      expect(find.text('Lowest Price'), findsNothing);
      expect(
        tester
            .widget<ProductCard>(find.byType(ProductCard).first)
            .product
            .market,
        'UK',
      );
      await tap(tester, find.widgetWithText(ChoiceChip, 'Egypt (EG)'));
      expect(find.text('Equivalents (30)'), findsOneWidget);
      expect(find.text('30 Egyptian equivalents'), findsOneWidget);
      expect(find.text('Lowest Price'), findsOneWidget);
      expect(
        tester
            .widget<ProductCard>(find.byType(ProductCard).first)
            .product
            .isEgypt,
        isTrue,
      );
      await tap(tester, find.widgetWithText(ChoiceChip, 'All'));
      expect(find.text('Equivalents (50)'), findsOneWidget);
      expect(find.text('50 equivalents'), findsOneWidget);
      await tap(tester, find.textContaining('Alternatives ('));
      expect(
        find.text(
          'Therapeutic alternatives share a drug class, not identical safety profiles. Verify age limits, contraindications, and interactions before switching.',
        ),
        findsOneWidget,
      );
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'UK'))
            .selected,
        isTrue,
      );
      expect(
        find.text(
          'Different active ingredients within the same therapeutic group.',
        ),
        findsOneWidget,
      );
      await tester.drag(find.byType(CustomScrollView), const Offset(0, -320));
      await tester.pumpAndSettle();
      expect(find.byType(ProductCard), findsWidgets);
      expect(
        tester
            .widgetList<ProductCard>(find.byType(ProductCard))
            .every((card) => card.product.market == 'UK'),
        isTrue,
      );
      final egAltChip = find.widgetWithText(ChoiceChip, 'Egypt (EG)');
      await tester.ensureVisible(egAltChip);
      await tester.pumpAndSettle();
      await tap(tester, egAltChip);
      await tester.drag(find.byType(CustomScrollView), const Offset(0, -320));
      await tester.pumpAndSettle();
      expect(find.byType(ProductCard), findsWidgets);
      expect(
        tester
            .widgetList<ProductCard>(find.byType(ProductCard))
            .every((card) => card.product.isEgypt),
        isTrue,
      );
      await tester.drag(find.byType(CustomScrollView), const Offset(0, 900));
      await tester.pumpAndSettle();
      await tap(tester, find.byType(BnfLink));
      expect(
        tester
            .widget<ParagraphDrugsScreen>(find.byType(ParagraphDrugsScreen))
            .paragraphCode,
        detail.product.bnfParagraphCode,
      );
    },
  );

  testWidgets(
    'EG product CETAL 500 MG resolves to Pain & Anti-Inflammatories and defaults tabs to Egypt',
    (tester) async {
      await loadSettings();
      final cetal = (await db.searchProducts('CETAL 500 MG')).singleWhere(
        (p) => p.tradeName == 'CETAL 500 MG 20 TABS.',
      );
      await show(
        tester,
        ProductDetailScreen(productId: cetal.id, settings: settings),
        dark: true,
      );
      expect(
        find.textContaining('Pain & Anti-Inflammatories · BNF 4.7'),
        findsOneWidget,
      );
      expect(find.textContaining('BNF 10'), findsNothing);
      expect(find.textContaining('Neurology & Psychiatry'), findsNothing);
      await show(
        tester,
        Scaffold(body: ProductCard(product: cetal)),
      );
      expect(find.text('BNF 4.7'), findsOneWidget);
      expect(find.text('BNF 10'), findsNothing);
      await show(
        tester,
        ProductDetailScreen(productId: cetal.id, settings: settings),
        dark: true,
      );
      expect(
        find.text(
          "Ingredient-level dosing (US FDA / NIH). Calculate units strictly according to this product's exact strength and route.",
        ),
        findsOneWidget,
      );
      expect(find.textContaining('4,000 mg (4 g)'), findsWidgets);
      expect(find.textContaining('10 tablets'), findsNothing);
      expect(find.textContaining('2 tablets'), findsNothing);
      expect(find.text('Adults & 12+'), findsOneWidget);
      expect(find.text('Pediatric Dose'), findsNothing);
      await tap(tester, find.textContaining('Equivalents ('));
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Egypt (EG)'))
            .selected,
        isTrue,
      );
      expect(find.text('Most Common'), findsOneWidget);
      expect(find.text('Lowest Price'), findsOneWidget);
      expect(
        tester
            .widgetList<ProductCard>(find.byType(ProductCard))
            .every((c) => c.product.isEgypt),
        isTrue,
      );
      await tap(tester, find.text('Lowest Price'));
      final prices = tester
          .widgetList<ProductCard>(find.byType(ProductCard))
          .map((c) => c.product.priceEgp ?? double.infinity)
          .toList();
      expect(prices, orderedEquals([...prices]..sort()));
      await tap(tester, find.widgetWithText(ChoiceChip, 'UK'));
      expect(find.text('Lowest Price'), findsNothing);
      expect(
        tester
            .widgetList<ProductCard>(find.byType(ProductCard))
            .every((c) => c.product.market == 'UK'),
        isTrue,
      );
      await tap(tester, find.textContaining('Alternatives ('));
      expect(
        find.text(
          'Therapeutic alternatives share a drug class, not identical safety profiles. Verify age limits, contraindications, and interactions before switching.',
        ),
        findsOneWidget,
      );
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Egypt (EG)'))
            .selected,
        isTrue,
      );
    },
  );

  testWidgets(
    'Domperidone displays the stored PubChem attribution and content',
    (tester) async {
      await loadSettings();
      final item = (await db.searchIngredients('domperidone')).first;
      await show(
        tester,
        IngredientDetailScreen(ingredientId: item.id, settings: settings),
        dark: true,
      );
      final notes = tester
          .widget<MonographView>(find.byType(MonographView))
          .monograph;
      expect(find.textContaining('PubChem / NIH'), findsOneWidget);
      expect(find.text(notes.summary!.trim()), findsOneWidget);
      expect(find.text('Dosage & Administration'), findsNothing);
      expect(find.textContaining('Last reviewed'), findsNothing);
    },
  );

  testWidgets('Cosmetics display available metadata without a monograph', (
    tester,
  ) async {
    await loadSettings();
    final product = (await db.searchProducts('AAPE RENEWAL FACE CREAM'))
        .singleWhere(
          (product) => product.tradeName == 'AAPE RENEWAL FACE CREAM 50 ML',
        );
    await show(
      tester,
      ProductDetailScreen(productId: product.id, settings: settings),
    );
    expect(find.byType(MonographUnavailableCard), findsOneWidget);
    expect(
      find.textContaining('No offline clinical monograph'),
      findsOneWidget,
    );
    expect(find.text('BNF Category'), findsOneWidget);
  });

  testWidgets(
    'Active ingredient chip opens both market lists and their products',
    (tester) async {
      await loadSettings();
      await show(
        tester,
        ProductDetailScreen(productId: productId, settings: settings),
      );
      await tap(tester, find.byType(ActionChip).first);
      expect(
        tester
            .widget<IngredientDetailScreen>(find.byType(IngredientDetailScreen))
            .ingredientId,
        ingredientId,
      );
      expect(find.byType(MonographView), findsOneWidget);
      expect(find.text('Egypt & UK'), findsOneWidget);
      expect(find.text('213 products'), findsOneWidget);
      for (final (label, market) in [
        ('Egypt (192)', 'EG'),
        ('UK (21)', 'UK'),
      ]) {
        await tap(tester, find.text(label));
        final card = find.byType(ProductCard).first;
        final product = tester.widget<ProductCard>(card).product;
        expect(product.market, market);
        await tap(tester, card);
        expect(
          tester
              .widget<ProductDetailScreen>(find.byType(ProductDetailScreen))
              .productId,
          product.id,
        );
        expect(settings.recents.first, product.id);
        await tester.pageBack();
        await tester.pumpAndSettle();
      }
    },
  );

  testWidgets(
    'Brand tabs search locally and switch between popularity and price',
    (tester) async {
      await loadSettings();
      await show(
        tester,
        IngredientDetailScreen(ingredientId: ingredientId, settings: settings),
        dark: true,
      );
      expect(find.byType(TextField), findsNothing);
      expect(find.text('Common'), findsOneWidget);
      await tap(tester, find.text('Egypt (192)'));
      final field = find.byType(TextField);
      final cards = find.byType(ProductCard);
      final popular = tester.widget<ProductCard>(cards.first).product;
      expect(popular.tradeName, startsWith('CONCOR AMLO'));
      expect(
        find.text('Search brand, strength, or dosage form...'),
        findsOneWidget,
      );
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Most Common'))
            .selected,
        isTrue,
      );
      await tap(tester, find.text('Lowest Price'));
      expect(tester.widget<ProductCard>(cards.first).product.priceEgp, 6);
      await tap(tester, find.text('Most Common'));
      expect(tester.widget<ProductCard>(cards.first).product.id, popular.id);
      await tester.enterText(field, 'norvasc 5 mg');
      await tester.pump();
      expect(find.text('NORVASC 5MG 10 TAB.'), findsOneWidget);
      expect(find.text('NORVASC 10 MG 10 TAB.'), findsNothing);
      await tester.enterText(field, 'unmatchedbrand');
      await tester.pump();
      expect(find.text('No matching brands found.'), findsOneWidget);
      await tap(tester, find.byTooltip('Clear search'));
      expect(tester.widget<ProductCard>(cards.first).product.id, popular.id);
      await tap(tester, find.text('UK (21)'));
      expect(find.text('Lowest Price'), findsNothing);
      await tester.enterText(field, 'oral solution');
      await tester.pump();
      expect(cards, findsNWidgets(2));
      for (final card in tester.widgetList<ProductCard>(cards)) {
        expect(card.product.market, 'UK');
        expect(card.product.tradeName, contains('oral solution'));
      }
      await tap(tester, find.byTooltip('Clear search'));
      await tap(tester, find.text('Clinical Info'));
      expect(field, findsNothing);
      expect(find.byType(MonographView), findsOneWidget);
    },
  );

  testWidgets(
    'Dark monograph uses the graphite overview and amber warning palette',
    (tester) async {
      await loadSettings();
      await show(
        tester,
        IngredientDetailScreen(ingredientId: ingredientId, settings: settings),
        dark: true,
      );
      final notes = tester
          .widget<MonographView>(find.byType(MonographView))
          .monograph;
      await tap(tester, find.text('Expand all'));
      Card section(String title) => tester.widget<Card>(
        find.ancestor(of: find.text(title), matching: find.byType(Card)).first,
      );
      final overview = section('Clinical Overview');
      expect(overview.color, const Color(0xFF162C40));
      expect(
        (overview.shape as RoundedRectangleBorder).side.color,
        const Color(0xFF234B6E),
      );
      final warning = section('Serious Warnings & Precautions');
      expect(warning.color, const Color(0xFF2D2312));
      expect(
        (warning.shape as RoundedRectangleBorder).side.color,
        const Color(0xFF6B4E16),
      );
      expect(
        tester
            .widget<Text>(find.text('Serious Warnings & Precautions'))
            .style!
            .color,
        const Color(0xFFFCD34D),
      );
      expect(
        tester
            .widget<Text>(find.text(firstPoint(notes.seriousSideEffects!)))
            .style!
            .color,
        const Color(0xFFFDE68A),
      );
    },
  );

  testWidgets(
    'Pediatric Caution badge uses amber caution fill inside Dosage',
    (tester) async {
      final notes = ClinicalMonograph.fromMap({
        'ingredient_id': -99,
        'ingredient_name': 'CautionTest',
        'how_to_take': 'Do not use in children under 12 years.',
      });
      await show(
        tester,
        Scaffold(body: SingleChildScrollView(child: MonographView(monograph: notes))),
      );
      final tag = find.text('Pediatric Caution');
      expect(tag, findsOneWidget);
      expect(find.text('Pediatric Dose'), findsNothing);
      final box = tester.widget<DecoratedBox>(
        find.ancestor(of: tag, matching: find.byType(DecoratedBox)).first,
      );
      expect((box.decoration as BoxDecoration).color, const Color(0xFFFEF3C7));
    },
  );

  testWidgets('Combination selector switches the clinical record', (
    tester,
  ) async {
    await loadSettings();
    await show(
      tester,
      ProductDetailScreen(productId: 29734, settings: settings),
      dark: true,
    );
    final selector = find.byType(ChoiceChip);
    expect(selector, findsNWidgets(2));
    expect(
      find.text(
        'Combination product — review dosing, contraindications, and interactions for all active ingredients.',
      ),
      findsOneWidget,
    );
    expect(find.textContaining('Showing monograph for: '), findsOneWidget);
    final notes = find.byType(MonographView);
    final first = tester.widget<MonographView>(notes).monograph.ingredientId;
    await tap(tester, selector.last);
    expect(
      tester.widget<MonographView>(notes).monograph.ingredientId,
      isNot(first),
    );
  });

  testWidgets(
    'MonographView renders CETAL dosage item 1 directly and strips malformed stub lines',
    (tester) async {
      await loadSettings();
      final cetal = (await db.searchProducts('CETAL 500 MG')).singleWhere(
        (p) => p.tradeName == 'CETAL 500 MG 20 TABS.',
      );
      final detail = (await db.getProductDetail(cetal.id))!;
      final notes = detail.monographs.single;
      await show(
        tester,
        Scaffold(
          body: SingleChildScrollView(
            child: MonographView(monograph: notes, showProductDosingNote: true),
          ),
        ),
      );
      final dosingCard = find
          .ancestor(
            of: find.text('Dosage & Administration'),
            matching: find.byType(Card),
          )
          .first;
      expect(
        find.descendant(
          of: dosingCard,
          matching: find.textContaining(
            'Adults and adolescents 12 years and older:',
          ),
        ),
        findsOneWidget,
      );
      expect(
        find.descendant(of: dosingCard, matching: find.text('1.')),
        findsNothing,
      );
      expect(
        find.descendant(of: dosingCard, matching: find.text('2.')),
        findsNothing,
      );
      expect(
        find.descendant(of: dosingCard, matching: find.text('3.')),
        findsNothing,
      );

      final malformed = ClinicalMonograph.fromMap({
        'ingredient_id': -101,
        'ingredient_name': 'StubTest',
        'summary': '1) Plain overview prose.',
        'how_to_take': '1. 1.\n2. 2.\n3.\n-\n4. 1. Take 5 mg once daily.',
      });
      await show(
        tester,
        Scaffold(
          body: SingleChildScrollView(
            child: MonographView(monograph: malformed),
          ),
        ),
      );
      expect(find.text('Plain overview prose.'), findsOneWidget);
      expect(find.text('Take 5 mg once daily.'), findsOneWidget);
      expect(find.text('1.'), findsNothing);
      expect(find.text('2.'), findsNothing);
      expect(find.text('1. Take 5 mg once daily.'), findsNothing);
    },
  );
}
