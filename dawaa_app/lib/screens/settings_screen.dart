import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import '../widgets/dawaa_pressable.dart';
import '../widgets/dawaa_ui.dart';
import '../widgets/market_badge.dart';
import 'onboarding_screen.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key, required this.settings});

  final AppSettings settings;

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  Future<void> _save(Future<void> Function() change) async {
    try {
      await change();
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Could not save changes. Please try again.'),
        ),
      );
    }
  }

  Future<void> _confirmClear({
    required String title,
    required String message,
    required Future<void> Function() clear,
  }) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          DawaaPressable(
            child: FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Clear'),
            ),
          ),
        ],
      ),
    );
    if (mounted && confirmed == true) await _save(clear);
  }

  void _replayWelcome() {
    final navigator = Navigator.of(context);
    navigator.push(
      MaterialPageRoute<void>(
        builder: (_) => OnboardingScreen(
          settings: widget.settings,
          onComplete: navigator.pop,
        ),
      ),
    );
  }

  Widget _history(AppSettings settings) => _SettingsCard(
    title: 'History & Bookmarks',
    children: [
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const Icon(Icons.history_outlined),
        title: const Text('Clear Recently Viewed'),
        subtitle: Text(_itemCount(settings.recents.length)),
        onTap: settings.recents.isEmpty
            ? null
            : () => _confirmClear(
                title: 'Clear Recently Viewed',
                message: 'Remove all medicines from your recently viewed list?',
                clear: settings.clearRecents,
              ),
      ),
      const Divider(),
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const Icon(Icons.bookmarks_outlined),
        title: const Text('Clear Bookmarks'),
        subtitle: Text(_itemCount(settings.bookmarks.length)),
        onTap: settings.bookmarks.isEmpty
            ? null
            : () => _confirmClear(
                title: 'Clear Bookmarks',
                message: 'Remove all medicines from your bookmarks?',
                clear: settings.clearBookmarks,
              ),
      ),
      const Divider(),
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const Icon(Icons.replay_outlined),
        trailing: const Icon(Icons.chevron_right_outlined),
        title: const Text('Replay Welcome Screen'),
        onTap: _replayWelcome,
      ),
    ],
  );

  String _itemCount(int count) => '$count ${count == 1 ? 'item' : 'items'}';

  @override
  Widget build(BuildContext context) {
    final settings = widget.settings;
    final type = Theme.of(context).textTheme;
    return ListenableBuilder(
      listenable: settings,
      builder: (context, _) => ListView(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
        children: [
          Text('Settings', style: type.headlineLarge),
          const SizedBox(height: DawaaSpacing.tiny),
          Text('Preferences, offline data & sources', style: type.bodyMedium),
          const SizedBox(height: DawaaSpacing.roomy),
          _SettingsCard(
            title: 'Appearance',
            children: [
              const Text('Theme Mode'),
              DawaaSegmentedControl(
                chips: true,
                labels: const {
                  ThemeMode.system: 'System',
                  ThemeMode.light: 'Light',
                  ThemeMode.dark: 'Dark',
                },
                selected: settings.themeMode,
                onSelect: (value) => _save(() => settings.setThemeMode(value)),
              ),
            ],
          ),
          _ReadingPreferences(
            scale: settings.textScale,
            onSelect: (value) => _save(() => settings.setTextScale(value)),
          ),
          _SettingsCard(
            title: 'Search Preferences',
            children: [
              const Text('Default Market Filter'),
              DawaaSegmentedControl(
                chips: true,
                labels: marketLabels,
                selected: settings.defaultMarket,
                onSelect: (value) =>
                    _save(() => settings.setDefaultMarket(value)),
              ),
            ],
          ),
          _history(settings),
          const _OfflineStatus(),
          const _SettingsCard(
            title: 'Clinical Disclaimer & Data Sources',
            children: [
              Text(
                'Dawaa is intended as a quick offline reference and educational aid for licensed healthcare professionals and medical or pharmacy students. Always verify dosing, contraindications, and interactions against official prescribing information and local clinical guidelines.',
              ),
              Divider(),
              Text(
                'Egyptian Market & EGP Pricing: Egyptian pharmaceutical catalog snapshot (Dec 2026) — verify current retail pharmacy price before dispensing.',
              ),
              Text(
                'BNF Classification & UK Formulary: NHSBSA Open Data Portal (Open Government Licence v3.0)',
              ),
              Text(
                'Clinical Monographs: openFDA / DailyMed and PubChem / NIH (NCIt, LiverTox, LactMed)',
              ),
              Text(
                'Note: Monographs originate from US FDA/NIH labels; indications, formulations, or dosing may differ from UK BNF or Egyptian Drug Authority (EDA) guidelines.',
              ),
            ],
          ),
          Text(
            'Dawaa v1.0.2 · Offline Clinical Reference',
            textAlign: TextAlign.center,
            style: type.bodySmall,
          ),
        ],
      ),
    );
  }
}

class _SettingsCard extends StatelessWidget {
  const _SettingsCard({
    required this.title,
    required this.children,
    this.badge,
  });

  final String title;
  final List<Widget> children;
  final Widget? badge;

  @override
  Widget build(BuildContext context) => Card(
    margin: const EdgeInsets.only(bottom: 12),
    child: Padding(
      padding: const EdgeInsets.all(DawaaSpacing.inset),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        spacing: 10,
        children: [
          DawaaSectionHeader(title, trailing: badge),
          ...children,
        ],
      ),
    ),
  );
}

class _DatabaseMetrics extends StatelessWidget {
  const _DatabaseMetrics({required this.stats});

  final DatabaseStats stats;

  String _format(int count) => count.toString().replaceAllMapped(
    RegExp(r'(\d)(?=(\d{3})+$)'),
    (match) => '${match[1]},',
  );

  @override
  Widget build(BuildContext context) {
    final type = Theme.of(context).textTheme;
    final counts = {
      'Total Medicines': stats.totalProducts,
      'Egypt Market (EG)': stats.egProducts,
      'UK BNF Market (UK)': stats.ukProducts,
      'Active Ingredients': stats.totalIngredients,
      'Clinical Monographs': stats.totalMonographs,
      'Therapeutic Chapters': stats.totalChapters,
    };
    return LayoutBuilder(
      builder: (context, constraints) => Wrap(
        spacing: 12,
        runSpacing: 12,
        children: [
          for (final entry in counts.entries)
            SizedBox(
              width: constraints.maxWidth < 230
                  ? constraints.maxWidth
                  : (constraints.maxWidth - 12) / 2,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(_format(entry.value), style: type.titleLarge),
                  Text(entry.key, style: type.bodySmall),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

class _ReadingPreferences extends StatelessWidget {
  const _ReadingPreferences({required this.scale, required this.onSelect});
  static final _sizes = Map<double, String>.unmodifiable({
    0.9: 'Small',
    1.0: 'Default',
    1.15: 'Large',
    1.3: 'XL',
  });
  final double scale;
  final ValueChanged<double> onSelect;
  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return _SettingsCard(
      title: 'Clinical Reading',
      children: [
        const Text('Font Size'),
        DawaaSegmentedControl(
          chips: true,
          labels: _sizes,
          selected: scale,
          onSelect: onSelect,
        ),
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: colors.softSurface,
            borderRadius: BorderRadius.circular(12),
          ),
          child: Text(
            'Amlodipine 5 mg — Calcium-channel blocker. Review the monograph for prescribing information.',
            textScaler: TextScaler.linear(scale),
            style: type.bodyMedium,
          ),
        ),
      ],
    );
  }
}

class _OfflineStatus extends StatefulWidget {
  const _OfflineStatus();
  @override
  State<_OfflineStatus> createState() => _OfflineStatusState();
}

class _OfflineStatusState extends State<_OfflineStatus>
    with AutomaticKeepAliveClientMixin {
  late Future<DatabaseStats> _stats = DatabaseService.instance.getStats();
  @override
  bool get wantKeepAlive => true;

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final colors = DawaaColors.of(context);
    return FutureBuilder<DatabaseStats>(
      future: _stats,
      builder: (context, snapshot) {
        final stats = snapshot.data;
        return _SettingsCard(
          title: 'Offline Database',
          badge: stats == null
              ? null
              : ClinicalPill('100% Offline Ready', colors: colors.ukMarket),
          children: [
            if (stats != null)
              _DatabaseMetrics(stats: stats)
            else if (snapshot.hasError)
              DawaaErrorState(
                'Could not load database totals.',
                onRetry: () => setState(
                  () => _stats = DatabaseService.instance.getStats(),
                ),
              )
            else
              const LinearProgressIndicator(),
          ],
        );
      },
    );
  }
}
