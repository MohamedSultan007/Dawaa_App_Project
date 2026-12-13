import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import '../widgets/bnf_chapter_meta.dart';
import '../widgets/category_browser.dart';
import '../widgets/dawaa_pressable.dart';
import 'specialty_detail_screen.dart';

class CategoriesScreen extends StatelessWidget {
  const CategoriesScreen({super.key, required this.settings});
  final AppSettings settings;

  @override
  Widget build(BuildContext context) {
    final type = Theme.of(context).textTheme;
    return CategoryLoader<List<BnfChapter>>(
      load: DatabaseService.instance.getChapters,
      builder: (chapters) => ListView(
        padding: const EdgeInsets.only(bottom: 24),
        children: [
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: DawaaColors.of(context).selected,
              borderRadius: const BorderRadius.vertical(
                bottom: Radius.circular(24),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Clinical Specialties', style: type.headlineLarge),
                const SizedBox(height: 4),
                Text(
                  'Choose a specialty to find active ingredients and brands',
                  style: type.bodyMedium,
                ),
              ],
            ),
          ),
          for (final otc in [false, true]) ...[
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 22, 16, 12),
              child: Text(
                otc ? 'OTC & Pharmacy' : 'Medical Specialties',
                style: type.titleLarge,
              ),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: SpecialtyGrid(
                settings: settings,
                chapters: chapters.where((c) => c.isOtcChapter == otc).toList(),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class SpecialtyGrid extends StatelessWidget {
  const SpecialtyGrid({
    super.key,
    required this.chapters,
    required this.settings,
    this.compact = false,
  });
  final List<BnfChapter> chapters;
  final AppSettings settings;
  final bool compact;

  static const _shortNames = {
    '05': 'Infections',
    '10': 'Pain & NSAIDs',
    '02': 'Cardiology',
    '01': 'GI & Liver',
    '03': 'Respiratory',
    '06': 'Diabetes',
    '04': 'Neurology',
    '09': 'Vitamins',
  };

  @override
  Widget build(BuildContext context) {
    final columns = compact
        ? 4
        : MediaQuery.sizeOf(context).width >= 600
        ? 3
        : 2;
    return Column(
      spacing: 12,
      children: [
        for (var start = 0; start < chapters.length; start += columns)
          IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              spacing: compact ? 4 : 12,
              children: [
                for (var col = 0; col < columns; col++)
                  Expanded(
                    child: start + col < chapters.length
                        ? _tile(context, chapters[start + col])
                        : const SizedBox.shrink(),
                  ),
              ],
            ),
          ),
      ],
    );
  }

  Widget _tile(BuildContext context, BnfChapter chapter) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return DawaaPressable(
      child: Material(
        color: compact ? Colors.transparent : colors.card,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: compact ? BorderSide.none : BorderSide(color: colors.border),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () {
            FocusManager.instance.primaryFocus?.unfocus();
            Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) =>
                    SpecialtyDetailScreen(chapter: chapter, settings: settings),
              ),
            );
          },
          child: Container(
            constraints: BoxConstraints(minHeight: compact ? 72 : 144),
            padding: compact ? EdgeInsets.zero : const EdgeInsets.all(12),
            child: Column(
              mainAxisAlignment: compact
                  ? MainAxisAlignment.start
                  : MainAxisAlignment.center,
              children: [
                BnfChapterIcon(chapter.code, large: !compact),
                const SizedBox(height: 8),
                Text(
                  compact
                      ? _shortNames[chapter.code] ?? chapter.name
                      : chapter.name,
                  textAlign: TextAlign.center,
                  style: compact
                      ? type.labelMedium?.copyWith(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                        )
                      : type.titleMedium,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
