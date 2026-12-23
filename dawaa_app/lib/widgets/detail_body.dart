import 'package:material_ui/material_ui.dart';

import '../data/models.dart';
import '../screens/paragraph_drugs_screen.dart';
import '../screens/product_detail_screen.dart';
import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import 'dawaa_ui.dart';
import 'product_card.dart';

class DetailBody extends StatefulWidget {
  const DetailBody({
    super.key,
    required this.header,
    required this.tabs,
    required this.content,
  });
  final Widget header;
  final List<String> tabs;
  final List<Widget> Function(int index) content;

  @override
  State<DetailBody> createState() => _DetailBodyState();
}

class _DetailBodyState extends State<DetailBody> {
  int _selected = 0;
  final _scroll = ScrollController();
  final _header = GlobalKey();

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _select(int index) {
    FocusScope.of(context).unfocus();
    final headerHeight = _header.currentContext!.size!.height;
    if (_scroll.offset > headerHeight) _scroll.jumpTo(headerHeight);
    setState(() => _selected = index);
  }

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    return SafeArea(
      child: CustomScrollView(
        controller: _scroll,
        keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
        slivers: [
          SliverToBoxAdapter(
            child: Padding(
              key: _header,
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
              child: widget.header,
            ),
          ),
          PinnedHeaderSliver(
            child: ColoredBox(
              color: colors.canvas,
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 8,
                ),
                child: DawaaSegmentedControl(
                  labels: {
                    for (final (i, label) in widget.tabs.indexed) i: label,
                  },
                  selected: _selected,
                  onSelect: _select,
                ),
              ),
            ),
          ),
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 32),
            sliver: TweenAnimationBuilder<double>(
              key: ValueKey(_selected),
              tween: Tween(begin: 0, end: 1),
              duration: const Duration(milliseconds: 180),
              curve: Curves.easeOut,
              builder: (_, opacity, child) =>
                  SliverOpacity(opacity: opacity, sliver: child),
              child: SliverMainAxisGroup(slivers: widget.content(_selected)),
            ),
          ),
        ],
      ),
    );
  }
}

class BnfLink extends StatelessWidget {
  const BnfLink({
    super.key,
    required this.code,
    required this.name,
    required this.settings,
    this.chapter,
    this.section,
  });
  final String code;
  final String name;
  final String? chapter;
  final String? section;
  final AppSettings settings;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    return TextButton(
      style: TextButton.styleFrom(
        backgroundColor: colors.softSurface,
        foregroundColor: colors.text,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        textStyle: Theme.of(context).textTheme.bodySmall,
      ),
      onPressed: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => ParagraphDrugsScreen(
            paragraphCode: code,
            paragraphName: name,
            chapterName: chapter,
            sectionName: section,
            settings: settings,
          ),
        ),
      ),
      child: Row(
        children: [
          Expanded(child: Text(_breadcrumbText())),
          const Icon(Icons.chevron_right_outlined, size: 20),
        ],
      ),
    );
  }

  String _breadcrumbText() {
    final subsection = bnfSubsectionLabelFor(code);
    if (subsection != null) {
      final lead = chapter != null ? '$chapter · $subsection' : subsection;
      return '$lead > $name';
    }
    return [?chapter, name].join(' > ');
  }
}

class RelatedProducts extends StatelessWidget {
  const RelatedProducts({
    super.key,
    required this.items,
    required this.settings,
    required this.emptyMessage,
  });
  final List<ProductItem> items;
  final AppSettings settings;
  final String emptyMessage;

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) {
      return SliverToBoxAdapter(child: DawaaEmptyState(emptyMessage));
    }
    return SliverList.separated(
      itemCount: items.length,
      separatorBuilder: (_, _) => const SizedBox(height: 10),
      itemBuilder: (context, index) {
        final item = items[index];
        return ProductCard(
          product: item,
          onTap: () => Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (_) =>
                  ProductDetailScreen(productId: item.id, settings: settings),
            ),
          ),
        );
      },
    );
  }
}
