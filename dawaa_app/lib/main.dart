import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'data/database_service.dart';
import 'screens/app_shell.dart';
import 'screens/onboarding_screen.dart';
import 'screens/splash_screen.dart';
import 'state/app_settings.dart';
import 'theme/dawaa_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  LicenseRegistry.addLicense(() async* {
    final license = await rootBundle.loadString('assets/fonts/OFL.txt');
    yield LicenseEntryWithLineBreaks(['Readex Pro'], license);
  });
  runApp(DawaaApp(settings: await AppSettings.load()));
}

class DawaaApp extends StatefulWidget {
  const DawaaApp({
    super.key,
    required this.settings,
    this.minSplashDuration = const Duration(milliseconds: 950),
  });
  final Duration minSplashDuration;

  final AppSettings settings;

  @override
  State<DawaaApp> createState() => _DawaaAppState();
}

class _DawaaAppState extends State<DawaaApp> {
  final _light = DawaaTheme.light();
  final _dark = DawaaTheme.dark();
  bool _entered = false;
  bool _ready = false;
  bool _failed = false;
  bool _extracting = false;
  int _attempt = 0;
  late ThemeMode _mode;
  late double _scale;

  @override
  void initState() {
    super.initState();
    _mode = widget.settings.themeMode;
    _scale = widget.settings.textScale;
    widget.settings.addListener(_refresh);
    _start();
  }

  @override
  void didUpdateWidget(DawaaApp oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.settings != widget.settings) {
      oldWidget.settings.removeListener(_refresh);
      widget.settings.addListener(_refresh);
      _mode = widget.settings.themeMode;
      _scale = widget.settings.textScale;
    }
  }

  Future<void> _start() async {
    final attempt = ++_attempt;
    if (_failed) {
      setState(() {
        _failed = false;
        _extracting = false;
      });
    }
    try {
      await Future.wait([
        Future<void>.delayed(widget.minSplashDuration),
        DatabaseService.instance.init(
          onExtracting: () {
            if (mounted && _attempt == attempt) {
              setState(() => _extracting = true);
            }
          },
        ),
      ]);
      if (mounted && _attempt == attempt) setState(() => _ready = true);
    } catch (_) {
      if (mounted && _attempt == attempt) setState(() => _failed = true);
    }
  }

  void _refresh() {
    final settings = widget.settings;
    if (_mode == settings.themeMode && _scale == settings.textScale) return;
    setState(() {
      _mode = settings.themeMode;
      _scale = settings.textScale;
    });
  }

  @override
  void dispose() {
    widget.settings.removeListener(_refresh);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final settings = widget.settings;
    return MaterialApp(
      title: 'Dawaa',
      debugShowCheckedModeBanner: false,
      locale: const Locale('en'),
      theme: _light,
      darkTheme: _dark,
      themeMode: _mode,
      themeAnimationDuration: Duration.zero,
      scrollBehavior: const DawaaScrollBehavior(),
      builder: (context, child) => MediaQuery.withClampedTextScaling(
        minScaleFactor: _scale,
        maxScaleFactor: _scale,
        child: child!,
      ),
      home: _entered
          ? AppShell(settings: settings)
          : AnimatedSwitcher(
              duration: const Duration(milliseconds: 220),
              switchInCurve: Curves.easeOut,
              switchOutCurve: Curves.easeIn,
              child: _ready
                  ? OnboardingScreen(
                      settings: settings,
                      onComplete: () => setState(() => _entered = true),
                    )
                  : SplashScreen(
                      extracting: _extracting,
                      onRetry: _failed ? _start : null,
                    ),
            ),
    );
  }
}
