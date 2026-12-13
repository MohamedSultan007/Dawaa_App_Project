import 'package:material_ui/material_ui.dart';

import '../data/models.dart';
import '../theme/dawaa_theme.dart';
import 'dawaa_pressable.dart';
import 'dawaa_ui.dart';
import 'product_card.dart';

class QuickLookups extends StatelessWidget {
  const QuickLookups({super.key, required this.onLookup});
  final ValueChanged<String> onLookup;

  static const names = [
    'Amlodipine',
    'Augmentin',
    'Omeprazole',
    'Metformin',
    'Domperidone',
    'Gliclazide',
    'Mebeverine',
    'Paracetamol',
  ];

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const DawaaSectionHeader('Quick Clinical Lookups'),
        const SizedBox(height: 10),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final name in names)
              DawaaPressable(
                child: ActionChip(
                  label: Text(name),
                  labelStyle: type.labelMedium?.copyWith(fontSize: 13),
                  backgroundColor: colors.card,
                  materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  onPressed: () => onLookup(name),
                ),
              ),
          ],
        ),
      ],
    );
  }
}

class SavedProducts extends StatelessWidget {
  const SavedProducts({
    super.key,
    required this.title,
    required this.products,
    required this.onOpen,
    this.onClear,
  });

  final String title;
  final Future<List<ProductItem>> products;
  final ValueChanged<ProductItem> onOpen;
  final VoidCallback? onClear;

  @override
  Widget build(BuildContext context) => SliverMainAxisGroup(
    slivers: [
      SliverToBoxAdapter(
        child: Padding(
          padding: const EdgeInsets.only(top: 18, bottom: 8),
          child: DawaaSectionHeader(
            title,
            trailing: onClear == null
                ? null
                : TextButton(onPressed: onClear, child: const Text('Clear')),
          ),
        ),
      ),
      FutureBuilder<List<ProductItem>>(
        future: products,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return const SliverToBoxAdapter(
              child: Text('Could not load medicines.'),
            );
          }
          if (snapshot.connectionState != ConnectionState.done) {
            return const SliverToBoxAdapter(child: LinearProgressIndicator());
          }
          final items = snapshot.requireData;
          return SliverList.separated(
            itemCount: items.length,
            separatorBuilder: (_, _) => const SizedBox(height: 8),
            itemBuilder: (context, index) => ProductCard(
              product: items[index],
              compact: true,
              onTap: () => onOpen(items[index]),
            ),
          );
        },
      ),
    ],
  );
}

class RecentSearches extends StatelessWidget {
  const RecentSearches({
    super.key,
    required this.searches,
    required this.onClear,
    required this.onLookup,
  });
  final List<String> searches;
  final VoidCallback onClear;
  final ValueChanged<String> onLookup;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      DawaaSectionHeader(
        'Recent Searches',
        trailing: IconButton(
          tooltip: 'Clear recent searches',
          icon: const Icon(Icons.clear_all_outlined),
          onPressed: onClear,
        ),
      ),
      SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          spacing: 8,
          children: [
            for (final query in searches)
              DawaaPressable(
                child: ActionChip(
                  avatar: const Icon(Icons.history_outlined, size: 17),
                  label: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 200),
                    child: Text(
                      query,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  onPressed: () => onLookup(query),
                ),
              ),
          ],
        ),
      ),
      const SizedBox(height: 8),
    ],
  );
}
