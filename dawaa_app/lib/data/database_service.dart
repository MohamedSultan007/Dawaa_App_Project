import 'dart:io';
import 'dart:isolate';

import 'package:flutter/services.dart';
import 'package:path/path.dart' as path;
import 'package:sqflite/sqflite.dart';

import 'dosage_form.dart';
import 'models.dart';

class DatabaseService {
  DatabaseService._();

  static final instance = DatabaseService._();
  static const chapterPageSize = 60;

  Database? _database;
  Future<void>? _opening;
  Future<void>? _closing;

  Database get _db =>
      _database ?? (throw StateError('Initialize the database first.'));

  Future<void> init({void Function()? onExtracting}) =>
      _initialize(() => _openBundled(onExtracting));

  Future<void> initWithPath(String dbPath) =>
      _initialize(() => _openReadOnly(dbPath));

  Future<void> _initialize(Future<Database> Function() open) {
    final closing = _closing;
    if (closing != null) return closing.then((_) => _initialize(open));
    if (_database != null) return Future.value();
    return _opening ??= _connect(open);
  }

  Future<void> _connect(Future<Database> Function() open) async {
    try {
      _database = await open();
    } finally {
      _opening = null;
    }
  }

  Future<void> close() => _closing ??= _disconnect();

  Future<void> _disconnect() async {
    try {
      await _opening;
      await _database?.close();
      _database = null;
      _cache.clear();
    } finally {
      _closing = null;
    }
  }

  Future<Database> _openReadOnly(String filePath) async {
    final db = await openDatabase(
      filePath,
      readOnly: true,
      singleInstance: false,
    );
    try {
      await db.rawQuery(
        'SELECT trade_name_lc, popularity_score FROM products LIMIT 1',
      );
      await db.rawQuery('SELECT keywords_json FROM monographs LIMIT 1');
      return db;
    } catch (_) {
      await db.close();
      rethrow;
    }
  }

  Future<Database> _openBundled(void Function()? onExtracting) async {
    final directory = await getDatabasesPath();
    for (final version in [1, 2, 3]) {
      final old = File(path.join(directory, 'dawaa_en_v$version.db'));
      if (await old.exists()) await old.delete();
    }
    final file = File(path.join(directory, 'dawaa_en_v4.db'));
    if (await file.exists() && await file.length() > 10 * 1024 * 1024) {
      try {
        return await _openReadOnly(file.path);
      } on DatabaseException {
        // Replace an unreadable cache from the packaged copy.
      }
    }

    onExtracting?.call();
    await file.parent.create(recursive: true);
    final data = await rootBundle.load('assets/db/dawaa_en.db.gz');
    final bytes = data.buffer.asUint8List(
      data.offsetInBytes,
      data.lengthInBytes,
    );
    final decoded = await Isolate.run(() => gzip.decode(bytes));
    final temporary = File('${file.path}.tmp');
    try {
      await temporary.writeAsBytes(decoded, flush: true);
      await temporary.rename(file.path);
    } finally {
      if (await temporary.exists()) await temporary.delete();
    }
    return _openReadOnly(file.path);
  }

  static final _token = RegExp(r'[a-z0-9]+');

  static const _products = '''
    SELECT p.*, c.name AS chapter_name, s.name AS section_name,
           b.name AS paragraph_name
    FROM products p
    JOIN bnf_chapters c ON c.code = p.bnf_chapter_code
    JOIN bnf_sections s ON s.code = p.bnf_section_code
    JOIN bnf_paragraphs b ON b.code = p.bnf_paragraph_code
  ''';

  static const _ingredients = '''
    SELECT i.*, i.eg_product_count + i.uk_product_count AS product_count
    FROM ingredients i
  ''';

  static const _monographs = '''
    SELECT m.*, i.display_name AS ingredient_name
    FROM monographs m JOIN ingredients i ON i.id = m.ingredient_id
  ''';

  static const _ingredientOrder =
      'ORDER BY i.popularity_score DESC, i.has_monograph DESC, product_count DESC, i.display_name ASC';
  static const _brandOrder =
      'p.popularity_score DESC, CASE WHEN p.price_egp IS NULL THEN 1 ELSE 0 END, '
      'p.price_egp ASC, p.trade_name ASC, p.id ASC';

  Future<List<ProductItem>> _productRows(String sql, List<Object?> args) async {
    final rows = await _db.rawQuery(sql, args);
    return rows.map(ProductItem.fromMap).toList();
  }

  Future<List<IngredientItem>> _ingredientRows(
    String sql,
    List<Object?> args,
  ) async {
    final rows = await _db.rawQuery(sql, args);
    return rows.map(IngredientItem.fromMap).toList();
  }

  // Cache in-flight requests too, so Home and Categories share the same read.
  static const _maxEntries = 48;
  static const _maxCachedRows = 200;
  final _cache = <Record, Object>{};

  Future<List<T>> _cached<T extends Object>(
    Record key,
    Future<List<T>> Function() load,
  ) {
    final hit = _cache.remove(key);
    if (hit != null) {
      _cache[key] = hit;
      if (hit is List<T>) return Future.value(hit);
      return hit as Future<List<T>>;
    }
    if (_cache.length >= _maxEntries) _cache.remove(_cache.keys.first);
    final result = load().then((rows) => List<T>.unmodifiable(rows));
    _cache[key] = result;
    result.then<void>(
      (rows) {
        if (!identical(_cache[key], result)) return;
        if (rows.length > _maxCachedRows) {
          _cache.remove(key);
        } else {
          _cache[key] = rows;
        }
      },
      onError: (Object error, StackTrace trace) {
        if (identical(_cache[key], result)) _cache.remove(key);
      },
    );
    return result;
  }

  static List<String> _tokens(String text) => _token
      .allMatches(text.toLowerCase())
      .map((match) => match[0]!)
      .toSet()
      .toList();

  static String _conditions(List<String> tokens, String predicate) =>
      List.filled(tokens.length, predicate).join(' AND ');

  static List<String> _patterns(List<String> tokens) => [
    for (final token in tokens) ...['%$token%', '%$token%'],
  ];

  Future<List<ProductItem>> searchProducts(
    String query, {
    String marketFilter = 'EG',
    int limit = 50,
  }) => _cached((
    'searchProducts',
    query,
    marketFilter,
    limit,
  ), () => _searchProducts(query, marketFilter, limit));

  Future<List<ProductItem>> _searchProducts(
    String query,
    String marketFilter,
    int limit,
  ) async {
    final tokens = _tokens(query);
    if (tokens.isEmpty || tokens.length > 400 || limit <= 0) return [];
    final size = limit.clamp(1, 50);
    final prefix = query
        .trim()
        .toLowerCase()
        .replaceAll('!', '!!')
        .replaceAll('%', '!%')
        .replaceAll('_', '!_');
    final where = _conditions(
      tokens,
      '(p.trade_name_lc LIKE ? OR p.scientific_name_lc LIKE ?)',
    );
    final market = marketFilter == 'ALL' ? '' : 'AND p.market = ?';
    final args = [
      ..._patterns(tokens),
      if (marketFilter != 'ALL') marketFilter,
    ];

    // Binary GLOB ranges use the lowercase indexes. Only scan for interior
    // matches when the prefix results do not already fill the page.
    if (prefix.startsWith(tokens.first)) {
      final range = '${tokens.first}*';
      final hits = await _productRows(
        """
        $_products
        WHERE (p.trade_name_lc GLOB ? OR p.scientific_name_lc GLOB ?)
          AND $where $market
          AND (p.trade_name_lc LIKE ? ESCAPE '!' OR p.scientific_name_lc LIKE ? ESCAPE '!')
        ORDER BY p.trade_name_lc LIKE ? ESCAPE '!' DESC, p.popularity_score DESC, p.trade_name
        LIMIT ?
      """,
        [range, range, ...args, '$prefix%', '$prefix%', '$prefix%', size],
      );
      if (hits.length == size) return hits;
    }
    return _productRows(
      """
      $_products WHERE $where $market
      ORDER BY CASE WHEN p.trade_name_lc LIKE ? ESCAPE '!' THEN 0
                    WHEN p.scientific_name_lc LIKE ? ESCAPE '!' THEN 1 ELSE 2 END,
               p.popularity_score DESC, p.trade_name ASC LIMIT ?
    """,
      [...args, '$prefix%', '$prefix%', size],
    );
  }

  Future<List<IngredientItem>> searchIngredients(
    String query, {
    int limit = 50,
  }) => _cached((
    'searchIngredients',
    query,
    limit,
  ), () => _searchIngredients(query, limit));

  Future<List<IngredientItem>> _searchIngredients(
    String query,
    int limit,
  ) async {
    final tokens = _tokens(query);
    if (tokens.isEmpty || tokens.length > 400 || limit <= 0) return [];
    final where = _conditions(
      tokens,
      '(i.display_name_lc LIKE ? OR i.canonical_name LIKE ?)',
    );
    final size = limit.clamp(1, 50);
    final prefix = tokens.join(' ');
    final patterns = _patterns(tokens);
    const order = """
      ORDER BY CASE WHEN i.display_name_lc LIKE ? THEN 0 WHEN i.canonical_name LIKE ? THEN 1 ELSE 2 END,
               i.popularity_score DESC, i.display_name LIMIT ?
    """;
    final hits = await _ingredientRows(
      """
      $_ingredients WHERE (i.display_name_lc GLOB ? OR i.canonical_name GLOB ?)
        AND $where $order
    """,
      ['$prefix*', '$prefix*', ...patterns, '$prefix%', '$prefix%', size],
    );
    if (hits.length == size) return hits;
    return _ingredientRows('$_ingredients WHERE $where $order', [
      ...patterns,
      '$prefix%',
      '$prefix%',
      size,
    ]);
  }

  Future<List<BnfChapter>> getChapters() => _cached(('chapters',), () async {
    final rows = await _db.query('bnf_chapters', orderBy: 'display_order ASC');
    return rows.map(BnfChapter.fromMap).toList();
  });

  Future<List<BnfSection>> getSections(String chapterCode) =>
      _cached(('sections', chapterCode), () async {
        final rows = await _db.query(
          'bnf_sections',
          where: 'chapter_code = ?',
          whereArgs: [chapterCode],
          orderBy: 'display_order ASC',
        );
        return rows.map(BnfSection.fromMap).toList();
      });

  Future<List<DosageFormFilter>> getAvailableDosageFormsForChapter(
    String chapterCode, {
    String? sectionCode,
    String marketFilter = 'EG',
  }) => _cached(('forms', chapterCode, sectionCode, marketFilter), () async {
    final scope = [
      'p.bnf_chapter_code = ?',
      if (sectionCode != null) 'p.bnf_section_code = ?',
      if (marketFilter != 'ALL') 'p.market = ?',
    ].join(' AND ');
    // One round trip, with each indexed probe stopping at its first hit.
    final probes = <String>[];
    final args = <String>[];
    for (final form in DosageFormFilter.values.skip(1)) {
      final predicate = form.predicate;
      probes.add(
        'EXISTS (SELECT 1 FROM products p WHERE $scope AND ${predicate.sql}) AS ${form.name}',
      );
      args.addAll([
        chapterCode,
        ?sectionCode,
        if (marketFilter != 'ALL') marketFilter,
        ...predicate.args,
      ]);
    }
    final row = (await _db.rawQuery(
      'SELECT ${probes.join(', ')}',
      args,
    )).single;
    return [
      DosageFormFilter.all,
      for (final form in DosageFormFilter.values.skip(1))
        if (row[form.name] == 1) form,
    ];
  });

  Future<List<ProductItem>> getProductsByChapter(
    String chapterCode, {
    String? sectionCode,
    String marketFilter = 'EG',
    int limit = chapterPageSize,
    int offset = 0,
    String query = '',
    DosageFormFilter dosageForm = DosageFormFilter.all,
  }) {
    final form = dosageForm.predicate;
    final tokens = _tokens(query);
    if (tokens.length > 400 || limit <= 0) return Future.value([]);
    final where = [
      'p.bnf_chapter_code = ?',
      if (sectionCode != null) 'p.bnf_section_code = ?',
      if (marketFilter != 'ALL') 'p.market = ?',
      if (dosageForm != DosageFormFilter.all) form.sql,
      if (tokens.isNotEmpty)
        _conditions(
          tokens,
          '(p.trade_name_lc LIKE ? OR p.scientific_name_lc LIKE ?)',
        ),
    ].join(' AND ');
    return _cached(
      (
        'products',
        chapterCode,
        sectionCode,
        marketFilter,
        limit,
        offset,
        tokens.join(' '),
        dosageForm,
      ),
      () => _productRows(
        """
        $_products WHERE $where
        ORDER BY p.popularity_score DESC, p.trade_name ASC, p.id LIMIT ? OFFSET ?
      """,
        [
          chapterCode,
          ?sectionCode,
          if (marketFilter != 'ALL') marketFilter,
          ...form.args,
          ..._patterns(tokens),
          limit,
          offset,
        ],
      ),
    );
  }

  Future<List<IngredientItem>> getIngredientsByChapter(
    String chapterCode, {
    String? sectionCode,
    String marketFilter = 'EG',
    int limit = chapterPageSize,
    int offset = 0,
    String query = '',
    DosageFormFilter dosageForm = DosageFormFilter.all,
  }) {
    final form = dosageForm.predicate;
    final tokens = _tokens(query);
    if (tokens.length > 230 || limit <= 0) return Future.value([]);
    final where = [
      'i.bnf_chapter_code = ?',
      if (sectionCode != null) 'i.bnf_section_code = ?',
      if (marketFilter == 'EG') 'i.eg_product_count > 0',
      if (marketFilter == 'UK') 'i.uk_product_count > 0',
      if (dosageForm != DosageFormFilter.all)
        """EXISTS (SELECT 1 FROM product_ingredients pi
          JOIN products p ON p.id = pi.product_id
          WHERE pi.ingredient_id = i.id
          ${marketFilter == 'ALL' ? '' : 'AND p.market = ?'}
          AND ${form.sql})""",
      if (tokens.isNotEmpty)
        _conditions(
          tokens,
          """(i.display_name_lc LIKE ? OR i.canonical_name LIKE ? OR EXISTS (
        SELECT 1 FROM product_ingredients pi JOIN products p ON p.id = pi.product_id
        WHERE pi.ingredient_id = i.id AND p.trade_name_lc LIKE ?
        ${marketFilter == 'ALL' ? '' : 'AND p.market = ?'}
      ))""",
        ),
    ].join(' AND ');
    return _cached(
      (
        'ingredients',
        chapterCode,
        sectionCode,
        marketFilter,
        limit,
        offset,
        tokens.join(' '),
        dosageForm,
      ),
      () => _ingredientRows(
        """
        $_ingredients WHERE $where
        ORDER BY i.popularity_score DESC, i.eg_product_count DESC, i.display_name ASC, i.id LIMIT ? OFFSET ?
      """,
        [
          chapterCode,
          ?sectionCode,
          if (dosageForm != DosageFormFilter.all && marketFilter != 'ALL')
            marketFilter,
          ...form.args,
          for (final token in tokens) ...[
            '%$token%',
            '%$token%',
            '%$token%',
            if (marketFilter != 'ALL') marketFilter,
          ],
          limit,
          offset,
        ],
      ),
    );
  }

  Future<List<BnfParagraph>> getParagraphs(String sectionCode) async {
    final rows = await _db.query(
      'bnf_paragraphs',
      where: 'section_code = ?',
      whereArgs: [sectionCode],
      orderBy: 'code',
    );
    return rows.map(BnfParagraph.fromMap).toList();
  }

  /// Pass a null limit to load the full group for local filtering.
  Future<List<ProductItem>> getProductsByParagraph(
    String paragraphCode, {
    String marketFilter = 'ALL',
    int? limit = 200,
  }) => _productRows(
    '''
    $_products
    WHERE p.bnf_paragraph_code = ? AND (? = 'ALL' OR p.market = ?)
    ORDER BY p.popularity_score DESC, p.trade_name ASC, p.id ASC LIMIT ?
  ''',
    [
      paragraphCode,
      marketFilter,
      marketFilter,
      limit == null ? -1 : (limit < 0 ? 0 : limit),
    ],
  );

  Future<List<IngredientItem>> getIngredientsByParagraph(
    String paragraphCode,
  ) => _ingredientRows(
    '''
        $_ingredients WHERE i.bnf_paragraph_code = ? $_ingredientOrder
      ''',
    [paragraphCode],
  );

  Future<List<ProductItem>> _equivalents(
    int id,
    String market,
    int limit, {
    int? exactCount,
  }) => _productRows(
    '''
        $_products
        JOIN (
          SELECT candidate.product_id, COUNT(*) AS shared_count
          FROM product_ingredients original
          JOIN product_ingredients candidate
            ON candidate.ingredient_id = original.ingredient_id
          WHERE original.product_id = ? AND candidate.product_id <> ?
          GROUP BY candidate.product_id
          HAVING ? IS NULL OR (
            COUNT(*) = ? AND COUNT(*) = (
              SELECT COUNT(*) FROM product_ingredients all_links
              WHERE all_links.product_id = candidate.product_id
            )
          )
        ) shared ON shared.product_id = p.id
        WHERE p.market = ?
        ORDER BY shared.shared_count DESC, $_brandOrder
        LIMIT ?
      ''',
    [id, id, exactCount, exactCount, market, limit],
  );

  Future<ProductDetailData?> getProductDetail(
    int productId, {
    bool exactIngredients = false,
    bool includeAll = false,
  }) async {
    final product = (await _productRows('$_products WHERE p.id = ?', [
      productId,
    ])).firstOrNull;
    if (product == null) return null;
    final ingredients = await _ingredientRows(
      '''
      $_ingredients
      JOIN product_ingredients pi ON pi.ingredient_id = i.id
      WHERE pi.product_id = ?
      ORDER BY i.has_monograph DESC, i.display_name ASC
    ''',
      [productId],
    );
    final monographs = await _db.rawQuery(
      '''
      $_monographs
      JOIN product_ingredients pi ON pi.ingredient_id = m.ingredient_id
      WHERE pi.product_id = ? ORDER BY i.display_name ASC
    ''',
      [productId],
    );
    final alternatives = await _productRows(
      '''
      $_products
      WHERE p.bnf_paragraph_code = ? AND p.id <> ?
        AND NOT EXISTS (
          SELECT 1 FROM product_ingredients original
          JOIN product_ingredients candidate
            ON candidate.ingredient_id = original.ingredient_id
          WHERE original.product_id = ? AND candidate.product_id = p.id
        )
      ORDER BY $_brandOrder LIMIT ?
    ''',
      [product.bnfParagraphCode, productId, productId, includeAll ? -1 : 25],
    );
    final exactCount = exactIngredients ? ingredients.length : null;
    return ProductDetailData(
      product: product,
      ingredients: ingredients,
      monographs: monographs.map(ClinicalMonograph.fromMap).toList(),
      egEquivalents: await _equivalents(
        productId,
        'EG',
        includeAll ? -1 : 40,
        exactCount: exactCount,
      ),
      ukEquivalents: await _equivalents(
        productId,
        'UK',
        includeAll ? -1 : 30,
        exactCount: exactCount,
      ),
      therapeuticAlternatives: alternatives,
    );
  }

  Future<List<ProductItem>> _linkedProducts(
    int ingredientId,
    String market,
    int limit,
  ) => _productRows(
    '''
        $_products
        JOIN product_ingredients pi ON pi.product_id = p.id
        WHERE pi.ingredient_id = ? AND p.market = ?
        ORDER BY $_brandOrder LIMIT ?
      ''',
    [ingredientId, market, limit],
  );

  Future<IngredientDetailData?> getIngredientDetail(
    int ingredientId, {
    bool includeAll = false,
  }) async {
    final ingredient = (await _ingredientRows('$_ingredients WHERE i.id = ?', [
      ingredientId,
    ])).firstOrNull;
    if (ingredient == null) return null;
    final rows = await _db.rawQuery('$_monographs WHERE m.ingredient_id = ?', [
      ingredientId,
    ]);
    return IngredientDetailData(
      ingredient: ingredient,
      monograph: rows.isEmpty ? null : ClinicalMonograph.fromMap(rows.single),
      egProducts: await _linkedProducts(
        ingredientId,
        'EG',
        includeAll ? -1 : 100,
      ),
      ukProducts: await _linkedProducts(
        ingredientId,
        'UK',
        includeAll ? -1 : 100,
      ),
    );
  }

  Future<List<ProductItem>> getProductsByIds(List<int> ids) async {
    final requested = List<int>.of(ids);
    final unique = requested.toSet().toList();
    final products = <int, ProductItem>{};
    // Stay below the SQLite variable limit on older Android devices.
    const batchSize = 900;
    for (var start = 0; start < unique.length; start += batchSize) {
      final batch = unique.skip(start).take(batchSize).toList();
      final placeholders = List.filled(batch.length, '?').join(',');
      final rows = await _productRows(
        '$_products WHERE p.id IN ($placeholders)',
        batch,
      );
      for (final product in rows) {
        products[product.id] = product;
      }
    }
    return requested
        .map((id) => products[id])
        .whereType<ProductItem>()
        .toList();
  }

  Future<DatabaseStats> getStats() async {
    final rows = await _db.rawQuery('''
      SELECT COUNT(*) AS total_products,
             SUM(market = 'EG') AS eg_products,
             SUM(market = 'UK') AS uk_products,
             (SELECT COUNT(*) FROM ingredients) AS total_ingredients,
             (SELECT COUNT(*) FROM monographs) AS total_monographs,
             (SELECT COUNT(*) FROM bnf_chapters) AS total_chapters
      FROM products
    ''');
    return DatabaseStats.fromMap(rows.single);
  }
}
