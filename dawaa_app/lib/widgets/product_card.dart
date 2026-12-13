import 'package:material_ui/material_ui.dart';

import '../data/models.dart';
import 'clinical_card.dart';
import 'market_badge.dart';

class ProductCard extends StatelessWidget {
  const ProductCard({
    super.key,
    required this.product,
    this.onTap,
    this.compact = false,
  });

  final ProductItem product;
  final VoidCallback? onTap;
  final bool compact;

  @override
  Widget build(BuildContext context) => ClinicalCard(
    title: product.tradeName,
    subtitle: product.scientificName,
    onTap: onTap,
    compact: compact,
    metadata: [
      MarketBadge(product.market),
      if (product.popularityScore >= CommonBadge.threshold) const CommonBadge(),
      if (!compact && (product.route?.trim().isNotEmpty ?? false))
        RouteChip(product.route!),
      if (product.isEgypt && (product.priceEgp ?? 0) > 0)
        PricePill(product.priceEgp!),
      if (!compact) ClinicalPill('BNF ${product.bnfChapterCode}'),
    ],
  );
}
