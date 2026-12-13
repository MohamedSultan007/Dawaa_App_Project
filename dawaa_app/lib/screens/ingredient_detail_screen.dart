import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/dosage_form.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../widgets/dawaa_ui.dart';
import '../widgets/detail_body.dart';
import '../widgets/dosage_form_strip.dart';
import '../widgets/ingredient_card.dart';
import '../widgets/monograph_view.dart';

class IngredientDetailScreen extends StatefulWidget {
  const IngredientDetailScreen({
    super.key,
    required this.ingredientId,
    required this.settings,
  });
  final int ingredientId;
  final AppSettings settings;

  @override
  State<IngredientDetailScreen> createState() => _IngredientDetailScreenState();
}

class _IngredientDetailScreenState extends State<IngredientDetailScreen> {
  Future<IngredientDetailData?> _load() => DatabaseService.instance
      .getIngredientDetail(widget.ingredientId, includeAll: true);
  late Future<IngredientDetailData?> _detail = _load();

  @override
  void didUpdateWidget(IngredientDetailScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.ingredientId != oldWidget.ingredientId) _detail = _load();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Active ingredient')),
    body: FutureBuilder<IngredientDetailData?>(
      future: _detail,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return DawaaErrorState(
            'Could not load this ingredient.',
            onRetry: () => setState(() => _detail = _load()),
          );
        }
        final data = snapshot.data;
        if (data == null) {
          return const Center(child: DawaaEmptyState('Ingredient unavailable'));
        }
        return _content(data);
      },
    ),
  );

  Widget _content(IngredientDetailData data) {
    final ingredient = data.ingredient;
    final m = data.monograph;
    final code = ingredient.bnfParagraphCode;
    final group = data.egProducts
        .followedBy(data.ukProducts)
        .where((p) => p.bnfParagraphCode == code)
        .firstOrNull;
    final name = group?.paragraphName ?? ingredient.drugClass ?? code;
    return DetailBody(
      header: IngredientCard(
        ingredient: ingredient,
        detail: true,
        breadcrumb: code == null
            ? null
            : BnfLink(
                code: code,
                name: name ?? code,
                chapter: group?.chapterName,
                section: group?.sectionName,
                settings: widget.settings,
              ),
      ),
      tabs: [
        'Clinical Info',
        'Egypt (${data.egProducts.length})',
        'UK (${data.ukProducts.length})',
      ],
      content: (index) => [
        if (index == 0)
          SliverToBoxAdapter(
            child: m != null && m.hasAnyContent
                ? MonographView(monograph: m)
                : MonographUnavailableCard(
                    drugClass: ingredient.drugClass,
                    bnfCategory: name,
                  ),
          )
        else
          _BrandList(
            key: ObjectKey(index == 1 ? data.egProducts : data.ukProducts),
            products: index == 1 ? data.egProducts : data.ukProducts,
            egypt: index == 1,
            settings: widget.settings,
          ),
      ],
    );
  }
}

class _BrandList extends StatefulWidget {
  const _BrandList({
    required super.key,
    required this.products,
    required this.egypt,
    required this.settings,
  });

  final List<ProductItem> products;
  final bool egypt;
  final AppSettings settings;

  @override
  State<_BrandList> createState() => _BrandListState();
}

class _BrandListState extends State<_BrandList> {
  String _query = '';
  DosageFormFilter _form = DosageFormFilter.all;
  final _classifications = <int, Set<DosageFormFilter>>{};
  late final List<DosageFormFilter> _available;
  late List<ProductItem> _matches;

  @override
  void initState() {
    super.initState();
    _matches = widget.products;
    final available = {DosageFormFilter.all};
    for (final product in widget.products) {
      final forms = classifyProductDosageForm(product);
      _classifications[product.id] = forms;
      available.addAll(forms);
    }
    _available = DosageFormFilter.values.where(available.contains).toList();
  }

  void _update({String? query, DosageFormFilter? form, bool? lowestPrice}) {
    setState(() {
      _query = query ?? _query;
      _form = form ?? _form;
      _lowestPrice = lowestPrice ?? _lowestPrice;
      _matches = _filter();
    });
  }

  bool _lowestPrice = false;

  // Match "5mg" and "5 mg" alike, keeping decimal strengths intact.
  static final _digit = RegExp(r'[0-9]');
  static final _token = RegExp(r'[a-z]+|[0-9]+(?:\.[0-9]+)?');
  static final _strength = RegExp(r'([0-9]) (mcg|mg|ml|g|iu)\b');
  static String _normalize(String value) {
    final words = _token
        .allMatches(value.toLowerCase())
        .map((match) => match[0]!)
        .join(' ');
    return words.replaceAllMapped(
      _strength,
      (match) => '${match[1]}${match[2]}',
    );
  }

  late final _searchText = {
    for (final product in widget.products)
      product.id:
          ' ${_normalize('${product.tradeName} ${product.route ?? ''}')} ',
  };

  late final _byPrice = [...widget.products]
    ..sort((a, b) {
      final priceA = a.priceEgp ?? double.infinity;
      final priceB = b.priceEgp ?? double.infinity;
      final comparison = priceA.compareTo(priceB);
      if (comparison != 0) return comparison;
      return a.tradeName.compareTo(b.tradeName);
    });

  List<ProductItem> _filter() {
    final products = _lowestPrice ? _byPrice : widget.products;
    final query = _normalize(_query);
    if (query.isEmpty && _form == DosageFormFilter.all) return products;
    final tokens = query.split(' ').map((token) {
      // A strength must start at a word boundary, so 5 mg won't match 15 mg.
      if (token.startsWith(_digit)) {
        return double.tryParse(token) != null ? ' $token' : ' $token ';
      }
      return token;
    }).toList();
    return products.where((product) {
      if (_form != DosageFormFilter.all &&
          !_classifications[product.id]!.contains(_form)) {
        return false;
      }
      if (query.isEmpty) return true;
      final text = _searchText[product.id]!;
      return tokens.every(text.contains);
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.only(top: 4, bottom: 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                DawaaSearchInput(
                  hint: 'Search brand, strength, or dosage form...',
                  onChanged: (query) => _update(query: query),
                ),
                if (_available.length >= 3)
                  DosageFormStrip(
                    forms: _available,
                    selected: _form,
                    onSelect: (form) => _update(form: form),
                  ),
                if (widget.egypt) ...[
                  const SizedBox(height: 8),
                  DawaaSegmentedControl(
                    chips: true,
                    labels: const {false: 'Most Common', true: 'Lowest Price'},
                    selected: _lowestPrice,
                    onSelect: (price) => _update(lowestPrice: price),
                  ),
                ],
              ],
            ),
          ),
        ),
        RelatedProducts(
          items: _matches,
          settings: widget.settings,
          emptyMessage: widget.products.isEmpty
              ? 'No products in this market.'
              : 'No matching brands found.',
        ),
      ],
    );
  }
}
