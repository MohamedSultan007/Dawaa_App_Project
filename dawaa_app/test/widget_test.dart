import 'dart:ui' as ui;

import 'package:dawaa_app/data/database_service.dart';
import 'package:dawaa_app/main.dart';
import 'package:dawaa_app/screens/splash_screen.dart';
import 'package:dawaa_app/screens/app_shell.dart';
import 'package:dawaa_app/screens/onboarding_screen.dart';
import 'package:dawaa_app/screens/search_screen.dart';
import 'package:dawaa_app/widgets/dawaa_pressable.dart';
import 'package:dawaa_app/widgets/market_badge.dart';
import 'package:dawaa_app/widgets/product_card.dart';
import 'package:dawaa_app/widgets/ingredient_card.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';
import 'package:dawaa_app/state/app_settings.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUpAll(() async {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfiNoIsolate;
    await DatabaseService.instance.initWithPath(
      '/home/mohameds/dawaa/data_pipeline/output/dawaa_en.db',
    );
  });
  tearDownAll(DatabaseService.instance.close);

  Future<AppSettings> launch(
    WidgetTester tester, {
    Map<String, Object> values = const {},
    bool onboarded = true,
  }) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    SharedPreferences.setMockInitialValues({
      'hasSeenOnboarding': onboarded,
      ...values,
    });
    final settings = await AppSettings.load();
    addTearDown(settings.dispose);
    await tester.pumpWidget(
      DawaaApp(minSplashDuration: Duration.zero, settings: settings),
    );
    await tester.pumpAndSettle();
    expect(find.byType(OnboardingScreen), findsOneWidget);
    if (onboarded) {
      await tester.ensureVisible(find.text('Get Started'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Get Started'));
    }
    await tester.pumpAndSettle();
    return settings;
  }

  testWidgets(
    'Cold launch spins for 950 ms then fades into welcome over 220 ms',
    (tester) async {
      SharedPreferences.setMockInitialValues({'hasSeenOnboarding': true});
      final settings = await AppSettings.load();
      addTearDown(settings.dispose);
      await tester.pumpWidget(DawaaApp(settings: settings));
      expect(find.byType(SplashScreen), findsOneWidget);
      expect(
        tester.widget<Scaffold>(find.byType(Scaffold)).backgroundColor,
        const Color(0xFF20B5F3),
      );
      expect(find.text('Loading clinical reference...'), findsOneWidget);
      final spinner = tester.widget<CircularProgressIndicator>(
        find.byType(CircularProgressIndicator),
      );
      expect(spinner.strokeWidth, 3);
      expect(spinner.strokeCap, StrokeCap.round);
      expect(spinner.value, isNull);
      final image = tester.widget<Image>(find.byType(Image));
      expect(
        image.image,
        const AssetImage('assets/images/splash_logo_transparent.png'),
      );
      expect(
        find.ancestor(
          of: find.byType(Image),
          matching: find.byWidgetPredicate(
            (w) =>
                w is DecoratedBox &&
                w.decoration is BoxDecoration &&
                (((w.decoration as BoxDecoration).border != null) ||
                    ((w.decoration as BoxDecoration).boxShadow?.isNotEmpty ??
                        false)),
          ),
        ),
        findsNothing,
      );
      await tester.pump(const Duration(milliseconds: 949));
      expect(find.byType(OnboardingScreen), findsNothing);
      await tester.pump(const Duration(milliseconds: 1));
      await tester.pump(const Duration(milliseconds: 110));
      final fade = tester.widget<FadeTransition>(
        find
            .ancestor(
              of: find.byType(OnboardingScreen),
              matching: find.byType(FadeTransition),
            )
            .first,
      );
      expect(fade.opacity.value, inExclusiveRange(0, 1));
      await tester.pump(const Duration(milliseconds: 110));
      await tester.pump();
      expect(find.byType(SplashScreen), findsNothing);
      expect(find.byType(OnboardingScreen), findsOneWidget);
    },
  );

  testWidgets('Extraction and retry have distinct splash states', (
    tester,
  ) async {
    var retried = false;
    await tester.pumpWidget(
      const MaterialApp(home: SplashScreen(extracting: true)),
    );
    expect(find.text('Preparing offline database...'), findsOneWidget);
    await tester.pumpWidget(
      MaterialApp(home: SplashScreen(onRetry: () => retried = true)),
    );
    await tester.tap(find.text('Retry'));
    expect(retried, isTrue);
    expect(find.byType(CircularProgressIndicator), findsNothing);
  });

  test(
    'Search history keeps eight unique trimmed entries across reloads',
    () async {
      SharedPreferences.setMockInitialValues({});
      final settings = await AppSettings.load();
      addTearDown(settings.dispose);
      await Future.wait([
        for (var i = 1; i <= 10; i++) settings.recordSearch('drug $i'),
      ]);
      await settings.recordSearch('   Drug    5  ');
      await settings.recordSearch(' ');
      final restored = await AppSettings.load();
      addTearDown(restored.dispose);
      expect(restored.recentSearches, [
        'Drug 5',
        'drug 10',
        'drug 9',
        'drug 8',
        'drug 7',
        'drug 6',
        'drug 4',
        'drug 3',
      ]);
    },
  );

  test(
    'Recent searches deduplicate case-insensitively on load and on recordSearch',
    () async {
      SharedPreferences.setMockInitialValues({
        'recentSearches': [
          'Panadol Cold & Flu',
          'panadol   cold & flu',
          '  ASPIRIN ',
          'aspirin',
          '   ',
          'PANADOL COLD & FLU',
        ],
      });
      final settings = await AppSettings.load();
      addTearDown(settings.dispose);
      expect(settings.recentSearches, ['Panadol Cold & Flu', 'ASPIRIN']);

      await settings.recordSearch('panadol cold & flu');
      expect(settings.recentSearches, ['panadol cold & flu', 'ASPIRIN']);
      await settings.recordSearch('Panadol Cold & Flu');
      expect(settings.recentSearches, ['Panadol Cold & Flu', 'ASPIRIN']);
      expect(
        (await SharedPreferences.getInstance()).getStringList('recentSearches'),
        ['Panadol Cold & Flu', 'ASPIRIN'],
      );
    },
  );

  testWidgets(
    'Submitted and opened searches can be replayed and cleared independently',
    (tester) async {
      final settings = await launch(tester);
      final field = find.byType(TextField);
      await tester.enterText(field, 'norvasc');
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pumpAndSettle();
      expect(settings.recentSearches, ['norvasc']);
      expect(find.text('Recent Searches'), findsNothing);
      await tester.enterText(field, 'augmentin');
      await tester.pump(const Duration(milliseconds: 200));
      await tester.pumpAndSettle();
      expect(settings.recentSearches, ['norvasc']);
      await tester.tap(find.byType(ProductCard).first);
      await tester.pumpAndSettle();
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(settings.recentSearches, ['augmentin', 'norvasc']);
      await tester.tap(find.byTooltip('Clear search'));
      await tester.pumpAndSettle();
      expect(find.text('Recent Searches'), findsOneWidget);
      await tester.tap(find.text('norvasc'));
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(field).controller!.text, 'norvasc');
      expect(find.byType(ProductCard), findsWidgets);
      await tester.tap(find.byTooltip('Clear search'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Clear recent searches'));
      await tester.pumpAndSettle();
      expect(find.text('Recent Searches'), findsNothing);
      expect(settings.recents, isNotEmpty);
      expect(
        (await SharedPreferences.getInstance()).getStringList('recentSearches'),
        isEmpty,
      );
    },
  );

  testWidgets(
    'Leaving search cancels a pending debounce and detaches settings',
    (tester) async {
      final settings = await launch(tester);
      await tester.enterText(find.byType(TextField), 'amoxicillin');
      await tester.pump(const Duration(milliseconds: 50));
      await tester.pumpWidget(const SizedBox.shrink());
      await settings.setDefaultMarket('UK');
      await settings.setThemeMode(ThemeMode.dark);
      await tester.pump(const Duration(milliseconds: 250));
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('Home header uses updated alternatives wording', (tester) async {
    await launch(tester);
    expect(
      find.text(
        'Your fast clinical guide to active ingredients, brands, and alternatives.',
      ),
      findsOneWidget,
    );
    expect(find.textContaining(RegExp(r'safe\s+alt', caseSensitive: false)), findsNothing);
  });

  testWidgets(
    'Live autocomplete renders clean single-line deduplicated names and saves full selection',
    (tester) async {
      final settings = await launch(tester);
      final field = find.byType(TextField);
      await tester.enterText(field, 'pan');
      await tester.pump(const Duration(milliseconds: 140));
      await tester.pumpAndSettle();

      final insertButtons = find.byTooltip('Insert suggestion');
      expect(insertButtons, findsNWidgets(6));
      expect(settings.recentSearches, isEmpty);

      final dropdown = find
          .ancestor(
            of: insertButtons.first,
            matching: find.byType(TextFieldTapRegion),
          )
          .first;
      expect(
        find.descendant(of: dropdown, matching: find.byType(MarketBadge)),
        findsNothing,
      );
      // Single-line only: each suggestion row holds exactly 1 Text widget.
      expect(
        find.descendant(of: dropdown, matching: find.byType(Text)),
        findsNWidgets(6),
      );
      expect(
        find.descendant(of: dropdown, matching: find.text('Panadol Extra')),
        findsOneWidget,
      );

      // Tapping insert-arrow fills text without saving a partial search.
      await tester.tap(insertButtons.first);
      await tester.pumpAndSettle();
      final inserted = tester.widget<TextField>(field).controller!.text;
      expect(inserted.toLowerCase(), startsWith('pan'));
      expect(settings.recentSearches, isEmpty);

      // Switch to Ingredients mode and select Paracetamol from suggestions.
      await tester.enterText(field, 'parac');
      await tester.pump(const Duration(milliseconds: 140));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Ingredients'));
      await tester.pumpAndSettle();
      final paracetamolOption = find.byTooltip('Insert suggestion').first;
      expect(paracetamolOption, findsOneWidget);
      final suggestionRow = find
          .ancestor(of: paracetamolOption, matching: find.byType(InkWell))
          .first;
      await tester.tap(suggestionRow);
      await tester.pumpAndSettle();

      expect(tester.widget<TextField>(field).controller!.text, 'Paracetamol');
      expect(settings.recentSearches, ['Paracetamol']);
      expect(find.byTooltip('Insert suggestion'), findsNothing);

      // Clearing dismisses any suggestions cleanly and reveals Recent Searches.
      await tester.enterText(field, 'amlo');
      await tester.pump(const Duration(milliseconds: 140));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Insert suggestion'), findsWidgets);
      await tester.tap(find.byTooltip('Clear search'));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Insert suggestion'), findsNothing);
      expect(find.text('Recent Searches'), findsOneWidget);
    },
  );

  testWidgets(
    'Default theme is Light Mode even under dark platform brightness and toggling persists Dark Mode',
    (tester) async {
      tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
      addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
      final settings = await launch(tester);
      expect(settings.themeMode, ThemeMode.light);
      final context = tester.element(find.byType(SearchScreen));
      expect(Theme.of(context).brightness, Brightness.light);
      await tester.tap(find.byTooltip('Switch to dark mode'));
      await tester.pumpAndSettle();
      expect(settings.themeMode, ThemeMode.dark);
      expect(Theme.of(context).brightness, Brightness.dark);
      expect(
        (await SharedPreferences.getInstance()).getString('themeMode'),
        'dark',
      );
    },
  );

  testWidgets('The shell applies saved display settings', (tester) async {
    await launch(tester, values: {'themeMode': 'dark', 'textScale': 1.3});
    final context = tester.element(find.byType(SearchScreen));
    expect(Theme.of(context).brightness, Brightness.dark);
    expect(MediaQuery.textScalerOf(context).scale(20), closeTo(26, 0.001));
    expect(find.text('Offline Clinical Formulary'), findsNothing);
    await tester.tap(find.byTooltip('Switch to light mode'));
    await tester.pumpAndSettle();
    expect(Theme.of(context).brightness, Brightness.light);
    await tester.tap(find.byTooltip('Switch to dark mode'));
    await tester.pumpAndSettle();
    expect(Theme.of(context).brightness, Brightness.dark);
  });

  testWidgets('First launch shows the doctor and persists Get Started', (
    tester,
  ) async {
    final settings = await launch(tester, onboarded: false);
    expect(find.byType(OnboardingScreen), findsOneWidget);
    expect(find.text('Clinical Reference, Simplified'), findsOneWidget);
    expect(
      tester.widgetList<Image>(find.byType(Image)).map((i) => i.image),
      contains(const AssetImage('assets/images/doctor_hero.jpg')),
    );
    await tester.ensureVisible(find.text('Get Started'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Get Started'));
    await tester.pumpAndSettle();
    expect(settings.hasSeenOnboarding, isTrue);
    expect(
      (await SharedPreferences.getInstance()).getBool('hasSeenOnboarding'),
      isTrue,
    );
    expect(find.byType(AppShell), findsOneWidget);
    expect(find.byType(OnboardingScreen), findsNothing);
  });

  testWidgets(
    'Specialty tiles release their press feedback when a gesture is cancelled',
    (tester) async {
      await launch(tester);
      final tile = find.ancestor(
        of: find.text('Cardiology'),
        matching: find.byType(DawaaPressable),
      );
      final scale = find.descendant(
        of: tile,
        matching: find.byType(AnimatedScale),
      );
      final gesture = await tester.startGesture(tester.getCenter(tile));
      await tester.pump();
      final animation = tester.widget<AnimatedScale>(scale);
      expect(animation.scale, .98);
      expect(animation.duration, const Duration(milliseconds: 90));
      await gesture.cancel();
      await tester.pumpAndSettle();
      expect(tester.widget<AnimatedScale>(scale).scale, 1);
      expect(find.byType(SearchScreen), findsOneWidget);
    },
  );

  testWidgets('Tabs keep the query and search scroll position', (tester) async {
    await launch(tester);
    await tester.enterText(find.byType(TextField), 'amlodipine');
    await tester.pump(const Duration(milliseconds: 200));
    await tester.pumpAndSettle();
    expect(find.byType(ProductCard), findsWidgets);
    await tester.drag(find.byType(CustomScrollView), const Offset(0, -420));
    await tester.pumpAndSettle();
    final controller = tester
        .widget<CustomScrollView>(find.byType(CustomScrollView))
        .controller!;
    final offset = controller.offset;
    expect(offset, greaterThan(0));
    await tester.tap(find.text('Categories'));
    await tester.pumpAndSettle();
    expect(find.text('Medical Specialties'), findsOneWidget);
    await tester.tap(find.text('Settings'));
    await tester.pumpAndSettle();
    expect(find.text('Preferences, offline data & sources'), findsOneWidget);
    await tester.tap(find.text('Search'));
    await tester.pumpAndSettle();
    expect(find.text('amlodipine'), findsOneWidget);
    expect(controller.offset, offset);
  });

  testWidgets('Quick lookup, filtering, ingredient selection and clearing', (
    tester,
  ) async {
    final settings = await launch(tester);
    for (final label in [
      'Products',
      'Ingredients',
      'All',
      'Egypt (EG)',
      'UK',
      'Quick Clinical Lookups',
      'Amlodipine',
      'Metformin',
    ]) {
      expect(find.text(label), findsWidgets);
    }
    await tester.ensureVisible(find.text('Amlodipine'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Amlodipine'));
    await tester.pumpAndSettle();
    expect(find.text('50 results'), findsOneWidget);
    await settings.setDefaultMarket('EG');
    await tester.pumpAndSettle();
    expect(
      tester.widget<ProductCard>(find.byType(ProductCard).first).product.market,
      'EG',
    );
    await tester.tap(find.text('UK').first);
    await tester.pumpAndSettle();
    await settings.setDefaultMarket('ALL');
    await tester.pumpAndSettle();
    expect(
      tester.widget<ProductCard>(find.byType(ProductCard).first).product.market,
      'UK',
    );
    await tester.tap(find.text('Ingredients'));
    await tester.pumpAndSettle();
    expect(find.text('Egypt (EG)'), findsNothing);
    expect(find.byType(IngredientCard), findsWidgets);
    await tester.tap(find.byType(IngredientCard).first);
    await tester.pumpAndSettle();
    expect(find.text('Active ingredient'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Clear search'));
    await tester.pumpAndSettle();
    expect(find.text('Clinical Specialties'), findsOneWidget);
  });

  testWidgets('Typing debounces the latest input and shows the empty state', (
    tester,
  ) async {
    await launch(tester);
    await tester.enterText(find.byType(TextField), 'amoxicillin');
    await tester.pump(const Duration(milliseconds: 150));
    await tester.enterText(find.byType(TextField), 'zzzznonexistent');
    await tester.pump(const Duration(milliseconds: 179));
    expect(find.byType(ProductCard), findsNothing);
    expect(find.text('No matching medicines found'), findsNothing);
    await tester.pump(const Duration(milliseconds: 1));
    await tester.pumpAndSettle();
    expect(find.text('No matching medicines found'), findsOneWidget);
  });

  testWidgets(
    'Bookmarked product opens its header and history can be cleared',
    (tester) async {
      final settings = await launch(
        tester,
        values: {
          'bookmarks': <String>['3084'],
        },
      );
      await tester.scrollUntilVisible(
        find.byType(ProductCard),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.pumpAndSettle();
      expect(find.text('Bookmarked'), findsOneWidget);
      await tester.tap(find.byType(ProductCard).first);
      await tester.pumpAndSettle();
      expect(find.text('Amlodipine 10mg tablets'), findsOneWidget);
      expect(settings.recents, [3084]);
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Clear'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Clear'));
      await tester.pumpAndSettle();
      expect(settings.recents, isEmpty);
      expect(find.text('Recently Viewed'), findsNothing);
      expect(settings.bookmarks, [3084]);
    },
  );

  for (final asset in [
    'doctor_hero.jpg',
    'dawaa_logo.png',
    'splash_logo_transparent.png',
  ]) {
    test('Flutter decodes the bundled $asset image', () async {
      final data = await rootBundle.load('assets/images/$asset');
      final signature = asset.endsWith('.png')
          ? const [137, 80, 78, 71, 13, 10, 26, 10]
          : const [255, 216, 255];
      expect(
        data.buffer.asUint8List(data.offsetInBytes, signature.length),
        orderedEquals(signature),
      );
      final codec = await ui.instantiateImageCodec(
        data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes),
      );
      addTearDown(codec.dispose);
      final frame = await codec.getNextFrame();
      addTearDown(frame.image.dispose);
      expect(frame.image.width, greaterThan(0));
      expect(frame.image.height, greaterThan(0));
    });
  }
}
