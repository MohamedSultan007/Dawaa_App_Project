import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import '../widgets/brand_mark.dart';
import '../widgets/category_browser.dart';
import '../widgets/dawaa_ui.dart';
import '../widgets/ingredient_card.dart';
import '../widgets/product_card.dart';
import '../widgets/search_dashboard.dart';
import 'categories_screen.dart';
import 'ingredient_detail_screen.dart';
import 'product_detail_screen.dart';

class SearchScreen extends StatefulWidget {
  const SearchScreen({
    super.key,
    required this.settings,
    required this.onShowCategories,
  });
  final VoidCallback onShowCategories;

  final AppSettings settings;

  @override
  State<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends State<SearchScreen> {
  final _db = DatabaseService.instance;
  final _input = TextEditingController();
  final _scroll = ScrollController();

  Timer? _timer;
  int _request = 0;
  bool _ingredients = false;
  bool _manualMarket = false;
  late String _market;
  bool _loading = false;
  bool _failed = false;
  List<ProductItem> _products = [];
  List<IngredientItem> _ingredientsFound = [];
  List<int> _bookmarkIds = [];
  List<int> _recentIds = [];
  Future<List<ProductItem>>? _bookmarks;
  Future<List<ProductItem>>? _recents;

  @override
  void initState() {
    super.initState();
    _market = widget.settings.defaultMarket;
    widget.settings.addListener(_settingsChanged);
    _loadSaved();
  }

  @override
  void didUpdateWidget(SearchScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.settings != widget.settings) {
      oldWidget.settings.removeListener(_settingsChanged);
      widget.settings.addListener(_settingsChanged);
      _settingsChanged();
    }
  }

  void _loadSaved() {
    final bookmarks = widget.settings.bookmarks;
    final recents = widget.settings.recents;
    if (!listEquals(_bookmarkIds, bookmarks)) {
      _bookmarkIds = bookmarks;
      _bookmarks = bookmarks.isEmpty ? null : _db.getProductsByIds(bookmarks);
    }
    if (!listEquals(_recentIds, recents)) {
      _recentIds = recents;
      _recents = recents.isEmpty ? null : _db.getProductsByIds(recents);
    }
  }

  void _settingsChanged() {
    setState(_loadSaved);
    if (!_manualMarket && _market != widget.settings.defaultMarket) {
      _market = widget.settings.defaultMarket;
      if (!_ingredients) _search();
    }
  }

  @override
  void dispose() {
    widget.settings.removeListener(_settingsChanged);
    _timer?.cancel();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _search({bool debounce = false}) {
    _timer?.cancel();
    final request = ++_request;
    final query = _input.text.trim();
    if (_scroll.hasClients) _scroll.jumpTo(0);
    setState(() {
      _loading = query.isNotEmpty;
      _failed = false;
      _products = [];
      _ingredientsFound = [];
    });
    if (query.isEmpty) return;
    if (debounce) {
      _timer = Timer(
        const Duration(milliseconds: 180),
        () => _fetch(query, request),
      );
    } else {
      _fetch(query, request);
    }
  }

  Future<void> _fetch(String query, int request) async {
    try {
      if (_ingredients) {
        final items = await _db.searchIngredients(query);
        if (!mounted || request != _request) return;
        _ingredientsFound = items;
      } else {
        final items = await _db.searchProducts(query, marketFilter: _market);
        if (!mounted || request != _request) return;
        _products = items;
      }
      setState(() => _loading = false);
    } catch (_) {
      if (!mounted || request != _request) return;
      setState(() {
        _loading = false;
        _failed = true;
      });
    }
  }

  void _lookup(String name) {
    FocusScope.of(context).unfocus();
    _input.value = TextEditingValue(
      text: name,
      selection: TextSelection.collapsed(offset: name.length),
    );
    _search();
  }

  Future<void> _saveHistory(Future<void> action) async {
    try {
      await action;
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Could not update local history.')),
        );
      }
    }
  }

  void _recordSearch() {
    if (_input.text.trim().isNotEmpty) {
      _saveHistory(widget.settings.recordSearch(_input.text));
    }
  }

  void _openProduct(ProductItem product) {
    _recordSearch();
    FocusScope.of(context).unfocus();
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ProductDetailScreen(
          productId: product.id,
          settings: widget.settings,
        ),
      ),
    );
  }

  void _openIngredient(IngredientItem item) {
    _recordSearch();
    FocusScope.of(context).unfocus();
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => IngredientDetailScreen(
          ingredientId: item.id,
          settings: widget.settings,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    final dark = Theme.of(context).brightness == Brightness.dark;
    final base = dark ? const Color(0xFF12263A) : const Color(0xFF0284C7);
    return CustomScrollView(
      controller: _scroll,
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      slivers: [
        _HomeHeader(settings: widget.settings, base: base, dark: dark),
        PinnedHeaderSliver(
          child: Stack(
            children: [
              Positioned.fill(child: ColoredBox(color: colors.canvas)),
              Positioned.fill(
                bottom: 32,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: base,
                    borderRadius: const BorderRadius.vertical(
                      bottom: Radius.circular(24),
                    ),
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
                child: DawaaSearchInput(
                  controller: _input,
                  elevated: true,
                  hint: 'Search trade name or active ingredient...',
                  onChanged: (_) => _search(debounce: true),
                  onSubmitted: (_) {
                    _recordSearch();
                    _search();
                  },
                ),
              ),
            ],
          ),
        ),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
          sliver: SliverMainAxisGroup(
            slivers: [
              SliverToBoxAdapter(child: _filters()),
              if (_input.text.trim().isEmpty)
                ..._dashboard()
              else
                _results(type),
            ],
          ),
        ),
      ],
    );
  }

  List<Widget> _dashboard() => [
    if (widget.settings.recentSearches.isNotEmpty)
      SliverToBoxAdapter(
        child: RecentSearches(
          searches: widget.settings.recentSearches,
          onClear: () => _saveHistory(widget.settings.clearRecentSearches()),
          onLookup: _lookup,
        ),
      ),
    SliverToBoxAdapter(
      child: Column(
        children: [
          DawaaSectionHeader(
            'Clinical Specialties',
            trailing: TextButton(
              onPressed: widget.onShowCategories,
              child: const Text('All'),
            ),
          ),
          CategoryLoader<List<BnfChapter>>(
            load: _db.getChapters,
            builder: (chapters) => SpecialtyGrid(
              chapters: chapters.take(8).toList(),
              settings: widget.settings,
              compact: true,
            ),
          ),
        ],
      ),
    ),
    SliverToBoxAdapter(
      child: Padding(
        padding: const EdgeInsets.only(top: 22),
        child: QuickLookups(onLookup: _lookup),
      ),
    ),
    if (_bookmarks != null)
      SavedProducts(
        title: 'Bookmarked',
        products: _bookmarks!,
        onOpen: _openProduct,
      ),
    if (_recents != null)
      SavedProducts(
        title: 'Recently Viewed',
        products: _recents!,
        onOpen: _openProduct,
        onClear: () => _saveHistory(widget.settings.clearRecents()),
      ),
  ];

  Widget _filters() => Padding(
    padding: const EdgeInsets.only(bottom: 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        DawaaSegmentedControl(
          labels: const {false: 'Products', true: 'Ingredients'},
          selected: _ingredients,
          onSelect: (mode) {
            _ingredients = mode;
            _search();
          },
        ),
        if (!_ingredients)
          Padding(
            padding: const EdgeInsets.only(top: 10),
            child: DawaaSegmentedControl(
              chips: true,
              labels: marketLabels,
              selected: _market,
              onSelect: (market) {
                _manualMarket = true;
                _market = market;
                _search();
              },
            ),
          ),
      ],
    ),
  );

  Widget _results(TextTheme type) {
    if (_loading) {
      return const SliverToBoxAdapter(
        child: LinearProgressIndicator(minHeight: 2),
      );
    }
    final count = _ingredients ? _ingredientsFound.length : _products.length;
    if (_failed || count == 0) {
      return SliverToBoxAdapter(
        child: _failed
            ? DawaaErrorState('Search unavailable', onRetry: _search)
            : DawaaEmptyState(
                'No matching medicines found',
                hint: _ingredients
                    ? 'Try a different generic name.'
                    : 'Try a generic name or switch the market filter.',
              ),
      );
    }
    final noun = _ingredients ? 'ingredient' : 'result';
    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Text(
              '$count $noun${count == 1 ? '' : 's'}',
              style: type.bodySmall,
            ),
          ),
        ),
        SliverList.separated(
          itemCount: count,
          separatorBuilder: (_, _) => const SizedBox(height: 10),
          itemBuilder: (context, index) {
            if (_ingredients) {
              final item = _ingredientsFound[index];
              return IngredientCard(
                ingredient: item,
                onTap: () => _openIngredient(item),
              );
            }
            final product = _products[index];
            return ProductCard(
              product: product,
              onTap: () => _openProduct(product),
            );
          },
        ),
      ],
    );
  }
}

class _SkyCross extends StatelessWidget {
  const _SkyCross({required this.size});
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Transform.rotate(
      angle: .22,
      child: Icon(
        Icons.add_outlined,
        size: size,
        color: const Color(0x24FFFFFF),
      ),
    ),
  );
}

class _HomeHeader extends StatelessWidget {
  const _HomeHeader({
    required this.settings,
    required this.base,
    required this.dark,
  });
  final AppSettings settings;
  final Color base;
  final bool dark;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return SliverToBoxAdapter(
      child: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: dark
                ? [const Color(0xFF16324A), base]
                : [const Color(0xFF38BDF8), colors.sky, base],
          ),
        ),
        child: Stack(
          children: [
            const Positioned(top: -16, right: 76, child: _SkyCross(size: 76)),
            const Positioned(top: 28, right: 164, child: _SkyCross(size: 21)),
            const Positioned(bottom: 6, right: -9, child: _SkyCross(size: 42)),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 14, 16, 6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const BrandMark(size: 40),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          'Dawaa',
                          style: type.headlineLarge?.copyWith(
                            color: Colors.white,
                          ),
                        ),
                      ),
                      _ThemeToggle(settings: settings, dark: dark),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Your fast clinical guide to active ingredients, brands, and safe alternatives.',
                    style: type.bodyMedium?.copyWith(color: Colors.white),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ThemeToggle extends StatelessWidget {
  const _ThemeToggle({required this.settings, required this.dark});
  final AppSettings settings;
  final bool dark;

  @override
  Widget build(BuildContext context) => IconButton(
    tooltip: dark ? 'Switch to light mode' : 'Switch to dark mode',
    style: IconButton.styleFrom(
      backgroundColor: Colors.white.withValues(alpha: .18),
      foregroundColor: Colors.white,
    ),
    icon: Icon(dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
    onPressed: () async {
      HapticFeedback.selectionClick();
      try {
        await settings.setThemeMode(dark ? ThemeMode.light : ThemeMode.dark);
      } catch (_) {
        if (context.mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('Could not save theme.')),
          );
        }
      }
    },
  );
}
