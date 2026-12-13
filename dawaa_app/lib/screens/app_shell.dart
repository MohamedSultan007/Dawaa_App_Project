import 'package:material_ui/material_ui.dart';

import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import 'categories_screen.dart';
import 'search_screen.dart';
import 'settings_screen.dart';

class AppShell extends StatefulWidget {
  const AppShell({super.key, required this.settings});

  final AppSettings settings;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: IndexedStack(
          index: _index,
          children: [
            RepaintBoundary(
              child: SearchScreen(
                settings: widget.settings,
                onShowCategories: () => setState(() => _index = 1),
              ),
            ),
            RepaintBoundary(child: CategoriesScreen(settings: widget.settings)),
            RepaintBoundary(child: SettingsScreen(settings: widget.settings)),
          ],
        ),
      ),
      bottomNavigationBar: DecoratedBox(
        position: DecorationPosition.foreground,
        decoration: BoxDecoration(
          border: Border(top: BorderSide(color: colors.border)),
        ),
        child: NavigationBar(
          height: 72,
          selectedIndex: _index,
          onDestinationSelected: (index) {
            FocusManager.instance.primaryFocus?.unfocus();
            setState(() => _index = index);
          },
          destinations: [
            for (final (icon, label) in const [
              (Icons.search_outlined, 'Search'),
              (Icons.grid_view_outlined, 'Categories'),
              (Icons.tune_outlined, 'Settings'),
            ])
              NavigationDestination(
                label: label,
                icon: Icon(icon),
                selectedIcon: DecoratedBox(
                  decoration: ShapeDecoration(
                    color: colors.selected,
                    shape: StadiumBorder(
                      side: BorderSide(color: colors.skyBorder),
                    ),
                    shadows: [
                      BoxShadow(
                        color: colors.sky.withValues(alpha: .12),
                        blurRadius: 6,
                        offset: const Offset(0, 2),
                      ),
                    ],
                  ),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 18,
                      vertical: 4,
                    ),
                    child: Icon(icon, color: colors.secondaryAccent),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
