import 'package:dawaa_app/data/database_service.dart';
import 'package:dawaa_app/main.dart';
import 'package:dawaa_app/data/dosage_form.dart';
import 'package:dawaa_app/widgets/ingredient_card.dart';
import 'package:dawaa_app/screens/categories_screen.dart';
import 'package:dawaa_app/screens/ingredient_detail_screen.dart';
import 'package:dawaa_app/screens/paragraph_drugs_screen.dart';
import 'package:dawaa_app/screens/product_detail_screen.dart';
import 'package:dawaa_app/state/app_settings.dart';
import 'package:dawaa_app/theme/dawaa_theme.dart';
import 'package:dawaa_app/screens/specialty_detail_screen.dart';
import 'package:dawaa_app/widgets/product_card.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final db = DatabaseService.instance;
  setUpAll(() async {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfiNoIsolate;
    await db.initWithPath(
      '/home/mohameds/dawaa/data_pipeline/output/dawaa_en.db',
    );
  });
  tearDownAll(db.close);

  Future<AppSettings> settings({String market = 'ALL'}) async {
    SharedPreferences.setMockInitialValues({
      'hasSeenOnboarding': true,
      'defaultMarket': market,
    });
    final value = await AppSettings.load();
    addTearDown(value.dispose);
    return value;
  }

  Future<void> tap(WidgetTester tester, String text) async {
    final target = find.text(text).first;
    await tester.ensureVisible(target);
    await tester.pumpAndSettle();
    await tester.tap(target);
    await tester.pumpAndSettle();
  }

  Future<void> filter(WidgetTester tester, String value) async {
    await tester.enterText(find.byType(TextField), value);
    await tester.pumpAndSettle();
  }

  testWidgets('All clinical chapters precede the separate OTC group', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      DawaaApp(minSplashDuration: Duration.zero, settings: await settings()),
    );
    await tester.pumpAndSettle();
    await tap(tester, 'Get Started');
    await tester.tap(find.widgetWithText(TextButton, 'All').last);
    await tester.pumpAndSettle();
    expect(find.byType(CategoriesScreen), findsOneWidget);
    expect(find.text('Medical Specialties'), findsOneWidget);
    final chapters = await db.getChapters();
    for (final chapter in chapters) {
      await tester.scrollUntilVisible(
        find.text(chapter.name),
        220,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.pumpAndSettle();
      expect(find.text(chapter.name), findsOneWidget);
    }
    expect(find.text('OTC & Pharmacy'), findsOneWidget);
    await tap(tester, 'OTC & Skin/Hair Care');
    expect(find.byType(SpecialtyDetailScreen), findsOneWidget);
    expect(find.text('UK'), findsNothing);
  });

  testWidgets(
    'Home specialty opens generics first and switches markets, subgroups and brands',
    (tester) async {
      await tester.pumpWidget(
        DawaaApp(
          minSplashDuration: Duration.zero,
          settings: await settings(market: 'UK'),
        ),
      );
      await tester.pumpAndSettle();
      await tap(tester, 'Get Started');
      await tap(tester, 'Infections');
      expect(find.byType(SpecialtyDetailScreen), findsOneWidget);
      expect(find.text('Ciprofloxacin'), findsOneWidget);
      expect(find.text('81 EG brands'), findsOneWidget);
      expect(find.textContaining('Top EG brands: CIPROFAR'), findsOneWidget);
      await tap(tester, 'Antibiotics');
      await filter(tester, 'Augmentin');
      expect(find.text('Amoxicillin'), findsOneWidget);
      await tap(tester, 'Amoxicillin');
      expect(find.byType(IngredientDetailScreen), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
      await filter(tester, '');
      await tap(tester, 'Brands');
      await tap(tester, 'UK');
      final first = find.byType(ProductCard).first;
      expect(tester.widget<ProductCard>(first).product.market, 'UK');
      await tap(tester, 'EG');
      expect(tester.widget<ProductCard>(first).product.market, 'EG');
      await tester.tap(first);
      await tester.pumpAndSettle();
      expect(find.byType(ProductDetailScreen), findsOneWidget);
    },
  );

  testWidgets(
    'Specialty forms narrow both modes and reset on unavailable subgroups',
    (tester) async {
      final chapter = (await db.getChapters()).first;
      final preferences = await settings();
      await tester.pumpWidget(
        MaterialApp(
          theme: DawaaTheme.dark(),
          home: SpecialtyDetailScreen(chapter: chapter, settings: preferences),
        ),
      );
      await tester.pumpAndSettle();
      await tap(tester, 'Injections');
      final first = tester.widget<IngredientCard>(
        find.byType(IngredientCard).first,
      );
      final expected = await db.getIngredientsByChapter(
        chapter.code,
        dosageForm: DosageFormFilter.injections,
      );
      expect(first.ingredient.id, expected.first.id);
      await tap(tester, 'Brands');
      for (final form in [
        DosageFormFilter.injections,
        DosageFormFilter.tabletsCapsules,
        DosageFormFilter.drops,
        DosageFormFilter.topical,
      ]) {
        await tap(tester, form.label);
        final products = tester.widgetList<ProductCard>(
          find.byType(ProductCard),
        );
        expect(products, isNotEmpty);
        for (final card in products) {
          expect(classifyProductDosageForm(card.product), contains(form));
        }
      }
      await tap(tester, 'Antiprotozoals & Antiparasitics');
      expect(find.text('Creams & Topical'), findsNothing);
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'All Forms'))
            .selected,
        isTrue,
      );
      await tap(tester, 'All');
      await tap(tester, 'Injections');
      await tap(tester, 'UK');
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Injections'))
            .selected,
        isTrue,
      );
      final uk = tester
          .widget<ProductCard>(find.byType(ProductCard).first)
          .product;
      expect(uk.market, 'UK');
      expect(
        classifyProductDosageForm(uk),
        contains(DosageFormFilter.injections),
      );
    },
  );

  testWidgets(
    'Unavailable forms reset across markets and compact search keeps the latest query',
    (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      addTearDown(tester.view.resetViewInsets);
      final chapter = (await db.getChapters()).first;
      final preferences = await settings();
      await tester.pumpWidget(
        MaterialApp(
          theme: DawaaTheme.light(),
          home: SpecialtyDetailScreen(chapter: chapter, settings: preferences),
        ),
      );
      await tester.pumpAndSettle();
      var clicks = 0;
      final messenger = tester.binding.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
        if (call.method == 'HapticFeedback.vibrate' &&
            call.arguments == 'HapticFeedbackType.selectionClick') {
          clicks++;
        }
        return null;
      });
      addTearDown(
        () => messenger.setMockMethodCallHandler(SystemChannels.platform, null),
      );
      await tap(tester, 'Antivirals');
      await tap(tester, 'Drops');
      await tap(tester, 'Brands');
      await tap(tester, 'UK');
      expect(clicks, 4);
      expect(find.text('Drops'), findsNothing);
      expect(
        tester
            .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'All Forms'))
            .selected,
        isTrue,
      );
      tester.view.viewInsets = const FakeViewPadding(bottom: 320);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'aciclovir');
      await tester.pump();
      await tester.enterText(find.byType(TextField), 'zzznomatch');
      await tester.pumpAndSettle();
      expect(find.text('No matches in this group'), findsOneWidget);
      expect(find.byType(ProductCard), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('Scrolling automatically loads the second brand page', (
    tester,
  ) async {
    final chapter = (await db.getChapters()).first;
    final preferences = await settings();
    await tester.pumpWidget(
      MaterialApp(
        theme: DawaaTheme.light(),
        home: SpecialtyDetailScreen(chapter: chapter, settings: preferences),
      ),
    );
    await tester.pumpAndSettle();
    await tap(tester, 'Brands');
    final second = (await db.getProductsByChapter(
      chapter.code,
      offset: 60,
    )).first;
    final list = find.byWidgetPredicate(
      (widget) => widget is ListView && widget.scrollDirection == Axis.vertical,
    );
    final scroll = tester.widget<ListView>(list).controller!;
    expect(
      tester.widget<ListView>(list).childrenDelegate.estimatedChildCount,
      121,
    );
    for (var attempt = 0; attempt < 6; attempt++) {
      scroll.jumpTo(scroll.position.maxScrollExtent);
      await tester.pumpAndSettle();
      if (tester.widget<ListView>(list).childrenDelegate.estimatedChildCount! >
          121) {
        break;
      }
    }
    expect(
      tester.widget<ListView>(list).childrenDelegate.estimatedChildCount,
      241,
    );
    final card = find.byWidgetPredicate(
      (w) => w is ProductCard && w.product.id == second.id,
    );
    await tester.scrollUntilVisible(
      card,
      -300,
      scrollable: find
          .descendant(of: list, matching: find.byType(Scrollable))
          .first,
    );
    expect(card, findsOneWidget);
  });

  for (final otc in [true, false]) {
    testWidgets(
      'Direct entry with a UK preference in ${otc ? "an EG-only" : "a mixed"} group',
      (tester) async {
        final preferences = await settings(market: 'UK');
        await tester.pumpWidget(
          MaterialApp(
            theme: DawaaTheme.dark(),
            scrollBehavior: const DawaaScrollBehavior(),
            home: ParagraphDrugsScreen(
              settings: preferences,
              paragraphCode: otc ? '160103' : '010101',
              paragraphName: otc
                  ? 'Skin Care & Cleansers'
                  : 'Antacids and simeticone',
            ),
          ),
        );
        await tester.pumpAndSettle();
        final selected = tester
            .widgetList<ChoiceChip>(find.byType(ChoiceChip))
            .singleWhere((chip) => chip.selected);
        expect((selected.label as Text).data, otc ? 'All' : 'UK');
        expect(
          find.text(otc ? '1180 products' : '161 products'),
          findsOneWidget,
        );
        if (otc) {
          await tap(tester, 'UK');
          expect(find.text('No matching products found'), findsOneWidget);
        }
        await tap(tester, 'All');
        await filter(tester, 'zzznothing');
        expect(find.text('No matching products found'), findsOneWidget);
      },
    );
  }
}
