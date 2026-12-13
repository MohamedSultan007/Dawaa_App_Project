import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

typedef DawaaBadgeColors = ({Color foreground, Color background});

@immutable
class DawaaColors {
  const DawaaColors._({
    required this.sky,
    required this.interactive,
    required this.highlight,
    required this.selected,
    required this.subtle,
    required this.cta,
    required this.onCta,
    required this.canvas,
    required this.softSurface,
    required this.card,
    required this.border,
    required this.text,
    required this.secondaryText,
    required this.egMarket,
    required this.ukMarket,
    required this.secondaryAccent,
    required this.skyBorder,
    required this.warningBorder,
    required this.warningBody,
    required this.warning,
  });

  static const ink = Color(0xFF030315);
  static const white = Color(0xFFFFFFFF);

  static const light = DawaaColors._(
    sky: Color(0xFF0EA5E9),
    interactive: Color(0xFF0284C7),
    highlight: Color(0xFF9ADCFB),
    selected: Color(0xFFE0F2FE),
    subtle: Color(0xFFF0F8FF),
    cta: ink,
    onCta: white,
    canvas: Color(0xFFF5F8FA),
    softSurface: Color(0xFFF2F4F7),
    card: white,
    border: Color(0xFFE3ECF3),
    text: ink,
    secondaryText: Color(0xFF5B6778),
    egMarket: (foreground: Color(0xFF0F766E), background: Color(0xFFCCFBF1)),
    ukMarket: (foreground: Color(0xFF0369A1), background: Color(0xFFE0F2FE)),
    secondaryAccent: Color(0xFF0369A1),
    skyBorder: Color(0xFFBCE7FD),
    warningBorder: Color(0xFFEBCB98),
    warningBody: Color(0xFF9A5B00),
    warning: (foreground: Color(0xFF9A5B00), background: Color(0xFFFFF4E5)),
  );

  static const dark = DawaaColors._(
    sky: Color(0xFF38BDF8),
    interactive: Color(0xFF38BDF8),
    highlight: Color(0xFF162C40),
    selected: Color(0xFF162C40),
    subtle: Color(0xFF162C40),
    cta: Color(0xFF38BDF8),
    onCta: ink,
    canvas: Color(0xFF11151C),
    softSurface: Color(0xFF222B38),
    card: Color(0xFF1A212B),
    border: Color(0xFF2B3646),
    text: Color(0xFFF8FAFC),
    secondaryText: Color(0xFFA3B1C6),
    egMarket: (foreground: Color(0xFF5EEAD4), background: Color(0xFF12332E)),
    ukMarket: (foreground: Color(0xFF7DD3FC), background: Color(0xFF152A42)),
    secondaryAccent: Color(0xFF7DD3FC),
    skyBorder: Color(0xFF234B6E),
    warningBorder: Color(0xFF6B4E16),
    warningBody: Color(0xFFFDE68A),
    warning: (foreground: Color(0xFFFCD34D), background: Color(0xFF2D2312)),
  );

  static DawaaColors of(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark ? dark : light;

  final Color sky;
  final Color interactive;
  final Color highlight;
  final Color selected;
  final Color subtle;
  final Color cta;
  final Color onCta;
  final Color canvas;
  final Color softSurface;
  final Color card;
  final Color border;
  final Color text;
  final Color secondaryText;
  final DawaaBadgeColors egMarket;
  final DawaaBadgeColors ukMarket;
  final Color secondaryAccent;
  final Color skyBorder;
  final Color warningBorder;
  final Color warningBody;
  final DawaaBadgeColors warning;
}

abstract final class DawaaSpacing {
  static const tiny = 4.0;
  static const small = 8.0;
  static const gap = 12.0;
  static const inset = 16.0;
  static const roomy = 20.0;
  static const section = 24.0;
}

abstract final class DawaaRadius {
  static const input = 16.0;
  static const card = 24.0;
  static const pill = StadiumBorder();
}

abstract final class DawaaTheme {
  static const _font = 'ReadexPro';

  static ThemeData light() => _build(Brightness.light, DawaaColors.light);
  static ThemeData dark() => _build(Brightness.dark, DawaaColors.dark);

  static ThemeData _build(Brightness brightness, DawaaColors colors) {
    final scheme =
        ColorScheme.fromSeed(
          seedColor: colors.sky,
          brightness: brightness,
        ).copyWith(
          primary: colors.sky,
          onPrimary: DawaaColors.ink,
          secondary: colors.secondaryAccent,
          secondaryContainer: colors.selected,
          onSecondaryContainer: colors.text,
          primaryContainer: colors.selected,
          onPrimaryContainer: colors.text,
          surface: colors.card,
          onSurface: colors.text,
          onSurfaceVariant: colors.secondaryText,
          surfaceTint: Colors.transparent,
          surfaceContainerLowest: colors.canvas,
          surfaceContainerLow: colors.card,
          surfaceContainer: colors.card,
          surfaceContainerHigh: colors.softSurface,
          surfaceContainerHighest: colors.softSurface,
          outline: colors.secondaryText,
          outlineVariant: colors.border,
        );
    final base = ThemeData(
      colorScheme: scheme,
      useMaterial3: true,
      fontFamily: _font,
    );
    final type = base.textTheme.apply(
      bodyColor: colors.text,
      displayColor: colors.text,
    );
    final textTheme = type.copyWith(
      displayLarge: type.displayLarge?.copyWith(fontWeight: FontWeight.w700),
      displayMedium: type.displayMedium?.copyWith(fontWeight: FontWeight.w700),
      displaySmall: type.displaySmall?.copyWith(fontWeight: FontWeight.w700),
      headlineLarge: type.headlineLarge?.copyWith(
        fontSize: 26,
        fontWeight: FontWeight.w700,
        height: 1.4,
      ),
      headlineMedium: type.headlineMedium?.copyWith(
        fontSize: 24,
        fontWeight: FontWeight.w700,
        height: 1.4,
      ),
      headlineSmall: type.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
      titleLarge: type.titleLarge?.copyWith(
        fontSize: 20,
        fontWeight: FontWeight.w700,
        height: 1.4,
      ),
      titleMedium: type.titleMedium?.copyWith(fontWeight: FontWeight.w600),
      titleSmall: type.titleSmall?.copyWith(fontWeight: FontWeight.w600),
      bodyLarge: type.bodyLarge?.copyWith(fontSize: 16, height: 1.6),
      bodyMedium: type.bodyMedium?.copyWith(
        fontSize: 15,
        height: 1.5,
        color: colors.secondaryText,
      ),
      bodySmall: type.bodySmall?.copyWith(
        fontSize: 13,
        height: 1.5,
        color: colors.secondaryText,
      ),
      labelLarge: type.labelLarge?.copyWith(
        fontSize: 16,
        height: 1.3,
        fontWeight: FontWeight.w600,
      ),
      labelMedium: type.labelMedium?.copyWith(fontWeight: FontWeight.w500),
      labelSmall: type.labelSmall?.copyWith(fontWeight: FontWeight.w500),
    );
    final inputBorder = OutlineInputBorder(
      borderRadius: BorderRadius.circular(DawaaRadius.input),
      borderSide: BorderSide(color: colors.border),
    );

    return base.copyWith(
      scaffoldBackgroundColor: colors.canvas,
      textTheme: textTheme,
      appBarTheme: AppBarThemeData(
        backgroundColor: colors.canvas,
        foregroundColor: colors.text,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: textTheme.titleLarge,
        systemOverlayStyle: brightness == Brightness.dark
            ? SystemUiOverlayStyle.light
            : SystemUiOverlayStyle.dark,
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: colors.card,
        modalBackgroundColor: colors.card,
        surfaceTintColor: Colors.transparent,
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: colors.card,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        color: colors.card,
        elevation: 0,
        margin: EdgeInsets.zero,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(DawaaRadius.card),
          side: BorderSide(color: colors.border),
        ),
      ),
      dividerTheme: DividerThemeData(
        color: colors.border,
        space: 1,
        thickness: 1,
      ),
      inputDecorationTheme: InputDecorationThemeData(
        filled: true,
        fillColor: colors.softSurface,
        contentPadding: const EdgeInsets.all(DawaaSpacing.inset),
        border: inputBorder,
        enabledBorder: inputBorder,
        focusedBorder: inputBorder.copyWith(
          borderSide: BorderSide(color: colors.interactive, width: 1.5),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: colors.softSurface,
        selectedColor: colors.selected,
        labelStyle: textTheme.labelMedium,
        side: BorderSide(color: colors.border),
        shape: DawaaRadius.pill,
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: colors.cta,
          foregroundColor: colors.onCta,
          minimumSize: const Size(48, 52),
          padding: const EdgeInsets.symmetric(horizontal: DawaaSpacing.roomy),
          shape: DawaaRadius.pill,
          textStyle: textTheme.labelLarge,
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: colors.card,
        elevation: 0,
        surfaceTintColor: Colors.transparent,
        indicatorColor: Colors.transparent,
        indicatorShape: DawaaRadius.pill,
        iconTheme: WidgetStatePropertyAll(
          IconThemeData(color: colors.secondaryText),
        ),
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final active = states.contains(WidgetState.selected);
          return textTheme.labelSmall?.copyWith(
            fontSize: 12,
            height: 1.25,
            color: active ? colors.secondaryAccent : colors.secondaryText,
            fontWeight: active ? FontWeight.w600 : FontWeight.w500,
          );
        }),
      ),
    );
  }
}

class DawaaScrollBehavior extends MaterialScrollBehavior {
  const DawaaScrollBehavior();

  @override
  ScrollPhysics getScrollPhysics(BuildContext context) =>
      const ClampingScrollPhysics(parent: AlwaysScrollableScrollPhysics());

  @override
  Widget buildOverscrollIndicator(
    BuildContext context,
    Widget child,
    ScrollableDetails details,
  ) => getPlatform(context) == TargetPlatform.android
      ? child
      : super.buildOverscrollIndicator(context, child, details);
}
