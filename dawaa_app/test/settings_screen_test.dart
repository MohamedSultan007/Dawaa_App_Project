import 'package:dawaa_app/data/database_service.dart';
import 'package:dawaa_app/main.dart';
import 'package:dawaa_app/screens/settings_screen.dart';
import 'package:dawaa_app/state/app_settings.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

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

  Future<AppSettings> openSettings(
    WidgetTester tester, {
    Map<String, Object> preferences = const {},
    double height = 844,
  }) async {
    tester.view.physicalSize = Size(390, height);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    SharedPreferences.setMockInitialValues({
      'hasSeenOnboarding': true,
      ...preferences,
    });
    final settings = await AppSettings.load();
    addTearDown(settings.dispose);
    await tester.pumpWidget(
      DawaaApp(minSplashDuration: Duration.zero, settings: settings),
    );
    await tester.pumpAndSettle();
    expect(settings.defaultMarket, 'EG');
    await tester.ensureVisible(find.text('Get Started'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Get Started'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Settings'));
    await tester.pumpAndSettle();
    return settings;
  }

  Future<void> tapSetting(WidgetTester tester, String label) async {
    final target = find.text(label);
    final scrollable = find.descendant(
      of: find.byType(SettingsScreen),
      matching: find.byType(Scrollable),
    );
    await tester.scrollUntilVisible(target, 170, scrollable: scrollable);
    await tester.pumpAndSettle();
    await tester.ensureVisible(target);
    await tester.pumpAndSettle();
    await tester.tap(target);
    await tester.pumpAndSettle();
  }

  testWidgets(
    'Settings shows every section and the live English database counts',
    (tester) async {
      await openSettings(tester, height: 3000);
      for (final heading in [
        'Preferences, offline data & sources',
        'Appearance',
        'Clinical Reading',
        'Search Preferences',
        'History & Bookmarks',
        'Offline Database',
        'Clinical Disclaimer & Data Sources',
        '100% Offline Ready',
        'Total Medicines',
        'Egypt Market (EG)',
        'UK BNF Market (UK)',
        'Active Ingredients',
        'Clinical Monographs',
        'Therapeutic Chapters',
        '51,021',
        '25,070',
        '25,951',
        '7,787',
        '2,425',
        '16',
        'Dawaa v1.0.2 · Offline Clinical Reference',
      ]) {
        expect(find.text(heading), findsOneWidget);
      }
      expect(
        find.textContaining(
          'licensed healthcare professionals and medical or pharmacy students',
        ),
        findsOneWidget,
      );
      expect(
        find.textContaining(
          'Egyptian pharmaceutical catalog snapshot (Dec 2026)',
        ),
        findsOneWidget,
      );
      expect(
        find.textContaining(
          'NHSBSA Open Data Portal (Open Government Licence v3.0)',
        ),
        findsOneWidget,
      );
      expect(
        find.textContaining('PubChem / NIH (NCIt, LiverTox, LactMed)'),
        findsOneWidget,
      );
      expect(
        find.textContaining(
          'US FDA/NIH labels; indications, formulations, or dosing may differ from UK BNF or Egyptian Drug Authority (EDA) guidelines',
        ),
        findsOneWidget,
      );
      final visibleText = tester
          .widgetList<Text>(
            find.descendant(
              of: find.byType(SettingsScreen),
              matching: find.byType(Text),
            ),
          )
          .map((text) => text.data ?? text.textSpan?.toPlainText())
          .join(' ');
      expect(visibleText, isNot(matches(RegExp(r'[\u0600-\u06FF]'))));
    },
  );

  testWidgets('Preferences persist and update the theme, preview and search', (
    tester,
  ) async {
    final settings = await openSettings(tester);
    await tapSetting(tester, 'Dark');
    expect(settings.themeMode, ThemeMode.dark);
    final preview = find.textContaining('Amlodipine 5 mg');
    expect(Theme.of(tester.element(preview)).brightness, Brightness.dark);
    await tapSetting(tester, 'XL');
    expect(settings.textScale, 1.3);
    expect(
      tester.widget<Text>(preview).textScaler!.scale(20),
      closeTo(26, 0.001),
    );
    expect(
      MediaQuery.textScalerOf(tester.element(preview)).scale(20),
      closeTo(26, 0.001),
    );
    await tapSetting(tester, 'UK');
    expect(settings.defaultMarket, 'UK');
    await tapSetting(tester, 'Egypt (EG)');
    expect(settings.defaultMarket, 'EG');
    final preferences = await SharedPreferences.getInstance();
    expect(preferences.getString('themeMode'), 'dark');
    expect(preferences.getDouble('textScale'), 1.3);
    expect(preferences.getString('defaultMarket'), 'EG');
    await tester.tap(find.text('Search'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'amlodipine');
    await tester.pump(const Duration(milliseconds: 180));
    await tester.pumpAndSettle();
    expect(find.text('EG'), findsWidgets);
    expect(find.text('UK'), findsOneWidget); // Only the market filter.
  });

  testWidgets('History and bookmarks clear only after confirmation', (
    tester,
  ) async {
    final settings = await openSettings(
      tester,
      preferences: {
        'recents': <String>['3083', '3084'],
        'bookmarks': <String>['3084'],
      },
    );
    await tapSetting(tester, 'Clear Recently Viewed');
    expect(find.byType(AlertDialog), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(settings.recents, [3083, 3084]);
    await tapSetting(tester, 'Clear Recently Viewed');
    await tester.tap(find.text('Clear'));
    await tester.pumpAndSettle();
    expect(settings.recents, isEmpty);
    expect(settings.bookmarks, [3084]);
    await tapSetting(tester, 'Clear Bookmarks');
    expect(find.byType(AlertDialog), findsOneWidget);
    await tester.tap(find.text('Clear'));
    await tester.pumpAndSettle();
    expect(settings.bookmarks, isEmpty);
    expect(find.text('0 items'), findsNWidgets(2));
    final preferences = await SharedPreferences.getInstance();
    expect(preferences.getStringList('recents'), isEmpty);
    expect(preferences.getStringList('bookmarks'), isEmpty);
    final clearRows = tester
        .widgetList<ListTile>(find.byType(ListTile))
        .where((row) => (row.title as Text).data!.startsWith('Clear'));
    expect(clearRows.every((row) => row.onTap == null), isTrue);
  });

  testWidgets('Welcome replay returns to Settings when completed', (
    tester,
  ) async {
    final settings = await openSettings(tester);
    await tapSetting(tester, 'Replay Welcome Screen');
    expect(find.text('Clinical Reference, Simplified'), findsOneWidget);
    await tester.ensureVisible(find.text('Get Started'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Get Started'));
    await tester.pumpAndSettle();
    expect(find.byType(SettingsScreen), findsOneWidget);
    expect(settings.hasSeenOnboarding, isTrue);
  });
}
