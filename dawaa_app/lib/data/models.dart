import 'dart:convert';

import 'package:flutter/foundation.dart';

@immutable
class BnfChapter {
  const BnfChapter({
    required this.code,
    required this.name,
    required this.egCount,
    required this.ukCount,
    required this.displayOrder,
  });

  factory BnfChapter.fromMap(Map<String, Object?> map) => BnfChapter(
    code: map['code'] as String,
    name: map['name'] as String,
    egCount: map['eg_count'] as int,
    ukCount: map['uk_count'] as int,
    displayOrder: map['display_order'] as int,
  );

  final int displayOrder;
  final String code;
  final String name;
  final int egCount;
  final int ukCount;

  int get totalCount => egCount + ukCount;
  bool get isOtcChapter => code == '16';
}

@immutable
class BnfSection {
  const BnfSection({
    required this.code,
    required this.chapterCode,
    required this.name,
    required this.egCount,
    required this.ukCount,
    required this.displayOrder,
  });

  factory BnfSection.fromMap(Map<String, Object?> map) => BnfSection(
    code: map['code'] as String,
    chapterCode: map['chapter_code'] as String,
    name: map['name'] as String,
    egCount: map['eg_count'] as int,
    ukCount: map['uk_count'] as int,
    displayOrder: map['display_order'] as int,
  );

  final int displayOrder;
  final String code;
  final String chapterCode;
  final String name;
  final int egCount;
  final int ukCount;

  int get totalCount => egCount + ukCount;
}

@immutable
class BnfParagraph {
  const BnfParagraph({
    required this.code,
    required this.sectionCode,
    required this.chapterCode,
    required this.name,
    required this.egCount,
    required this.ukCount,
  });

  factory BnfParagraph.fromMap(Map<String, Object?> map) => BnfParagraph(
    code: map['code'] as String,
    sectionCode: map['section_code'] as String,
    chapterCode: map['chapter_code'] as String,
    name: map['name'] as String,
    egCount: map['eg_count'] as int,
    ukCount: map['uk_count'] as int,
  );

  final String code;
  final String sectionCode;
  final String chapterCode;
  final String name;
  final int egCount;
  final int ukCount;

  int get totalCount => egCount + ukCount;
}

@immutable
class ProductItem {
  const ProductItem({
    required this.id,
    required this.market,
    required this.tradeName,
    required this.scientificName,
    required this.manufacturer,
    required this.drugClass,
    required this.route,
    required this.priceEgp,
    required this.bnfChapterCode,
    required this.bnfSectionCode,
    required this.bnfParagraphCode,
    required this.bnfPresentationCode,
    required this.chapterName,
    required this.sectionName,
    required this.paragraphName,
    required this.popularityScore,
  });

  factory ProductItem.fromMap(Map<String, Object?> map) => ProductItem(
    id: map['id'] as int,
    market: map['market'] as String,
    tradeName: map['trade_name'] as String,
    scientificName: map['scientific_name'] as String?,
    manufacturer: map['manufacturer'] as String?,
    drugClass: map['drug_class'] as String?,
    route: map['route'] as String?,
    priceEgp: (map['price_egp'] as num?)?.toDouble(),
    bnfChapterCode: map['bnf_chapter_code'] as String,
    bnfSectionCode: map['bnf_section_code'] as String,
    bnfParagraphCode: map['bnf_paragraph_code'] as String,
    bnfPresentationCode: map['bnf_presentation_code'] as String?,
    chapterName: map['chapter_name'] as String?,
    sectionName: map['section_name'] as String?,
    paragraphName: map['paragraph_name'] as String?,
    popularityScore: map['popularity_score'] as int,
  );

  final int popularityScore;
  final int id;
  final String market;
  final String tradeName;
  final String? scientificName;
  final String? manufacturer;
  final String? drugClass;
  final String? route;
  final double? priceEgp;
  final String bnfChapterCode;
  final String bnfSectionCode;
  final String bnfParagraphCode;
  final String? bnfPresentationCode;
  final String? chapterName;
  final String? sectionName;
  final String? paragraphName;

  String? get bnfSubsectionLabel => bnfSubsectionLabelFor(bnfParagraphCode);
  String get bnfLabel => bnfSubsectionLabel ?? 'BNF $bnfChapterCode';

  bool get isEgypt => market == 'EG';
}

String? bnfSubsectionLabelFor(String paragraphCode) => switch (paragraphCode) {
  '040701' || '040702' => 'BNF 4.7',
  _ => null,
};

@immutable
class IngredientItem {
  const IngredientItem({
    required this.id,
    required this.canonicalName,
    required this.displayName,
    required this.baseKey,
    required this.bnfSubstanceCode,
    required this.bnfChapterCode,
    required this.bnfSectionCode,
    required this.bnfParagraphCode,
    required this.sourceMarkets,
    required this.drugClass,
    required this.hasMonograph,
    required this.productCount,
    required this.popularityScore,
    required this.egProductCount,
    required this.ukProductCount,
    required this.topEgBrands,
  });

  factory IngredientItem.fromMap(Map<String, Object?> map) => IngredientItem(
    id: map['id'] as int,
    canonicalName: map['canonical_name'] as String,
    displayName: map['display_name'] as String,
    baseKey: map['base_key'] as String,
    bnfSubstanceCode: map['bnf_substance_code'] as String?,
    bnfChapterCode: map['bnf_chapter_code'] as String?,
    bnfSectionCode: map['bnf_section_code'] as String?,
    bnfParagraphCode: map['bnf_paragraph_code'] as String?,
    sourceMarkets: map['source_markets'] as String,
    drugClass: map['drug_class'] as String?,
    hasMonograph: map['has_monograph'] == 1,
    productCount: map['product_count'] as int? ?? 0,
    popularityScore: map['popularity_score'] as int,
    egProductCount: map['eg_product_count'] as int,
    ukProductCount: map['uk_product_count'] as int,
    topEgBrands: map['top_eg_brands'] as String?,
  );

  final String? topEgBrands;
  final int ukProductCount;
  final int egProductCount;
  final int popularityScore;
  final int id;
  final String canonicalName;
  final String displayName;
  final String baseKey;
  final String? bnfSubstanceCode;
  final String? bnfChapterCode;
  final String? bnfSectionCode;
  final String? bnfParagraphCode;
  final String sourceMarkets;
  final String? drugClass;
  final bool hasMonograph;
  final int productCount;
}

@immutable
class ClinicalMonograph {
  const ClinicalMonograph({
    required this.ingredientId,
    required this.summary,
    required this.whatItIsFor,
    required this.howToTake,
    required this.missedDose,
    required this.overdose,
    required this.commonSideEffects,
    required this.seriousSideEffects,
    required this.whoCanCannotTake,
    required this.pregnancyBreastfeeding,
    required this.interactions,
    required this.foodAlcohol,
    required this.source,
    required this.lastReviewed,
    required this.ingredientName,
    this.sectionKeywords = const {},
  });

  factory ClinicalMonograph.fromMap(Map<String, Object?> map) =>
      ClinicalMonograph(
        ingredientId: map['ingredient_id'] as int,
        summary: map['summary'] as String?,
        whatItIsFor: map['what_it_is_for'] as String?,
        howToTake: map['how_to_take'] as String?,
        missedDose: map['missed_dose'] as String?,
        overdose: map['overdose'] as String?,
        commonSideEffects: map['common_side_effects'] as String?,
        seriousSideEffects: map['serious_side_effects'] as String?,
        whoCanCannotTake: map['who_can_cannot_take'] as String?,
        pregnancyBreastfeeding: map['pregnancy_breastfeeding'] as String?,
        interactions: map['interactions'] as String?,
        foodAlcohol: map['food_alcohol'] as String?,
        source: map['source'] as String?,
        lastReviewed: map['last_reviewed'] as String?,
        ingredientName: map['ingredient_name'] as String,
        sectionKeywords: _parseKeywords(map['keywords_json']),
      );

  final int ingredientId;
  final String? summary;
  final String? whatItIsFor;
  final String? howToTake;
  final String? missedDose;
  final String? overdose;
  final String? commonSideEffects;
  final String? seriousSideEffects;
  final String? whoCanCannotTake;
  final String? pregnancyBreastfeeding;
  final String? interactions;
  final String? foodAlcohol;
  final String? source;
  final String? lastReviewed;
  final String ingredientName;

  final Map<String, List<String>> sectionKeywords;

  List<String> keywordsFor(String sectionKey) =>
      sectionKeywords[sectionKey] ?? const [];

  static Map<String, List<String>> _parseKeywords(Object? raw) {
    if (raw is! String || raw.trim().isEmpty) return const {};
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) return const {};
      final result = <String, List<String>>{};
      for (final entry in decoded.entries) {
        final labels = entry.value;
        if (labels is! List) continue;
        result[entry.key] = List.unmodifiable(
          labels
              .whereType<String>()
              .map((label) => label.trim())
              .where((label) => label.isNotEmpty)
              .toSet()
              .take(5),
        );
      }
      return Map.unmodifiable(result);
    } on FormatException {
      return const {};
    }
  }

  bool get hasAnyContent => [
    summary,
    whatItIsFor,
    howToTake,
    missedDose,
    overdose,
    commonSideEffects,
    seriousSideEffects,
    whoCanCannotTake,
    pregnancyBreastfeeding,
    interactions,
    foodAlcohol,
  ].any((value) => value?.trim().isNotEmpty ?? false);
}

@immutable
class ProductDetailData {
  ProductDetailData({
    required this.product,
    required List<IngredientItem> ingredients,
    required List<ClinicalMonograph> monographs,
    required List<ProductItem> egEquivalents,
    required List<ProductItem> ukEquivalents,
    required List<ProductItem> therapeuticAlternatives,
  }) : ingredients = List.unmodifiable(ingredients),
       monographs = List.unmodifiable(monographs),
       egEquivalents = List.unmodifiable(egEquivalents),
       ukEquivalents = List.unmodifiable(ukEquivalents),
       therapeuticAlternatives = List.unmodifiable(therapeuticAlternatives);

  factory ProductDetailData.fromMap(Map<String, Object?> map) =>
      ProductDetailData(
        product: ProductItem.fromMap(map['product'] as Map<String, Object?>),
        ingredients: (map['ingredients'] as List)
            .cast<Map<String, Object?>>()
            .map(IngredientItem.fromMap)
            .toList(),
        monographs: (map['monographs'] as List)
            .cast<Map<String, Object?>>()
            .map(ClinicalMonograph.fromMap)
            .toList(),
        egEquivalents: (map['eg_equivalents'] as List)
            .cast<Map<String, Object?>>()
            .map(ProductItem.fromMap)
            .toList(),
        ukEquivalents: (map['uk_equivalents'] as List)
            .cast<Map<String, Object?>>()
            .map(ProductItem.fromMap)
            .toList(),
        therapeuticAlternatives: (map['therapeutic_alternatives'] as List)
            .cast<Map<String, Object?>>()
            .map(ProductItem.fromMap)
            .toList(),
      );

  final ProductItem product;
  final List<IngredientItem> ingredients;
  final List<ClinicalMonograph> monographs;
  final List<ProductItem> egEquivalents;
  final List<ProductItem> ukEquivalents;
  final List<ProductItem> therapeuticAlternatives;
}

@immutable
class IngredientDetailData {
  IngredientDetailData({
    required this.ingredient,
    required this.monograph,
    required List<ProductItem> egProducts,
    required List<ProductItem> ukProducts,
  }) : egProducts = List.unmodifiable(egProducts),
       ukProducts = List.unmodifiable(ukProducts);

  factory IngredientDetailData.fromMap(Map<String, Object?> map) =>
      IngredientDetailData(
        ingredient: IngredientItem.fromMap(
          map['ingredient'] as Map<String, Object?>,
        ),
        monograph: map['monograph'] == null
            ? null
            : ClinicalMonograph.fromMap(
                map['monograph'] as Map<String, Object?>,
              ),
        egProducts: (map['eg_products'] as List)
            .cast<Map<String, Object?>>()
            .map(ProductItem.fromMap)
            .toList(),
        ukProducts: (map['uk_products'] as List)
            .cast<Map<String, Object?>>()
            .map(ProductItem.fromMap)
            .toList(),
      );

  final IngredientItem ingredient;
  final ClinicalMonograph? monograph;
  final List<ProductItem> egProducts;
  final List<ProductItem> ukProducts;
}

@immutable
class DatabaseStats {
  const DatabaseStats({
    required this.totalProducts,
    required this.egProducts,
    required this.ukProducts,
    required this.totalIngredients,
    required this.totalMonographs,
    required this.totalChapters,
  });

  factory DatabaseStats.fromMap(Map<String, Object?> map) => DatabaseStats(
    totalProducts: map['total_products'] as int,
    egProducts: map['eg_products'] as int,
    ukProducts: map['uk_products'] as int,
    totalIngredients: map['total_ingredients'] as int,
    totalMonographs: map['total_monographs'] as int,
    totalChapters: map['total_chapters'] as int,
  );

  final int totalProducts;
  final int egProducts;
  final int ukProducts;
  final int totalIngredients;
  final int totalMonographs;
  final int totalChapters;
}

@immutable
class SearchSuggestion {
  const SearchSuggestion({
    required this.text,
    this.subtitle,
    this.market,
    required this.isIngredient,
    this.targetId,
  });

  final String text;
  final String? subtitle;
  final String? market;
  final bool isIngredient;
  final int? targetId;
}
