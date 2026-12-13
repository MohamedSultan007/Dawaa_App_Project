import 'package:material_ui/material_ui.dart';

import 'models.dart';

enum DosageFormFilter {
  all('All Forms', Icons.apps_outlined, [], []),
  tabletsCapsules(
    'Tablets & Caps',
    Icons.medication_outlined,
    ['Oral (Tablets / Capsules)', 'Effervescent'],
    ['tab', 'cap', 'pill', 'lozenge', 'chew'],
    oralFallback: true,
  ),
  syrupsLiquids(
    'Syrups & Liquids',
    Icons.local_drink_outlined,
    ['Oral (Syrup / Suspension)'],
    ['syrup', 'susp', 'oral sol', 'elixir', 'sachet', 'oral drop'],
    oralFallback: true,
  ),
  injections(
    'Injections',
    Icons.vaccines_outlined,
    ['Injection'],
    [
      'inj',
      'injs',
      'injection',
      'injections',
      'injectable',
      'injectables',
      'amp',
      'amps',
      'ampoule',
      'ampoules',
      'ampule',
      'ampules',
      'vial',
      'vials',
      'infusion',
      'infusions',
      'syringe',
      'syringes',
    ],
  ),
  drops(
    'Drops',
    Icons.water_drop_outlined,
    ['Ophthalmic (Eye)', 'Otic (Ear)', 'Nasal'],
    ['eye drop', 'ear drop', 'nasal drop', 'ophth', 'otic', ' drops'],
  ),
  topical(
    'Creams & Topical',
    Icons.back_hand_outlined,
    ['Topical', 'Medicated Soap'],
    ['cream', 'oint', 'gel', 'lotion', 'shampoo', 'patch', 'foam', 'soap'],
  ),
  inhalersSprays(
    'Inhalers & Sprays',
    Icons.air_outlined,
    ['Inhalation', 'Spray'],
    ['inhal', 'spray', 'nebul', 'aerosol', 'respimat', 'turbuhaler'],
  ),
  rectalVaginal(
    'Supp. & Vaginal',
    Icons.medication_liquid_outlined,
    ['Rectal', 'Vaginal'],
    ['supp', 'pessar', 'vaginal', 'enema', 'rectal'],
  );

  const DosageFormFilter(
    this.label,
    this.icon,
    this._routes,
    this._keywords, {
    this._oralFallback = false,
  });

  final String label;
  final IconData icon;
  final List<String> _routes;
  final List<String> _keywords;
  final bool _oralFallback;
  static const _genericRoutes = ['Oral', 'Other'];

  static const _excludedInjectionRoutes = [
    'Topical',
    'Medicated Soap',
    'Ophthalmic (Eye)',
    'Otic (Ear)',
    'Nasal',
    'Rectal',
    'Vaginal',
  ];
  static final _injectionToken = RegExp(
    r'\b(?:' + injections._keywords.join('|') + r')\b',
  );

  bool _matches(String? route, String name) {
    if (this == injections) {
      if (name.contains('shampoo')) return false;
      if (_routes.contains(route)) return true;
      return route != null &&
          !_excludedInjectionRoutes.contains(route) &&
          _injectionToken.hasMatch(name);
    }
    return _routes.contains(route) ||
        ((!_oralFallback || _genericRoutes.contains(route)) &&
            _keywords.any(name.contains));
  }

  // Padding makes a token at either end match the same ASCII word
  // boundaries as Dart without requiring a SQLite REGEXP extension.
  static final _injectionPredicate = _buildInjectionPredicate();

  static ({String sql, List<String> args}) _buildInjectionPredicate() {
    final tokens = injections._keywords;
    final excluded = List.filled(
      _excludedInjectionRoutes.length,
      '?',
    ).join(', ');
    final matches = List.filled(
      tokens.length,
      "(' ' || p.trade_name_lc || ' ') GLOB ?",
    ).join(' OR ');
    return (
      sql:
          '(p.trade_name_lc NOT LIKE ? AND (p.route = ? OR '
          '(p.route NOT IN ($excluded) AND ($matches))))',
      args: List<String>.unmodifiable([
        '%shampoo%',
        injections._routes.single,
        ..._excludedInjectionRoutes,
        for (final token in tokens) '*[^a-z0-9_]$token[^a-z0-9_]*',
      ]),
    );
  }

  // Products are aliased as p in both chapter queries and ingredient subqueries.
  ({String sql, List<String> args}) get predicate {
    if (this == all) return (sql: '1', args: const []);
    if (this == injections) return _injectionPredicate;
    String routeIn(List<String> routes) =>
        'p.route IN (${List.filled(routes.length, '?').join(', ')})';
    final names = List.filled(
      _keywords.length,
      'p.trade_name_lc LIKE ?',
    ).join(' OR ');
    final guard = _oralFallback ? '${routeIn(_genericRoutes)} AND ' : '';
    return (
      sql: '(${routeIn(_routes)} OR ($guard($names)))',
      args: [
        ..._routes,
        if (_oralFallback) ..._genericRoutes,
        for (final keyword in _keywords) '%$keyword%',
      ],
    );
  }
}

// A preparation can match multiple filters, for example a nasal spray.
Set<DosageFormFilter> classifyProductDosageForm(ProductItem product) {
  final name = product.tradeName.toLowerCase();
  return {
    for (final form in DosageFormFilter.values.skip(1))
      if (form._matches(product.route, name)) form,
  };
}
