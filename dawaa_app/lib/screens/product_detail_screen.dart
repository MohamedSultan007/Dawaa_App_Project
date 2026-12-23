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
  static const _detailMarketLabels = {
    'EG': 'Egypt (EG)',
    'UK': 'UK',
    'ALL': 'All',
  };

  late Future<ProductDetailData?> _detail = _load();
  int _selected = 0;
  int _request = 0;
  String? _eqMarket;
  String? _altMarket;
  bool _eqLowestPrice = false;
  bool _altLowestPrice = false;

  @override
  void didUpdateWidget(ProductDetailScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.productId != widget.productId) {
      _selected = 0;
      _eqMarket = null;
      _altMarket = null;
      _eqLowestPrice = false;
      _altLowestPrice = false;
      _detail = _load();
    }
  }

  static String _defaultMarketFor(ProductItem product) =>
      product.market == 'UK' ? 'UK' : 'EG';

  static int _compareByCommon(ProductItem a, ProductItem b) {
    final pop = b.popularityScore.compareTo(a.popularityScore);
    if (pop != 0) return pop;
    final priceA = a.priceEgp ?? double.infinity;
    final priceB = b.priceEgp ?? double.infinity;
    final price = priceA.compareTo(priceB);
    if (price != 0) return price;
    final name = a.tradeName.compareTo(b.tradeName);
    if (name != 0) return name;
    return a.id.compareTo(b.id);
  }

  static int _compareByPrice(ProductItem a, ProductItem b) {
    final priceA = a.priceEgp ?? double.infinity;
    final priceB = b.priceEgp ?? double.infinity;
    final price = priceA.compareTo(priceB);
    if (price != 0) return price;
    final pop = b.popularityScore.compareTo(a.popularityScore);
    if (pop != 0) return pop;
    final name = a.tradeName.compareTo(b.tradeName);
    if (name != 0) return name;
    return a.id.compareTo(b.id);
  }

  static final _strengthToken = RegExp(
    r'(\d+(?:\.\d+)?)\s*(mg|mcg|ug|gm|g|iu|ml|%)\b',
    caseSensitive: false,
  );

  static String? _strengthKey(String tradeName) {
    final matches = _strengthToken.allMatches(tradeName).take(2).toList();
    if (matches.isEmpty) return null;
    return matches
        .map((m) {
          var unit = m.group(2)!.toLowerCase();
          if (unit == 'gm') unit = 'g';
          if (unit == 'ug') unit = 'mcg';
          return '${m.group(1)}$unit';
        })
        .join('/');
  }

  static int _compareClinical(
    ProductItem target,
    ProductItem a,
    ProductItem b, {
    required bool lowestPrice,
    required bool matchStrength,
  }) {
    if (lowestPrice) return _compareByPrice(a, b);
    final routeA = a.route == target.route ? 0 : 1;
    final routeB = b.route == target.route ? 0 : 1;
    if (routeA != routeB) return routeA.compareTo(routeB);
    if (matchStrength) {
      final targetStr = _strengthKey(target.tradeName);
      if (targetStr != null) {
        final strA = _strengthKey(a.tradeName) == targetStr ? 0 : 1;
        final strB = _strengthKey(b.tradeName) == targetStr ? 0 : 1;
        if (strA != strB) return strA.compareTo(strB);
      }
    }
    return _compareByCommon(a, b);
  }

  static List<ProductItem> _filterEquivalents(
    ProductDetailData data,
    String market,
    bool lowestPrice,
  ) {
    final base = switch (market) {
      'EG' => [...data.egEquivalents],
      'UK' => [...data.ukEquivalents],
      _ => [...data.egEquivalents, ...data.ukEquivalents],
    };
    final usePriceSort =
        lowestPrice &&
        market != 'UK' &&
        base.any((p) => p.isEgypt && (p.priceEgp ?? 0) > 0);
    base.sort(
      (a, b) => _compareClinical(
        data.product,
        a,
        b,
        lowestPrice: usePriceSort,
        matchStrength: true,
      ),
    );
    return base;
  }

  static List<ProductItem> _filterAlternatives(
    ProductDetailData data,
    String market,
    bool lowestPrice,
  ) {
    final base = switch (market) {
      'EG' => data.therapeuticAlternatives.where((p) => p.isEgypt).toList(),
      'UK' => data.therapeuticAlternatives.where((p) => !p.isEgypt).toList(),
      _ => [...data.therapeuticAlternatives],
    };
    final usePriceSort =
        lowestPrice &&
        market != 'UK' &&
        base.any((p) => p.isEgypt && (p.priceEgp ?? 0) > 0);
    base.sort(
      (a, b) => usePriceSort
          ? _compareByPrice(a, b)
          : DatabaseService.compareAlternative(data.product, a, b),
    );
    return base;
  }

  static String _countLabel(int count, String market, String noun) {
    final plural = count == 1 ? noun : '${noun}s';
    return switch (market) {
      'EG' => '$count Egyptian $plural',
      'UK' => '$count UK $plural',
      _ => '$count $plural',
    };
  }

  static String _emptyLabel(String market, String pluralNoun) =>
      switch (market) {
        'EG' => 'No Egyptian market $pluralNoun found.',
        'UK' => 'No UK market $pluralNoun found.',
        _ => 'No $pluralNoun found.',
      };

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
      'BNF Classification: ${[p.chapterName, p.sectionName, p.paragraphName].whereType<String>().join(' > ')}${p.bnfSubsectionLabel != null ? ' (${p.bnfSubsectionLabel})' : ''}',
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
    final defaultMarket = _defaultMarketFor(data.product);
    final eqMarket = _eqMarket ?? defaultMarket;
    final altMarket = _altMarket ?? defaultMarket;
    final eqItems = _filterEquivalents(data, eqMarket, _eqLowestPrice);
    final altItems = _filterAlternatives(data, altMarket, _altLowestPrice);
    final eqHasPrices =
        eqMarket != 'UK' &&
        eqItems.any((p) => p.isEgypt && (p.priceEgp ?? 0) > 0);
    final altHasPrices =
        altMarket != 'UK' &&
        altItems.any((p) => p.isEgypt && (p.priceEgp ?? 0) > 0);
    final type = Theme.of(context).textTheme;
    return DetailBody(
      header: _header(data),
      tabs: [
        'Clinical Info',
        'Equivalents (${eqItems.length})',
        'Alternatives (${altItems.length})',
      ],
      content: (index) {
        if (index == 0) return [SliverToBoxAdapter(child: _clinical(data))];
        if (index == 1) {
          return [
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.only(top: 4, bottom: 12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    DawaaSegmentedControl(
                      chips: true,
                      labels: _detailMarketLabels,
                      selected: eqMarket,
                      onSelect: (market) => setState(() {
                        _eqMarket = market;
                        if (market == 'UK') _eqLowestPrice = false;
                      }),
                    ),
                    if (eqHasPrices) ...[
                      const SizedBox(height: 8),
                      DawaaSegmentedControl(
                        chips: true,
                        labels: const {
                          false: 'Most Common',
                          true: 'Lowest Price',
                        },
                        selected: _eqLowestPrice,
                        onSelect: (price) =>
                            setState(() => _eqLowestPrice = price),
                      ),
                    ],
                    const SizedBox(height: 10),
                    Text(
                      _countLabel(eqItems.length, eqMarket, 'equivalent'),
                      style: type.bodySmall,
                    ),
                  ],
                ),
              ),
            ),
            RelatedProducts(
              items: eqItems,
              settings: widget.settings,
              emptyMessage: _emptyLabel(eqMarket, 'equivalents'),
            ),
          ];
        }
        return [
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.only(top: 4, bottom: 12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const _AlternativesCautionBanner(),
                  const SizedBox(height: 8),
                  DawaaSegmentedControl(
                    chips: true,
                    labels: _detailMarketLabels,
                    selected: altMarket,
                    onSelect: (market) => setState(() {
                      _altMarket = market;
                      if (market == 'UK') _altLowestPrice = false;
                    }),
                  ),
                  if (altHasPrices) ...[
                    const SizedBox(height: 8),
                    DawaaSegmentedControl(
                      chips: true,
                      labels: const {
                        false: 'Most Common',
                        true: 'Lowest Price',
                      },
                      selected: _altLowestPrice,
                      onSelect: (price) =>
                          setState(() => _altLowestPrice = price),
                    ),
                  ],
                  const SizedBox(height: 10),
                  Text(
                    'Different active ingredients within the same therapeutic group.',
                    style: type.bodySmall,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    _countLabel(altItems.length, altMarket, 'alternative'),
                    style: type.bodySmall,
                  ),
                ],
              ),
            ),
          ),
          RelatedProducts(
            items: altItems,
            settings: widget.settings,
            emptyMessage: _emptyLabel(altMarket, 'alternatives'),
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

  static const _nonSystemicRoutes = {
    'Topical',
    'Ophthalmic (Eye)',
    'Otic (Ear)',
    'Nasal',
    'Inhalation',
    'Medicated Soap',
  };
  static final _systemicDosing = RegExp(
    r'\b(?:oral|orally|tablet|tablets|capsule|capsules|by mouth|intravenous|iv|im|subcutaneous)\b',
    caseSensitive: false,
  );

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
    final activeNote = notes[_selected];
    final isCombo = data.ingredients.length > 1;
    final routeMismatch =
        _nonSystemicRoutes.contains(p.route) &&
        _systemicDosing.hasMatch(activeNote.howToTake ?? '');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (isCombo) ...[
          const _ClinicalCautionBanner(
            'Combination product — review dosing, contraindications, and interactions for all active ingredients.',
          ),
          const SizedBox(height: 8),
        ],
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
        if (isCombo)
          Padding(
            padding: const EdgeInsets.only(top: 6, bottom: 2),
            child: Text(
              'Showing monograph for: ${activeNote.ingredientName}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
        if (routeMismatch) ...[
          const SizedBox(height: 8),
          const _ClinicalCautionBanner(
            'Topical / local formulation — systemic dosing below may not apply. Verify route-specific dosing on product labeling.',
          ),
        ],
        MonographView(monograph: activeNote, showProductDosingNote: true),
      ],
    );
  }
}

class _AlternativesCautionBanner extends StatelessWidget {
  const _AlternativesCautionBanner();

  @override
  Widget build(BuildContext context) => const _ClinicalCautionBanner(
    'Therapeutic alternatives share a drug class, not identical safety profiles. Verify age limits, contraindications, and interactions before switching.',
  );
}

class _ClinicalCautionBanner extends StatelessWidget {
  const _ClinicalCautionBanner(this.message);
  final String message;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: colors.warning.background,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: colors.warningBorder),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.warning_amber_outlined,
            size: 20,
            color: colors.warning.foreground,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: type.bodySmall?.copyWith(
                color: colors.warningBody,
                height: 1.42,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
