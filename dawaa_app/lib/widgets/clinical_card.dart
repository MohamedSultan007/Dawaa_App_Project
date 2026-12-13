import 'package:material_ui/material_ui.dart';

import '../theme/dawaa_theme.dart';

class ClinicalCard extends StatelessWidget {
  const ClinicalCard({
    super.key,
    required this.title,
    required this.subtitle,
    required this.metadata,
    this.onTap,
    this.preview,
    this.compact = false,
  });

  final String? preview;
  final String title;
  final String? subtitle;
  final List<Widget> metadata;
  final VoidCallback? onTap;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final type = Theme.of(context).textTheme;
    final colors = DawaaColors.of(context);
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: EdgeInsets.all(
            compact ? DawaaSpacing.gap : DawaaSpacing.inset,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: type.titleMedium,
              ),
              if (subtitle?.trim().isNotEmpty ?? false) ...[
                const SizedBox(height: 4),
                Text(
                  subtitle!,
                  style: type.bodySmall,
                  maxLines: compact ? 1 : 2,
                  overflow: TextOverflow.ellipsis,
                ),
              ],
              if (preview != null) ...[
                const SizedBox(height: 8),
                Text(
                  preview!,
                  style: type.bodySmall?.copyWith(
                    color: colors.secondaryAccent,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
              const SizedBox(height: 10),
              Wrap(spacing: 6, runSpacing: 6, children: metadata),
            ],
          ),
        ),
      ),
    );
  }
}
