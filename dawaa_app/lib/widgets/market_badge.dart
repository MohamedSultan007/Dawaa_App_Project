import 'package:material_ui/material_ui.dart';

import '../theme/dawaa_theme.dart';

class ClinicalPill extends StatelessWidget {
  const ClinicalPill(this.label, {super.key, this.colors});

  final String label;
  final DawaaBadgeColors? colors;

  @override
  Widget build(BuildContext context) {
    final palette = DawaaColors.of(context);
    return DecoratedBox(
      decoration: ShapeDecoration(
        shape: DawaaRadius.pill,
        color: colors?.background ?? palette.softSurface,
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        child: Text(
          label,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: Theme.of(context).textTheme.labelSmall?.copyWith(
            color: colors?.foreground ?? palette.secondaryText,
            fontSize: 12,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
    );
  }
}

class CommonBadge extends StatelessWidget {
  const CommonBadge({super.key});

  static const threshold = 900;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    return ClinicalPill(
      'Common',
      colors: (foreground: colors.secondaryAccent, background: colors.selected),
    );
  }
}

class MarketBadge extends StatelessWidget {
  const MarketBadge(this.market, {super.key});

  final String market;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    return ClinicalPill(
      market,
      colors: market == 'EG' ? colors.egMarket : colors.ukMarket,
    );
  }
}

class PricePill extends StatelessWidget {
  const PricePill(this.price, {super.key});

  final double price;

  @override
  Widget build(BuildContext context) {
    final value = price.toStringAsFixed(2).replaceFirst(RegExp(r'\.00$'), '');
    return ClinicalPill('EGP $value', colors: DawaaColors.of(context).egMarket);
  }
}

class RouteChip extends StatelessWidget {
  const RouteChip(this.route, {super.key});
  final String route;

  @override
  Widget build(BuildContext context) => ClinicalPill(route);
}
