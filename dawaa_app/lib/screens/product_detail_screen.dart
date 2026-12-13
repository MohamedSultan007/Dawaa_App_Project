import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import '../widgets/dawaa_ui.dart';
import '../widgets/detail_body.dart';
import '../widgets/market_badge.dart';
import '../widgets/monograph_view.dart';
import 'ingredient_detail_screen.dart';

class ProductDetailScreen extends StatefulWidget {
  const ProductDetailScreen({
    super.key,
    required this.productId,
    required this.settings,
  });
  final int productId;
  final AppSettings settings;

  @override
  State<ProductDetailScreen> createState() => _ProductDetailScreenState();
}

class _ProductDetailScreenState extends State<ProductDetailScreen> {
  late Future<ProductDetailData?> _detail = _load();
  int _selected = 0;
  int _request = 0;

  @override
  void didUpdateWidget(ProductDetailScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.productId != widget.productId) {
      _selected = 0;
      _detail = _load();
    }
  }

  Future<ProductDetailData?> _load() async {
    final request = ++_request;
    final data = await DatabaseService.instance.getProductDetail(
      widget.productId,
      exactIngredients: true,
      includeAll: true,
    );
    if (data != null && mounted && request == _request) {
      try {
        await widget.settings.recordRecent(widget.productId);
      } catch (_) {
        if (request == _request) {
          _message('Could not update recently viewed medicines.');
        }
      }
    }
    return data;
  }

  void _message(String message) {
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(message), duration: const Duration(seconds: 2)),
      );
    }
  }

  Future<void> _bookmark() async {
    final request = _request;
    HapticFeedback.selectionClick();
    try {
      await widget.settings.toggleBookmark(widget.productId);
    } catch (_) {
      if (request == _request) _message('Could not update bookmarks.');
    }
  }

  Future<void> _copy(ProductDetailData data) async {
    final request = _request;
    final p = data.product;
    final names = data.ingredients.map((i) => i.displayName).join(', ');
    final price = p.priceEgp;
    final summary = [
      'Trade Name: ${p.tradeName}',
      'Active Ingredients: ${names.isEmpty ? p.scientificName ?? "Unavailable" : names}',
      if (p.route?.isNotEmpty ?? false) 'Route: ${p.route}',
      'Market: ${p.market}',
      if (p.isEgypt && price != null && price > 0)
        'Price: EGP ${price.toStringAsFixed(2)}',
      'BNF Classification: ${[p.chapterName, p.sectionName, p.paragraphName].whereType<String>().join(' > ')}',
    ].join('\n');
    try {
      await Clipboard.setData(ClipboardData(text: summary));
      if (request == _request) _message('Clinical summary copied');
    } catch (_) {
      if (request == _request) _message('Could not copy the clinical summary.');
    }
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<ProductDetailData?>(
    future: _detail,
    builder: (context, snapshot) {
      final data = snapshot.connectionState == ConnectionState.done
          ? snapshot.data
          : null;
      return Scaffold(
        appBar: AppBar(
          title: const Text('Product'),
          actions: [
            if (data != null) ...[
              ListenableBuilder(
                listenable: widget.settings,
                builder: (context, _) {
                  final saved = widget.settings.bookmarks.contains(
                    widget.productId,
                  );
                  return IconButton(
                    tooltip: saved ? 'Remove bookmark' : 'Bookmark',
                    onPressed: _bookmark,
                    icon: Icon(
                      saved
                          ? Icons.bookmark_added_outlined
                          : Icons.bookmark_border_outlined,
                      color: saved ? DawaaColors.of(context).interactive : null,
                    ),
                  );
                },
              ),
              IconButton(
                tooltip: 'Copy Summary',
                onPressed: () => _copy(data),
                icon: const Icon(Icons.copy_outlined),
              ),
            ],
          ],
        ),
        body: snapshot.connectionState != ConnectionState.done
            ? const Center(child: CircularProgressIndicator())
            : snapshot.hasError
            ? DawaaErrorState(
                'Could not load this product.',
                onRetry: () => setState(() => _detail = _load()),
              )
            : data == null
            ? const Center(child: DawaaEmptyState('Product unavailable'))
            : _body(data),
      );
    },
  );

  Widget _body(ProductDetailData data) {
    final eg = data.egEquivalents;
    final uk = data.ukEquivalents;
    final alternatives = data.therapeuticAlternatives;
    final type = Theme.of(context).textTheme;
    return DetailBody(
      header: _header(data),
      tabs: [
        'Clinical Info',
        'Equivalents (${eg.length + uk.length})',
        'Alternatives (${alternatives.length})',
      ],
      content: (index) {
        if (index == 0) return [SliverToBoxAdapter(child: _clinical(data))];
        if (index == 1) {
          if (eg.isEmpty && uk.isEmpty) {
            return [
              RelatedProducts(
                items: eg,
                settings: widget.settings,
                emptyMessage: 'No equivalents found.',
              ),
            ];
          }
          return [
            for (final (name, items) in [('Egyptian', eg), ('UK', uk)]) ...[
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 12),
                  child: Text(
                    '$name Market Equivalents (${items.length})',
                    style: type.titleMedium,
                  ),
                ),
              ),
              RelatedProducts(
                items: items,
                settings: widget.settings,
                emptyMessage: 'No equivalents in this market.',
              ),
            ],
          ];
        }
        return [
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Text(
                'Different active ingredients within the same therapeutic group.',
                style: type.bodySmall,
              ),
            ),
          ),
          RelatedProducts(
            items: alternatives,
            settings: widget.settings,
            emptyMessage: 'No alternatives found.',
          ),
        ];
      },
    );
  }

  Widget _header(ProductDetailData data) {
    final p = data.product;
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                MarketBadge(p.market),
                if (p.popularityScore >= CommonBadge.threshold)
                  const CommonBadge(),
                if (p.route?.trim().isNotEmpty ?? false) RouteChip(p.route!),
                if (p.isEgypt && (p.priceEgp ?? 0) > 0) PricePill(p.priceEgp!),
              ],
            ),
            const SizedBox(height: 12),
            Text(p.tradeName, style: type.headlineMedium),
            if (p.manufacturer?.trim().isNotEmpty ?? false)
              Text(p.manufacturer!, style: type.bodyMedium),
            if (data.ingredients.isNotEmpty ||
                (p.scientificName?.isNotEmpty ?? false)) ...[
              const SizedBox(height: 16),
              Text('Active Ingredients', style: type.titleSmall),
              const SizedBox(height: 6),
              if (data.ingredients.isEmpty)
                Text(p.scientificName!)
              else
                Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: [
                    for (final item in data.ingredients)
                      ActionChip(
                        backgroundColor: colors.selected,
                        avatar: item.hasMonograph
                            ? Icon(
                                Icons.description_outlined,
                                color: colors.interactive,
                                size: 18,
                              )
                            : null,
                        label: Text(item.displayName),
                        onPressed: () => Navigator.of(context).push(
                          MaterialPageRoute<void>(
                            builder: (_) => IngredientDetailScreen(
                              ingredientId: item.id,
                              settings: widget.settings,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
            ],
            const SizedBox(height: 12),
            BnfLink(
              code: p.bnfParagraphCode,
              name: p.paragraphName ?? p.bnfParagraphCode,
              chapter: p.chapterName,
              section: p.sectionName,
              settings: widget.settings,
            ),
          ],
        ),
      ),
    );
  }

  Widget _clinical(ProductDetailData data) {
    final notes = data.monographs.where((m) => m.hasAnyContent).toList();
    final p = data.product;
    if (notes.isEmpty) {
      return MonographUnavailableCard(
        drugClass: p.drugClass,
        bnfCategory: p.paragraphName,
        route: p.route,
        manufacturer: p.manufacturer,
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (notes.length > 1)
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: DawaaSegmentedControl(
              chips: true,
              labels: {
                for (var i = 0; i < notes.length; i++)
                  i: notes[i].ingredientName,
              },
              selected: _selected,
              onSelect: (i) => setState(() => _selected = i),
            ),
          ),
        MonographView(monograph: notes[_selected]),
      ],
    );
  }
}
