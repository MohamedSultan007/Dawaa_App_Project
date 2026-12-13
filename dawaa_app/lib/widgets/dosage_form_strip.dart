import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../data/dosage_form.dart';
import '../theme/dawaa_theme.dart';

class DosageFormStrip extends StatelessWidget {
  const DosageFormStrip({
    super.key,
    required this.forms,
    required this.selected,
    required this.onSelect,
    this.padding = EdgeInsets.zero,
  });

  final List<DosageFormFilter> forms;
  final DosageFormFilter selected;
  final ValueChanged<DosageFormFilter> onSelect;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    final c = DawaaColors.of(context);
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: padding,
      child: Row(
        spacing: 8,
        children: [
          for (final form in forms)
            ChoiceChip(
              avatar: Icon(
                form.icon,
                size: 17,
                color: selected == form ? c.secondaryAccent : c.secondaryText,
              ),
              label: Text(form.label),
              labelStyle: Theme.of(context).textTheme.labelMedium?.copyWith(
                color: selected == form ? c.secondaryAccent : c.secondaryText,
              ),
              side: BorderSide(
                color: selected == form ? c.skyBorder : c.border,
              ),
              backgroundColor: c.card,
              showCheckmark: false,
              selected: selected == form,
              onSelected: (active) {
                if (!active) return;
                HapticFeedback.selectionClick();
                onSelect(form);
              },
            ),
        ],
      ),
    );
  }
}
