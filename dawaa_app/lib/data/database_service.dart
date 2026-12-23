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
    for (final version in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]) {
      final old = File(path.join(directory, 'dawaa_en_v$version.db'));
      if (await old.exists()) await old.delete();
    }
    final file = File(path.join(directory, 'dawaa_en_v12.db'));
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

  Future<List<SearchSuggestion>> getSearchSuggestions(
    String query, {
    bool ingredients = false,
    String marketFilter = 'EG',
    int limit = 6,
  }) => _cached((
    'searchSuggestions',
    query.trim().toLowerCase(),
    ingredients,
    marketFilter,
    limit,
  ), () => _searchSuggestions(query, ingredients, marketFilter, limit));

  static final _trailParens = RegExp(r'\s*\([^)]*\).*$');
  static final _formCut = RegExp(
    r'\s+(?:'
    r'\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)*\s*(?:(?:mg|mcg|ug|g|gm|ml|l|iu|u|w/w|w/v|mmol|meq|tab|tabs|cap|caps|f\.?c\.?|sachet|supp|amp|amps|vial|vials|drop|drops|spray|puff|puffs|patch|patches|soft|hard|film|coated|chew|eff|disp|x)\b|%(?=\s|$))|'
    r'\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)+\b|'
    r'\d+\s*x\s*\d+\b|'
    r'\d+\s+(?=(?:er|sr|xr|cr|mr|dr|la|f\.?c\.?|tab|tabs|cap|caps|sachet|supp|amp|amps|vial|vials|ml|gm|mg|mcg|iu|oral|pd\.?|pdr\.?)\b)|'
    r'(?:f\.?c\.?\s*tabs?|tab|tabs|tablet|tablets|cap|caps|capsule|capsules|caplet|caplets|soft\s+gelatin|hard\s+gelatin|'
    r'syrup|syr|susp|suspension|oral\s+sol|oral\s+liq|oral\s+susp|oral\s+drops?|oral\s+powder|solution|soln|sol\.|pd\.?|pdr\.?|'
    r'cream|crm|oint|ointment|gel|lotion|shampoo|foam|paste|emulsion|balm|soap|wash|'
    r'amp|amps|ampoule|ampoules|ampule|ampules|vial|vials|inj|injection|injections|inf|infusion|prefilled|pre-filled|'
    r'supp|suppository|suppositories|pessary|pessaries|enema|ovule|ovules|'
    r'sachet|sachets|drop|drops|eye\s+drops?|ear\s+drops?|nasal\s+spray|spray|inhaler|inh|nebul|aerosol|'
    r'patch|patches|lozenge|lozenges|gargle|mouthwash|eff\.?|effervescent|granules?|powder|elixir|sublingual|'
    r'sugar\s+free|sf|b\.?p\.?|u\.?s\.?p\.?|dispersible|orodispersible|chewable|modified[- ]release|prolonged[- ]release|'
    r'gastro[- ]resistant|enteric[- ]coated|extended[- ]release|sustained[- ]release|controlled[- ]release|'
    r'powder\s+for|concentrate\s+for|sterile|dispensing|infantile|pediatric|paediatric|adult|adults)\b'
    r').*$',
    caseSensitive: false,
  );
  static final _trailNum = RegExp(r'\s+\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)*\s*$');
  static final _trailPrep = RegExp(r'\s+(?:for|with|and|of|in|to)\s*$', caseSensitive: false);
  static final _trailPunct = RegExp(r'[\s\-/,.:;+]+$');
  static final _asciiLetter = RegExp(r'[A-Za-z]');
  static final _upperLetter = RegExp(r'[A-Z]');
  static final _lowerLetter = RegExp(r'[a-z]');
  static final _wordToken = RegExp(r'[A-Za-z0-9\-]+');
  static final _dedupeSeparator = RegExp(r'[\s\-]+');
  static const _acronyms = {
    'sr', 'xr', 'cr', 'er', 'mr', 'dr', 'la', 'ir',
    'iv', 'im', 'sc', 'xl', 'ds', 'od', 'bd', 'es',
    'oa', 'hcl', 'bp', 'usp', 'ec', 'hfa', 'otc', 'co',
    'ii', 'iii', 'b12', 'b6', 'b1', 'd3',
  };
  static const _connectors = {'and', 'of', 'for', 'with', 'in', 'to'};

  static String _capitalizeToken(String part) {
    if (part.isEmpty) return part;
    final lower = part.toLowerCase();
    if (_acronyms.contains(lower)) return part.toUpperCase();
    return part[0].toUpperCase() + part.substring(1).toLowerCase();
  }

  static String _normalizeProductSuggestion(String raw) {
    var s = raw.trim().replaceFirst(_trailParens, '');
    final match = _formCut.firstMatch(s);
    if (match != null && _asciiLetter.hasMatch(s.substring(0, match.start))) {
      s = s.substring(0, match.start);
    }
    s = s.replaceFirst(_trailPunct, '').trim();
    while (true) {
      final prev = s;
      if (_asciiLetter.hasMatch(s)) s = s.replaceFirst(_trailNum, '');
      s = s.replaceFirst(_trailPrep, '');
      s = s.replaceFirst(_trailPunct, '').trim();
      if (s == prev) break;
    }
    if (s.isEmpty) s = raw.trim();
    if (_upperLetter.hasMatch(s) && !_lowerLetter.hasMatch(s)) {
      s = s.replaceAllMapped(_wordToken, (m) {
        final w = m[0]!;
        final lower = w.toLowerCase();
        if (_acronyms.contains(lower)) return w.toUpperCase();
        if (_connectors.contains(lower) && m.start > 0) return lower;
        if (w.contains('-')) {
          return w.split('-').map(_capitalizeToken).join('-');
        }
        return _capitalizeToken(w);
      });
    }
    return s;
  }

  Future<List<SearchSuggestion>> _searchSuggestions(
    String query,
    bool ingredients,
    String marketFilter,
    int limit,
  ) async {
    final tokens = _tokens(query);
    if (tokens.isEmpty || tokens.length > 400 || limit <= 0) return [];
    final size = limit.clamp(1, 8);
    final trimmed = query.trim().toLowerCase();
    final escaped = trimmed
        .replaceAll('!', '!!')
        .replaceAll('%', '!%')
        .replaceAll('_', '!_');
    final prefix = '$escaped%';
    final wordBoundary = '% $escaped%';
    final patterns = _patterns(tokens);

    if (ingredients) {
      final fetchLimit = size * 4;
      final where = _conditions(
        tokens,
        '(i.display_name_lc LIKE ? OR i.canonical_name LIKE ?)',
      );
      const rankAndOrder = '''
        ORDER BY CASE
          WHEN i.display_name_lc LIKE ? ESCAPE '!' THEN 0
          WHEN i.canonical_name LIKE ? ESCAPE '!' THEN 1
          WHEN i.display_name_lc LIKE ? ESCAPE '!' THEN 2
          ELSE 3
        END,
        i.popularity_score DESC, i.has_monograph DESC, i.display_name ASC
        LIMIT ?
      ''';
      final rankArgs = [prefix, prefix, wordBoundary, fetchLimit];
      List<Map<String, Object?>> rows = const [];
      if (trimmed.startsWith(tokens.first)) {
        final range = '${tokens.first}*';
        rows = await _db.rawQuery(
          '''
          SELECT i.id, i.display_name
          FROM ingredients i
          WHERE (i.display_name_lc GLOB ? OR i.canonical_name GLOB ?)
            AND $where
          $rankAndOrder
          ''',
          [range, range, ...patterns, ...rankArgs],
        );
      }
      final deduped = _dedupeIngredientSuggestions(rows, size);
      if (deduped.length == size) return deduped;
      final fallback = await _db.rawQuery(
        '''
        SELECT i.id, i.display_name
        FROM ingredients i
        WHERE $where
        $rankAndOrder
        ''',
        [...patterns, ...rankArgs],
      );
      return _dedupeIngredientSuggestions(fallback, size);
    }

    final fetchLimit = size * 20;
    final where = _conditions(
      tokens,
      '(p.trade_name_lc LIKE ? OR p.scientific_name_lc LIKE ?)',
    );
    final market = marketFilter == 'ALL' ? '' : 'AND p.market = ?';
    final marketArgs = [if (marketFilter != 'ALL') marketFilter];
    const rankAndOrder = '''
      ORDER BY CASE
        WHEN p.trade_name_lc LIKE ? ESCAPE '!' THEN 0
        WHEN p.trade_name_lc LIKE ? ESCAPE '!' THEN 1
        WHEN p.scientific_name_lc LIKE ? ESCAPE '!' THEN 2
        ELSE 3
      END,
      p.popularity_score DESC, p.trade_name ASC, p.id ASC
      LIMIT ?
    ''';
    final rankArgs = [prefix, wordBoundary, prefix, fetchLimit];
    List<Map<String, Object?>> rows = const [];
    if (trimmed.startsWith(tokens.first)) {
      final range = '${tokens.first}*';
      rows = await _db.rawQuery(
        '''
        SELECT p.id, p.trade_name
        FROM products p
        WHERE (p.trade_name_lc GLOB ? OR p.scientific_name_lc GLOB ?)
          AND $where $market
        $rankAndOrder
        ''',
        [range, range, ...patterns, ...marketArgs, ...rankArgs],
      );
    }
    final deduped = _dedupeProductSuggestions(rows, size);
    if (deduped.length == size) return deduped;
    final fallback = await _db.rawQuery(
      '''
      SELECT p.id, p.trade_name
      FROM products p
      WHERE $where $market
      $rankAndOrder
      ''',
      [...patterns, ...marketArgs, ...rankArgs],
    );
    return _dedupeProductSuggestions(fallback, size);
  }

  static List<SearchSuggestion> _dedupeIngredientSuggestions(
    List<Map<String, Object?>> rows,
    int size,
  ) {
    final seen = <String>{};
    final out = <SearchSuggestion>[];
    for (final row in rows) {
      final name = (row['display_name'] as String?)?.trim() ?? '';
      if (name.isEmpty) continue;
      if (!seen.add(name.toLowerCase())) continue;
      out.add(
        SearchSuggestion(
          text: name,
          isIngredient: true,
          targetId: row['id'] as int?,
        ),
      );
      if (out.length == size) break;
    }
    return out;
  }

  static List<SearchSuggestion> _dedupeProductSuggestions(
    List<Map<String, Object?>> rows,
    int size,
  ) {
    final seen = <String>{};
    final out = <SearchSuggestion>[];
    for (final row in rows) {
      final raw = (row['trade_name'] as String?)?.trim() ?? '';
      if (raw.isEmpty) continue;
      final clean = _normalizeProductSuggestion(raw);
      final key = clean.toLowerCase().replaceAll(_dedupeSeparator, ' ');
      if (!seen.add(key)) continue;
      out.add(
        SearchSuggestion(
          text: clean,
          isIngredient: false,
          targetId: row['id'] as int?,
        ),
      );
      if (out.length == size) break;
    }
    return out;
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

  static bool _isCancelled(ProductItem p) =>
      p.tradeName.toUpperCase().contains('(CANCELLED)');

  static int _rankEquivalent(
    ProductItem target,
    String? targetStrength,
    ProductItem a,
    ProductItem b,
  ) {
    final routeA = a.route == target.route ? 0 : 1;
    final routeB = b.route == target.route ? 0 : 1;
    if (routeA != routeB) return routeA.compareTo(routeB);
    if (targetStrength != null) {
      final strA = _strengthKey(a.tradeName) == targetStrength ? 0 : 1;
      final strB = _strengthKey(b.tradeName) == targetStrength ? 0 : 1;
      if (strA != strB) return strA.compareTo(strB);
    }
    final pop = b.popularityScore.compareTo(a.popularityScore);
    if (pop != 0) return pop;
    final priceA = a.priceEgp ?? double.infinity;
    final priceB = b.priceEgp ?? double.infinity;
    final price = priceA.compareTo(priceB);
    if (price != 0) return price;
    final name = a.tradeName.compareTo(b.tradeName);
    return name != 0 ? name : a.id.compareTo(b.id);
  }

  Future<List<ProductItem>> _equivalents(
    ProductItem target,
    String market,
    int limit, {
    required int? exactCount,
  }) async {
    if (exactCount != null && exactCount == 0) return [];
    final rows = await _productRows(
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
          AND UPPER(p.trade_name) NOT LIKE '%(CANCELLED)%'
        ORDER BY shared.shared_count DESC,
                 CASE WHEN p.route = ? THEN 0 ELSE 1 END ASC,
                 $_brandOrder
        LIMIT ?
      ''',
      [
        target.id,
        target.id,
        exactCount,
        exactCount,
        market,
        target.route,
        limit < 0 ? -1 : limit,
      ],
    );
    final strength = _strengthKey(target.tradeName);
    rows.sort((a, b) => _rankEquivalent(target, strength, a, b));
    return rows;
  }

  static final _dhpCcbPattern = RegExp(
    r'\b(?:amlodipine|levamlodipine|nifedipine|felodipine|lercanidipine|'
    r'lacidipine|nicardipine|nimodipine|nisoldipine|isradipine|'
    r'clevidipine|barnidipine|benidipine|cilnidipine|nitrendipine|'
    r'manidipine|azelnidipine)\b',
    caseSensitive: false,
  );
  static final _nonDhpCcbPattern = RegExp(
    r'\b(?:verapamil|diltiazem|gallopamil)\b',
    caseSensitive: false,
  );

  static String _activeText(ProductItem p) =>
      (p.scientificName?.trim().isNotEmpty ?? false)
      ? p.scientificName!
      : p.tradeName;

  static bool isDihydropyridineCcb(ProductItem p) {
    if (p.bnfParagraphCode != '020602') return false;
    final text = _activeText(p);
    return _dhpCcbPattern.hasMatch(text) && !_nonDhpCcbPattern.hasMatch(text);
  }

  static int _ccbSubclassRank(ProductItem p) {
    final text = _activeText(p);
    if (_dhpCcbPattern.hasMatch(text) && !_nonDhpCcbPattern.hasMatch(text)) {
      return 0;
    }
    if (_nonDhpCcbPattern.hasMatch(text)) return 1;
    return 2;
  }

  static int compareAlternative(
    ProductItem target,
    ProductItem a,
    ProductItem b,
  ) {
    final routeA = a.route == target.route ? 0 : 1;
    final routeB = b.route == target.route ? 0 : 1;
    if (routeA != routeB) return routeA.compareTo(routeB);
    if (isDihydropyridineCcb(target)) {
      final subA = _ccbSubclassRank(a);
      final subB = _ccbSubclassRank(b);
      if (subA != subB) return subA.compareTo(subB);
      final targetStrength = _strengthKey(target.tradeName);
      if (targetStrength != null) {
        final strA = _strengthKey(a.tradeName) == targetStrength ? 0 : 1;
        final strB = _strengthKey(b.tradeName) == targetStrength ? 0 : 1;
        if (strA != strB) return strA.compareTo(strB);
      }
    }
    final pop = b.popularityScore.compareTo(a.popularityScore);
    if (pop != 0) return pop;
    final priceA = a.priceEgp ?? double.infinity;
    final priceB = b.priceEgp ?? double.infinity;
    final price = priceA.compareTo(priceB);
    if (price != 0) return price;
    final name = a.tradeName.compareTo(b.tradeName);
    return name != 0 ? name : a.id.compareTo(b.id);
  }

  Future<List<ProductItem>> _alternativesByMarket(
    ProductItem target,
    String market,
    int limit,
  ) async {
    final rankDhp = isDihydropyridineCcb(target);
    final rows = await _productRows(
      '''
      $_products
      WHERE p.bnf_paragraph_code = ? AND p.id <> ?
        AND p.market = ?
        AND UPPER(p.trade_name) NOT LIKE '%(CANCELLED)%'
        AND NOT EXISTS (
          SELECT 1 FROM product_ingredients original
          JOIN product_ingredients candidate
            ON candidate.ingredient_id = original.ingredient_id
          WHERE original.product_id = ? AND candidate.product_id = p.id
        )
      ORDER BY CASE WHEN p.route = ? THEN 0 ELSE 1 END ASC, $_brandOrder
      LIMIT ?
    ''',
      [
        target.bnfParagraphCode,
        target.id,
        market,
        target.id,
        target.route,
        rankDhp ? -1 : limit,
      ],
    );
    if (rankDhp) {
      rows.sort((a, b) => compareAlternative(target, a, b));
      if (limit >= 0 && rows.length > limit) {
        return rows.take(limit).toList();
      }
    }
    return rows;
  }

  Future<ProductDetailData?> getProductDetail(
    int productId, {
    bool exactIngredients = true,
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
      ORDER BY pi.display_order ASC, i.has_monograph DESC, i.display_name ASC
    ''',
      [productId],
    );
    final monographs = await _db.rawQuery(
      '''
      $_monographs
      JOIN product_ingredients pi ON pi.ingredient_id = m.ingredient_id
      WHERE pi.product_id = ?
      ORDER BY pi.display_order ASC, i.display_name ASC
    ''',
      [productId],
    );
    final egAlts = await _alternativesByMarket(
      product,
      'EG',
      includeAll ? -1 : 25,
    );
    final ukAlts = await _alternativesByMarket(
      product,
      'UK',
      includeAll ? -1 : 25,
    );
    final exactCount = exactIngredients ? ingredients.length : null;
    return ProductDetailData(
      product: product,
      ingredients: ingredients,
      monographs: monographs.map(ClinicalMonograph.fromMap).toList(),
      egEquivalents: await _equivalents(
        product,
        'EG',
        includeAll ? -1 : 25,
        exactCount: exactCount,
      ),
      ukEquivalents: await _equivalents(
        product,
        'UK',
        includeAll ? -1 : 25,
        exactCount: exactCount,
      ),
      therapeuticAlternatives: [
        ...egAlts.where((p) => !_isCancelled(p)),
        ...ukAlts.where((p) => !_isCancelled(p)),
      ],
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
