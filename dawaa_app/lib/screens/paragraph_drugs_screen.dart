import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../widgets/category_browser.dart';
import '../widgets/dawaa_ui.dart';
import '../widgets/ingredient_card.dart';
import '../widgets/product_card.dart';
import 'ingredient_detail_screen.dart';
import 'product_detail_screen.dart';

typedef _Group = ({
  List<ProductItem> products,
  List<IngredientItem> ingredients,
});

class ParagraphDrugsScreen extends StatelessWidget {
  const ParagraphDrugsScreen({
    super.key,
    required this.paragraphCode,
    required this.paragraphName,
    this.chapterName,
    this.sectionName,
    required this.settings,
  });

  final String paragraphCode;
  final String paragraphName;
  final String? chapterName;
  final String? sectionName;
  final AppSettings settings;

  Future<_Group> _load() async {
    final db = DatabaseService.instance;
    final code = paragraphCode;
    final (products, ingredients) = await (
      db.getProductsByParagraph(code, marketFilter: 'ALL', limit: null),
      db.getIngredientsByParagraph(code),
    ).wait;
    return (products: products, ingredients: ingredients);
  }

  @override
  Widget build(BuildContext context) {
    final breadcrumb = [
      chapterName,
      sectionName,
    ].whereType<String>().where((name) => name.trim().isNotEmpty).join(' > ');
    return Scaffold(
      appBar: categoryAppBar(context, paragraphName, breadcrumb),
      body: SafeArea(
        child: CategoryLoader<_Group>(
          key: ValueKey(paragraphCode),
          load: _load,
          builder: (group) => _GroupResults(group: group, settings: settings),
        ),
      ),
    );
  }
}

class _GroupResults extends StatefulWidget {
  const _GroupResults({required this.group, required this.settings});
  final _Group group;
  final AppSettings settings;

  @override
  State<_GroupResults> createState() => _GroupResultsState();
}

class _GroupResultsState extends State<_GroupResults> {
  static const _filters = {...marketLabels, 'ingredients': 'Ingredients'};
  late String _selected;
  late _Group _filtered;
  String _query = '';

  @override
  void initState() {
    super.initState();
    final market = widget.settings.defaultMarket;
    _selected = widget.group.products.any((p) => p.market == market)
        ? market
        : 'ALL';
    _filtered = _filter();
  }

  void _update({String? selected, String? query}) {
    setState(() {
      _selected = selected ?? _selected;
      _query = query ?? _query;
      _filtered = _filter();
    });
  }

  void _openProduct(ProductItem product) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ProductDetailScreen(
          productId: product.id,
          settings: widget.settings,
        ),
      ),
    );
  }

  bool _matches(String? value) =>
      value?.toLowerCase().contains(_query) ?? false;

  _Group _filter() {
    final group = widget.group;
    final selected = _selected;
    final ingredients = selected == 'ingredients';
    final products = ingredients
        ? const <ProductItem>[]
        : group.products
              .where(
                (p) =>
                    (selected == 'ALL' || p.market == selected) &&
                    (_matches(p.tradeName) || _matches(p.scientificName)),
              )
              .toList();
    final items = ingredients
        ? group.ingredients
              .where(
                (i) => _matches(i.displayName) || _matches(i.canonicalName),
              )
              .toList()
        : const <IngredientItem>[];
    return (products: products, ingredients: items);
  }

  @override
  Widget build(BuildContext context) {
    final ingredients = _selected == 'ingredients';
    final products = _filtered.products;
    final items = _filtered.ingredients;
    final count = ingredients ? items.length : products.length;
    final noun = ingredients ? 'active ingredient' : 'product';
    final label = count == 1 ? noun : '${noun}s';
    return CustomScrollView(
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      slivers: [
        SliverToBoxAdapter(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            scrollDirection: Axis.horizontal,
            child: DawaaSegmentedControl(
              chips: true,
              labels: _filters,
              selected: _selected,
              onSelect: (value) => _update(selected: value),
            ),
          ),
        ),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 24),
          sliver: SliverMainAxisGroup(
            slivers: [
              SliverToBoxAdapter(
                child: DawaaSearchInput(
                  hint: 'Filter in this group...',
                  onChanged: (value) =>
                      _update(query: value.trim().toLowerCase()),
                ),
              ),
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 12),
                  child: Text(
                    '$count $label',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              ),
              if (count == 0)
                SliverToBoxAdapter(
                  child: DawaaEmptyState('No matching $label found'),
                )
              else
                SliverList.separated(
                  itemCount: count,
                  separatorBuilder: (_, _) => const SizedBox(height: 10),
                  itemBuilder: (context, index) {
                    if (!ingredients) {
                      final product = products[index];
                      return ProductCard(
                        product: product,
                        onTap: () => _openProduct(product),
                      );
                    }
                    final item = items[index];
                    return IngredientCard(
                      ingredient: item,
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute<void>(
                          builder: (_) => IngredientDetailScreen(
                            ingredientId: item.id,
                            settings: widget.settings,
                          ),
                        ),
                      ),
                    );
                  },
                ),
            ],
          ),
        ),
      ],
    );
  }
}
