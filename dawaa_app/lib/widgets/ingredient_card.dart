import 'package:material_ui/material_ui.dart';

import '../data/models.dart';
import '../theme/dawaa_theme.dart';
import 'clinical_card.dart';
import 'market_badge.dart';

class IngredientCard extends StatelessWidget {
  const IngredientCard({
    super.key,
    required this.ingredient,
    this.onTap,
    this.market,
    this.detail = false,
    this.breadcrumb,
  });

  final String? market;
  final bool detail;
  final Widget? breadcrumb;
  final IngredientItem ingredient;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final common = ingredient.popularityScore >= CommonBadge.threshold;
    final count = ingredient.productCount;
    final countPill = ClinicalPill(
      '$count ${count == 1 ? 'product' : 'products'}',
    );
    if (detail) {
      final colors = DawaaColors.of(context);
      final type = Theme.of(context).textTheme;
      final availability = switch (ingredient.sourceMarkets) {
        'EG' => 'Egypt Only',
        'UK' => 'UK Only',
        _ => 'Egypt & UK',
      };
      return Card(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: colors.border),
        ),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(ingredient.displayName, style: type.headlineMedium),
              if (ingredient.drugClass?.trim().isNotEmpty ?? false)
                Text(ingredient.drugClass!, style: type.bodyMedium),
              const SizedBox(height: 12),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  ClinicalPill(availability, colors: colors.ukMarket),
                  countPill,
                  if (common) const CommonBadge(),
                ],
              ),
              if (breadcrumb != null) ...[
                const SizedBox(height: 12),
                breadcrumb!,
              ],
            ],
          ),
        ),
      );
    }
    final brands = market == 'UK'
        ? ingredient.ukProductCount
        : ingredient.egProductCount;
    final preview = ingredient.topEgBrands;
    return ClinicalCard(
      preview: market == 'EG' && preview != null && preview.trim().isNotEmpty
          ? 'Top EG brands: $preview'
          : null,
      title: ingredient.displayName,
      subtitle: ingredient.drugClass,
      onTap: onTap,
      metadata: [
        if (market != null)
          ClinicalPill('$brands $market ${brands == 1 ? 'brand' : 'brands'}')
        else
          countPill,
        if (market == null)
          for (final market in ['EG', 'UK'])
            if (ingredient.sourceMarkets == 'BOTH' ||
                ingredient.sourceMarkets == market)
              MarketBadge(market),
        if (common) const CommonBadge(),
        if (ingredient.hasMonograph)
          ClinicalPill('Monograph', colors: DawaaColors.of(context).ukMarket),
      ],
    );
  }
}
