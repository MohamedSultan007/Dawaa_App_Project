import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../theme/dawaa_theme.dart';
import 'dawaa_pressable.dart';

const marketLabels = {'ALL': 'All', 'EG': 'Egypt (EG)', 'UK': 'UK'};

const _duration = Duration(milliseconds: 140);

class DawaaSearchInput extends StatefulWidget {
  const DawaaSearchInput({
    super.key,
    required this.hint,
    required this.onChanged,
    this.controller,
    this.focusNode,
    this.onSubmitted,
    this.onClear,
    this.elevated = false,
  });
  final String hint;
  final TextEditingController? controller;
  final FocusNode? focusNode;
  final ValueChanged<String> onChanged;
  final ValueChanged<String>? onSubmitted;
  final VoidCallback? onClear;
  final bool elevated;

  @override
  State<DawaaSearchInput> createState() => _DawaaSearchInputState();
}

class _DawaaSearchInputState extends State<DawaaSearchInput> {
  TextEditingController? _local;
  TextEditingController get _input =>
      widget.controller ?? (_local ??= TextEditingController());

  @override
  void dispose() {
    _local?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => TextField(
    controller: _input,
    focusNode: widget.focusNode,
    autocorrect: false,
    enableSuggestions: false,
    textInputAction: TextInputAction.search,
    onChanged: widget.onChanged,
    onSubmitted: widget.onSubmitted,
    decoration: InputDecoration(
      fillColor: widget.elevated ? DawaaColors.of(context).card : null,
      isDense: !widget.elevated,
      contentPadding: widget.elevated
          ? null
          : const EdgeInsets.symmetric(vertical: 12),
      hintText: widget.hint,
      hintStyle: Theme.of(context).textTheme.bodySmall,
      prefixIcon: const Icon(Icons.search_outlined, size: 22),
      suffixIcon: ValueListenableBuilder(
        valueListenable: _input,
        builder: (_, value, _) => value.text.isEmpty
            ? const SizedBox.shrink()
            : IconButton(
                tooltip: 'Clear search',
                icon: const Icon(Icons.close_outlined, size: 20),
                onPressed: () {
                  _input.clear();
                  widget.onChanged('');
                  widget.onClear?.call();
                },
              ),
      ),
    ),
  );
}

class DawaaSegmentedControl<T> extends StatelessWidget {
  const DawaaSegmentedControl({
    super.key,
    required this.labels,
    required this.selected,
    required this.onSelect,
    this.chips = false,
    this.compact = false,
  });

  final Map<T, String> labels;
  final T selected;
  final ValueChanged<T> onSelect;
  final bool chips;
  final bool compact;

  void _select(T value) {
    if (selected == value) return;
    HapticFeedback.selectionClick();
    onSelect(value);
  }

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final label = Theme.of(context).textTheme.labelMedium
        ?.copyWith(fontWeight: FontWeight.w600);
    if (chips) {
      return Wrap(
        spacing: 8,
        runSpacing: 4,
        children: [
          for (final entry in labels.entries)
            ChoiceChip(
              label: Text(entry.value),
              labelStyle: label?.copyWith(
                color: selected == entry.key
                    ? colors.secondaryAccent
                    : colors.secondaryText,
              ),
              side: BorderSide(
                color: selected == entry.key ? colors.skyBorder : colors.border,
              ),
              backgroundColor: colors.card,
              selected: selected == entry.key,
              showCheckmark: false,
              materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
              onSelected: (_) => _select(entry.key),
            ),
        ],
      );
    }
    return DecoratedBox(
      decoration: ShapeDecoration(
        shape: DawaaRadius.pill,
        color: colors.softSurface,
      ),
      child: Padding(
        padding: const EdgeInsets.all(3),
        child: Row(
          mainAxisSize: compact ? MainAxisSize.min : MainAxisSize.max,
          children: [
            for (final entry in labels.entries)
              if (compact)
                _button(entry, colors, label)
              else
                Expanded(child: _button(entry, colors, label)),
          ],
        ),
      ),
    );
  }

  Widget _button(
    MapEntry<T, String> entry,
    DawaaColors colors,
    TextStyle? style,
  ) {
    final active = entry.key == selected;
    return Semantics(
      selected: active,
      child: TextButton(
        onPressed: () => _select(entry.key),
        style: TextButton.styleFrom(
          animationDuration: _duration,
          backgroundColor: active ? colors.cta : Colors.transparent,
          foregroundColor: active ? colors.onCta : colors.secondaryText,
          minimumSize: const Size(44, 40),
          tapTargetSize: MaterialTapTargetSize.shrinkWrap,
          textStyle: style?.copyWith(fontSize: compact ? 13 : 14),
          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 6),
        ),
        child: Text(entry.value, textAlign: TextAlign.center),
      ),
    );
  }
}

class DawaaEmptyState extends StatelessWidget {
  const DawaaEmptyState(this.message, {super.key, this.hint});
  final String message;
  final String? hint;

  @override
  Widget build(BuildContext context) {
    final type = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 12),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            Icons.search_off_outlined,
            color: DawaaColors.of(context).secondaryText,
            size: 36,
          ),
          const SizedBox(height: 12),
          Text(message, textAlign: TextAlign.center, style: type.titleMedium),
          if (hint != null)
            Text(hint!, textAlign: TextAlign.center, style: type.bodySmall),
        ],
      ),
    );
  }
}

class DawaaErrorState extends StatelessWidget {
  const DawaaErrorState(this.message, {super.key, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Center(
    child: Wrap(
      alignment: WrapAlignment.center,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 12,
      runSpacing: 8,
      children: [
        Text(
          message,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodyMedium,
        ),
        DawaaPressable(
          child: FilledButton(onPressed: onRetry, child: const Text('Retry')),
        ),
      ],
    ),
  );
}

class DawaaSectionHeader extends StatelessWidget {
  const DawaaSectionHeader(this.title, {super.key, this.trailing});
  final String title;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => SizedBox(
    width: double.infinity,
    child: Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 8,
      runSpacing: 6,
      children: [
        Text(title, style: Theme.of(context).textTheme.titleMedium),
        ?trailing,
      ],
    ),
  );
}

class DawaaFilterTransition extends StatelessWidget {
  const DawaaFilterTransition({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) => AnimatedSwitcher(
    duration: MediaQuery.disableAnimationsOf(context)
        ? Duration.zero
        : _duration,
    switchInCurve: Curves.easeOut,
    // Remove stale results immediately, including their tap targets.
    layoutBuilder: (current, _) => current ?? const SizedBox.shrink(),
    transitionBuilder: (child, animation) => FadeTransition(
      opacity: animation,
      child: SlideTransition(
        position: Tween(
          begin: const Offset(0, .018),
          end: Offset.zero,
        ).animate(animation),
        child: child,
      ),
    ),
    child: child,
  );
}
