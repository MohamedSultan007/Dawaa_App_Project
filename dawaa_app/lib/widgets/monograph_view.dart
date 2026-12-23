import 'package:material_ui/material_ui.dart';

import '../data/models.dart';
import '../data/monograph_keywords.dart';
import '../theme/dawaa_theme.dart';

typedef _Section = MonographSectionType;
typedef _SectionData = ({List<String> keywords, List<String> points});

extension on MonographSectionType {
  (String, IconData) get header => switch (this) {
    _Section.indications => (
      'Indications & Pharmacology',
      Icons.science_outlined,
    ),
    _Section.dosage => ('Dosage & Administration', Icons.medication_outlined),
    _Section.missed => ('Missed Dose', Icons.schedule_outlined),
    _Section.contraindications => (
      'Contraindications & Special Populations',
      Icons.people_outline,
    ),
    _Section.pregnancy => (
      'Pregnancy & Breastfeeding',
      Icons.pregnant_woman_outlined,
    ),
    _Section.common => ('Common Side Effects', Icons.monitor_heart_outlined),
    _Section.warnings => (
      'Serious Warnings & Precautions',
      Icons.warning_amber_outlined,
    ),
    _Section.interactions => (
      'Drug Interactions',
      Icons.compare_arrows_outlined,
    ),
    _Section.food => ('Food & Alcohol', Icons.restaurant_outlined),
    _Section.overdose => (
      'Overdose & Toxicity Management',
      Icons.local_hospital_outlined,
    ),
  };
  String get title => header.$1;
  IconData get icon => header.$2;
}

class MonographView extends StatefulWidget {
  const MonographView({
    super.key,
    required this.monograph,
    this.showProductDosingNote = false,
  });
  final ClinicalMonograph monograph;
  final bool showProductDosingNote;
  @override
  State<MonographView> createState() => _MonographViewState();
}

class _MonographViewState extends State<MonographView> {
  static const _shortcuts = {
    _Section.dosage: 'Dosing',
    _Section.pregnancy: 'Pregnancy',
    _Section.warnings: 'Warnings',
    _Section.interactions: 'Interactions',
    _Section.food: 'Food & Alcohol',
    _Section.overdose: 'Overdose',
  };

  final _anchors = {
    for (final section in _shortcuts.keys) section: GlobalKey(),
  };
  int _jumpRequest = 0;
  final _open = {_Section.indications, _Section.dosage};

  static final _prefix = RegExp(r'^\s*\d+[\.\)](?:\s+|$)');
  static final _stubOnly = RegExp(r'^[\d\.\)\-\u2022:;,\s]*$');
  late Map<_Section, _SectionData> _sections;

  static String _stripLeadingNumbers(String line) {
    var current = line.trim();
    while (true) {
      final next = current.replaceFirst(_prefix, '').trim();
      if (next == current) return current;
      current = next;
    }
  }

  static List<String> _cleanPoints(String raw) => raw
      .split('\n')
      .map(_stripLeadingNumbers)
      .where((line) => line.isNotEmpty && !_stubOnly.hasMatch(line))
      .toList(growable: false);

  @override
  void initState() {
    super.initState();
    _sections = _prepare(widget.monograph);
  }

  static Map<_Section, _SectionData> _prepare(ClinicalMonograph m) {
    final values = {
      _Section.indications: m.whatItIsFor,
      _Section.dosage: m.howToTake,
      _Section.missed: m.missedDose,
      _Section.contraindications: m.whoCanCannotTake,
      _Section.pregnancy: m.pregnancyBreastfeeding,
      _Section.common: m.commonSideEffects,
      _Section.warnings: m.seriousSideEffects,
      _Section.interactions: m.interactions,
      _Section.food: m.foodAlcohol,
      _Section.overdose: m.overdose,
    }..removeWhere((_, text) => text == null || text.trim().isEmpty);
    final result = <_Section, _SectionData>{};
    for (final entry in values.entries) {
      final points = _cleanPoints(entry.value!);
      if (points.isEmpty) continue;
      result[entry.key] = (
        keywords: MonographKeywordExtractor.forSection(
          m,
          entry.key,
          entry.value!,
        ),
        points: points,
      );
    }
    return result;
  }

  void _jump(_Section section) {
    final request = ++_jumpRequest;
    if (!_open.contains(section)) setState(() => _open.add(section));
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || request != _jumpRequest) return;
      final anchor = _anchors[section]?.currentContext;
      if (anchor == null) return;
      Scrollable.ensureVisible(
        anchor,
        alignment: .12,
        duration: MediaQuery.disableAnimationsOf(context)
            ? Duration.zero
            : const Duration(milliseconds: 280),
        curve: Curves.easeOutCubic,
      );
    });
  }

  @override
  void didUpdateWidget(MonographView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.monograph != widget.monograph) {
      _sections = _prepare(widget.monograph);
    }
    if (oldWidget.monograph.ingredientId != widget.monograph.ingredientId) {
      _jumpRequest++;
      _open
        ..clear()
        ..addAll([_Section.indications, _Section.dosage]);
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = widget.monograph;
    final sections = _sections;
    final jumps = _shortcuts.entries.where(
      (item) => sections.containsKey(item.key),
    );
    final expanded = sections.keys.every(_open.contains);
    final type = Theme.of(context).textTheme;
    return SelectionArea(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (sections.length > 1)
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                style: TextButton.styleFrom(
                  backgroundColor: DawaaColors.of(context).selected,
                  foregroundColor: DawaaColors.of(context).secondaryAccent,
                  textStyle: type.labelMedium,
                ),
                icon: Icon(
                  expanded
                      ? Icons.unfold_less_outlined
                      : Icons.unfold_more_outlined,
                  size: 18,
                ),
                label: Text(expanded ? 'Collapse all' : 'Expand all'),
                onPressed: () => setState(() {
                  _open.clear();
                  if (!expanded) _open.addAll(sections.keys);
                }),
              ),
            ),
          if (m.summary != null &&
              _stripLeadingNumbers(m.summary!).isNotEmpty)
            _ReadingCard(summary: _stripLeadingNumbers(m.summary!)),
          if (jumps.isNotEmpty)
            SingleChildScrollView(
              key: ValueKey(m.ingredientId),
              scrollDirection: Axis.horizontal,
              child: Row(
                spacing: 8,
                children: [
                  for (final item in jumps)
                    _JumpPill(
                      section: item.key,
                      label: item.value,
                      onTap: () => _jump(item.key),
                    ),
                ],
              ),
            ),
          for (final entry in sections.entries)
            _ReadingCard(
              anchor: _anchors[entry.key],
              section: entry.key,
              keywords: entry.value.keywords,
              points: entry.value.points,
              showProductDosingNote:
                  widget.showProductDosingNote &&
                  entry.key == _Section.dosage,
              expanded: _open.contains(entry.key),
              onTap: () => setState(() {
                if (!_open.remove(entry.key)) _open.add(entry.key);
              }),
            ),
          if (m.source?.trim().isNotEmpty ?? false)
            Text('Source: ${m.source}', style: type.bodySmall),
          if (m.lastReviewed?.trim().isNotEmpty ?? false)
            Text('Last reviewed: ${m.lastReviewed}', style: type.bodySmall),
        ],
      ),
    );
  }
}

class _JumpPill extends StatelessWidget {
  const _JumpPill({
    required this.section,
    required this.label,
    required this.onTap,
  });
  final _Section section;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final warning = section == _Section.warnings;
    return TextButton.icon(
      onPressed: onTap,
      icon: Icon(section.icon, size: 16),
      label: Text(label),
      style: TextButton.styleFrom(
        foregroundColor: warning
            ? colors.warning.foreground
            : colors.secondaryAccent,
        backgroundColor: warning ? colors.warning.background : colors.selected,
        side: BorderSide(
          color: warning ? colors.warningBorder : colors.skyBorder,
        ),
        textStyle: Theme.of(context).textTheme.labelMedium,
        padding: const EdgeInsets.symmetric(horizontal: 12),
      ),
    );
  }
}

class _ReadingCard extends StatelessWidget {
  const _ReadingCard({
    this.summary,
    this.points = const [],
    this.section,
    this.anchor,
    this.keywords = const [],
    this.showProductDosingNote = false,
    this.expanded = true,
    this.onTap,
  });
  final List<String> keywords;
  final Key? anchor;
  final _Section? section;
  final String? summary;
  final List<String> points;
  final bool showProductDosingNote;
  final bool expanded;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    final warning = section == _Section.warnings;
    final overview = section == null;

    return Card(
      margin: const EdgeInsets.symmetric(vertical: 6),
      color: warning
          ? c.warning.background
          : overview
          ? c.subtle
          : c.card,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(
          color: warning
              ? c.warningBorder
              : overview
              ? c.skyBorder
              : c.border,
        ),
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _ReadingHeader(
            key: anchor,
            section: section,
            expanded: expanded,
            onTap: onTap,
            keywords: keywords,
          ),
          AnimatedSize(
            duration: const Duration(milliseconds: 220),
            curve: Curves.easeOut,
            alignment: Alignment.topLeft,
            child: expanded
                ? Padding(
                    padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (keywords.isNotEmpty) ...[
                          Divider(
                            height: 1,
                            thickness: 1,
                            color: warning ? c.warningBorder : c.border,
                          ),
                          const SizedBox(height: 12),
                        ],
                        if (overview) ...[
                          Text(
                            summary!,
                            style: type.bodyLarge?.copyWith(color: c.text),
                          ),
                          const SizedBox(height: 10),
                          Text(
                            'Source: US FDA / NIH monograph — verify against local EDA or UK BNF dosing.',
                            style: type.bodySmall?.copyWith(
                              fontSize: 11.5,
                              height: 1.35,
                              color: c.secondaryText,
                            ),
                          ),
                        ] else ...[
                          if (showProductDosingNote) ...[
                            Container(
                              margin: const EdgeInsets.only(bottom: 10),
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 8,
                              ),
                              decoration: BoxDecoration(
                                color: c.subtle,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(color: c.skyBorder),
                              ),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Icon(
                                    Icons.info_outline,
                                    size: 16,
                                    color: c.interactive,
                                  ),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Text(
                                      "Ingredient-level dosing (US FDA / NIH). Calculate units strictly according to this product's exact strength and route.",
                                      style: type.labelSmall?.copyWith(
                                        fontSize: 12,
                                        height: 1.35,
                                        color: c.secondaryText,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                          _ClinicalPoints(
                            points: points,
                            warning: warning,
                            allowFold:
                                section != _Section.dosage &&
                                section != _Section.contraindications &&
                                section != _Section.warnings &&
                                section != _Section.overdose,
                          ),
                        ],
                      ],
                    ),
                  )
                : const SizedBox(width: double.infinity),
          ),
        ],
      ),
    );
  }
}

class _ReadingHeader extends StatelessWidget {
  const _ReadingHeader({
    super.key,
    required this.section,
    required this.expanded,
    required this.onTap,
    required this.keywords,
  });
  final _Section? section;
  final bool expanded;
  final VoidCallback? onTap;
  final List<String> keywords;

  @override
  Widget build(BuildContext context) {
    final c = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    final warning = section == _Section.warnings;
    final overview = section == null;
    final accent = warning ? c.warning.foreground : c.interactive;
    return Semantics(
      expanded: overview ? null : expanded,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(DawaaSpacing.inset),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Icon(
                    section?.icon ?? Icons.article_outlined,
                    color: accent,
                    size: 21,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      section?.title ?? 'Clinical Overview',
                      style: type.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: warning ? accent : c.text,
                      ),
                    ),
                  ),
                  if (!overview)
                    Icon(
                      expanded
                          ? Icons.expand_less_outlined
                          : Icons.expand_more_outlined,
                      color: c.secondaryText,
                    ),
                ],
              ),
              if (keywords.isNotEmpty) ...[
                const SizedBox(height: 10),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    for (final keyword in keywords)
                      MonographKeywordBadge(label: keyword, warning: warning),
                  ],
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _ClinicalPoints extends StatefulWidget {
  const _ClinicalPoints({
    required this.points,
    required this.warning,
    this.allowFold = false,
  });
  final List<String> points;
  final bool warning;
  final bool allowFold;

  @override
  State<_ClinicalPoints> createState() => _ClinicalPointsState();
}

class _ClinicalPointsState extends State<_ClinicalPoints> {
  static const _foldThreshold = 6;
  bool _showAll = false;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final theme = Theme.of(context).textTheme;
    final style = theme.bodyMedium?.copyWith(
      fontSize: 14,
      height: 1.48,
      color: widget.warning ? colors.warningBody : colors.text,
    );
    final canFold = widget.allowFold && widget.points.length > _foldThreshold;
    final visible = canFold && !_showAll
        ? widget.points.take(_foldThreshold).toList(growable: false)
        : widget.points;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (index, point) in visible.indexed)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 22,
                  height: 22,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(6),
                    color: widget.warning
                        ? colors.warningBorder.withValues(alpha: .32)
                        : colors.selected,
                  ),
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text(
                      '${index + 1}',
                      style: theme.labelSmall?.copyWith(
                        fontWeight: FontWeight.w700,
                        color: widget.warning
                            ? colors.warning.foreground
                            : colors.secondaryAccent,
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(child: Text(point, style: style)),
              ],
            ),
          ),
        if (canFold)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton(
              onPressed: () => setState(() => _showAll = !_showAll),
              child: Text(_showAll ? 'Show less' : 'Show full section'),
            ),
          ),
      ],
    );
  }
}

class MonographKeywordBadge extends StatelessWidget {
  const MonographKeywordBadge({
    super.key,
    required this.label,
    required this.warning,
  });
  final String label;
  final bool warning;

  static const _cautionLabels = {
    'Pediatric Caution',
    'Elderly Caution',
    'Avoid in Pregnancy',
    'Avoid Breastfeeding',
    'Caution in Lactation',
    'Fetal / Teratogenic Risk',
    'Fetal Harm',
    'Teratogenic Risk',
    '3rd Trimester Risk',
    'Pregnancy Contraindicated',
    'Severe Renal Failure',
    'Severe Renal Impairment',
    'Severe Liver Disease',
    'Avoid With MAOIs',
    'Avoid Post-CABG',
    'Active Bleeding',
    'Hepatotoxicity',
    'Liver Injury',
    'Boxed Warning',
    'Avoid Alcohol',
    'Avoid Grapefruit',
    'Avoid Dairy',
    'Avoid Dairy / Calcium',
  };

  @override
  Widget build(BuildContext context) {
    final c = DawaaColors.of(context);
    final dark = Theme.of(context).brightness == Brightness.dark;
    final caution = warning || _cautionLabels.contains(label);
    final (fill, border, ink) = switch ((caution, dark)) {
      (false, false) => (
        c.selected,
        const Color(0xFFBAE6FD),
        c.secondaryAccent,
      ),
      (false, true) => (c.selected, c.skyBorder, c.secondaryAccent),
      (true, false) => (
        const Color(0xFFFEF3C7),
        const Color(0xFFFDE68A),
        const Color(0xFF92400E),
      ),
      (true, true) => (
        const Color(0xFF3A2910),
        c.warningBorder,
        c.warning.foreground,
      ),
    };
    return DecoratedBox(
      decoration: BoxDecoration(
        color: fill,
        border: Border.all(color: border),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        child: Text(
          label,
          style: Theme.of(context).textTheme.labelSmall
              ?.copyWith(color: ink, fontSize: 12, fontWeight: FontWeight.w700),
        ),
      ),
    );
  }
}

class MonographUnavailableCard extends StatelessWidget {
  const MonographUnavailableCard({
    super.key,
    this.drugClass,
    this.bnfCategory,
    this.route,
    this.manufacturer,
  });
  final String? drugClass;
  final String? bnfCategory;
  final String? route;
  final String? manufacturer;

  @override
  Widget build(BuildContext context) {
    final fields = {
      'Drug Class': drugClass,
      'BNF Category': bnfCategory,
      'Route': route,
      'Manufacturer': manufacturer,
    };
    final type = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(DawaaSpacing.inset),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.info_outline,
              color: DawaaColors.of(context).interactive,
            ),
            const SizedBox(height: 10),
            Text(
              'No offline clinical monograph is available for this item. Review the Equivalents and Alternatives tabs for related preparations.',
              style: type.bodyMedium,
            ),
            for (final field in fields.entries)
              if (field.value?.trim().isNotEmpty ?? false) ...[
                const SizedBox(height: 12),
                Text(field.key, style: type.labelMedium),
                Text(field.value!, style: type.bodyLarge),
              ],
          ],
        ),
      ),
    );
  }
}
