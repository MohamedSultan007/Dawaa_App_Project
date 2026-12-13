import 'package:material_ui/material_ui.dart';

import '../data/database_service.dart';
import '../data/dosage_form.dart';
import '../data/models.dart';
import '../state/app_settings.dart';
import '../widgets/category_browser.dart';
import '../widgets/dawaa_ui.dart';
import '../widgets/dosage_form_strip.dart';
import '../widgets/ingredient_card.dart';
import '../widgets/product_card.dart';
import 'ingredient_detail_screen.dart';
import 'product_detail_screen.dart';

class SpecialtyDetailScreen extends StatefulWidget {
  const SpecialtyDetailScreen({
    super.key,
    required this.chapter,
    required this.settings,
  });
  final BnfChapter chapter;
  final AppSettings settings;

  @override
  State<SpecialtyDetailScreen> createState() => _SpecialtyDetailScreenState();
}

class _SpecialtyDetailScreenState extends State<SpecialtyDetailScreen> {
  final _db = DatabaseService.instance;
  String _market = 'EG';
  String? _section;
  String _query = '';
  bool _brands = false;

  DosageFormFilter _form = DosageFormFilter.all;
  List<DosageFormFilter>? _forms;
  int _generation = 0;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _loadForms();
  }

  @override
  void didUpdateWidget(SpecialtyDetailScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.chapter.code != oldWidget.chapter.code) {
      _brands = false;
      _query = '';
      _form = DosageFormFilter.all;
      _changeScope('EG', null);
    }
  }

  void _changeScope(String market, String? section) {
    setState(() {
      _market = market;
      _section = section;
      _forms = null;
      _failed = false;
    });
    _loadForms();
  }

  Future<void> _loadForms() async {
    final request = ++_generation;
    try {
      final forms = await _db.getAvailableDosageFormsForChapter(
        widget.chapter.code,
        sectionCode: _section,
        marketFilter: _market,
      );
      if (!mounted || request != _generation) return;
      setState(() {
        _forms = forms;
        if (!forms.contains(_form)) _form = DosageFormFilter.all;
      });
    } catch (_) {
      if (mounted && request == _generation) setState(() => _failed = true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final chapter = widget.chapter;
    return Scaffold(
      appBar: AppBar(
        toolbarHeight: MediaQuery.textScalerOf(context).scale(76),
        titleSpacing: 0,
        title: Text(
          chapter.name,
          maxLines: 3,
          overflow: TextOverflow.ellipsis,
          style: Theme.of(context).textTheme.titleMedium,
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: DawaaSegmentedControl(
              compact: true,
              labels: {'EG': 'EG', if (!chapter.isOtcChapter) 'UK': 'UK'},
              selected: _market,
              onSelect: (market) => _changeScope(market, _section),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, bounds) => Column(
            key: ValueKey(chapter.code),
            children: [
              // Leave results visible when the keyboard reduces the viewport.
              ConstrainedBox(
                constraints: BoxConstraints(maxHeight: bounds.maxHeight * .72),
                child: SingleChildScrollView(primary: false, child: _filters()),
              ),
              Expanded(child: _content()),
            ],
          ),
        ),
      ),
    );
  }

  Widget _filters() {
    final forms = _forms;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _Subgroups(
          chapterCode: widget.chapter.code,
          selected: _section,
          onSelect: (code) => _changeScope(_market, code),
        ),
        if (forms != null)
          DosageFormStrip(
            key: ValueKey((_market, _section)),
            padding: const EdgeInsets.symmetric(horizontal: 16),
            forms: forms,
            selected: _form,
            onSelect: (form) => setState(() => _form = form),
          )
        else
          const SizedBox(height: 48),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 6, 16, 10),
          child: DawaaSearchInput(
            hint: 'Filter active ingredient or brand...',
            onChanged: (value) =>
                setState(() => _query = value.trim().toLowerCase()),
          ),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: DawaaSegmentedControl(
            labels: const {false: 'Active Ingredients', true: 'Brands'},
            selected: _brands,
            onSelect: (brands) => setState(() => _brands = brands),
          ),
        ),
      ],
    );
  }

  Widget _content() {
    if (_failed) {
      return SingleChildScrollView(
        child: DawaaErrorState(
          'Could not load dosage forms.',
          onRetry: () => _changeScope(_market, _section),
        ),
      );
    }
    if (_forms == null) return const Center(child: CircularProgressIndicator());
    return DawaaFilterTransition(child: _results());
  }

  Widget _results() {
    final code = widget.chapter.code;
    // New filter generations own their own page list and scroll controller.
    final key = ValueKey((_generation, _brands, _query, _form));
    if (_brands) {
      return _PagedResults<ProductItem>(
        key: key,
        load: (offset) => _db.getProductsByChapter(
          code,
          sectionCode: _section,
          marketFilter: _market,
          dosageForm: _form,
          offset: offset,
          query: _query,
        ),
        card: (item) => ProductCard(
          product: item,
          onTap: () => _open(
            ProductDetailScreen(productId: item.id, settings: widget.settings),
          ),
        ),
      );
    }
    return _PagedResults<IngredientItem>(
      key: key,
      load: (offset) => _db.getIngredientsByChapter(
        code,
        sectionCode: _section,
        marketFilter: _market,
        dosageForm: _form,
        offset: offset,
        query: _query,
      ),
      card: (item) => IngredientCard(
        ingredient: item,
        market: _market,
        onTap: () => _open(
          IngredientDetailScreen(
            ingredientId: item.id,
            settings: widget.settings,
          ),
        ),
      ),
    );
  }

  void _open(Widget page) {
    FocusScope.of(context).unfocus();
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));
  }
}

class _Subgroups extends StatelessWidget {
  const _Subgroups({
    required this.chapterCode,
    required this.selected,
    required this.onSelect,
  });
  final String chapterCode;
  final String? selected;
  final ValueChanged<String?> onSelect;

  @override
  Widget build(BuildContext context) => CategoryLoader<List<BnfSection>>(
    load: () => DatabaseService.instance.getSections(chapterCode),
    builder: (sections) => SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: DawaaSegmentedControl<String?>(
        chips: true,
        labels: {
          null: 'All',
          for (final section in sections) section.code: section.name,
        },
        selected: selected,
        onSelect: onSelect,
      ),
    ),
  );
}

class _PagedResults<T> extends StatefulWidget {
  const _PagedResults({
    required super.key,
    required this.load,
    required this.card,
  });
  final Future<List<T>> Function(int offset) load;
  final Widget Function(T item) card;

  @override
  State<_PagedResults<T>> createState() => _PagedResultsState<T>();
}

class _PagedResultsState<T> extends State<_PagedResults<T>> {
  final _controller = ScrollController();
  final _items = <T>[];
  bool _loading = false;
  bool _more = true;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _controller.addListener(_onScroll);
    _load();
  }

  void _onScroll() {
    if (!_failed && _controller.position.extentAfter < 600) _load();
  }

  Future<void> _load() async {
    if (_loading || !_more) return;
    _loading = true;
    try {
      final page = await widget.load(_items.length);
      if (!mounted) return;
      setState(() {
        _failed = false;
        _items.addAll(page);
        _more = page.length == DatabaseService.chapterPageSize;
      });
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    } finally {
      _loading = false;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_items.isEmpty && !_more) {
      return const Center(
        child: SingleChildScrollView(
          child: DawaaEmptyState('No matches in this group'),
        ),
      );
    }
    return ListView.separated(
      controller: _controller,
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      padding: const EdgeInsets.all(16),
      itemCount: _items.length + (_more ? 1 : 0),
      separatorBuilder: (_, _) => const SizedBox(height: 10),
      itemBuilder: (context, index) {
        if (index < _items.length) return widget.card(_items[index]);
        if (_failed) {
          return DawaaErrorState('Could not load this group.', onRetry: _load);
        }
        return const Center(child: CircularProgressIndicator());
      },
    );
  }
}
