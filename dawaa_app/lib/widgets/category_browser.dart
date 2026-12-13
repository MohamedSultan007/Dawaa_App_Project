import 'package:material_ui/material_ui.dart';

import 'dawaa_ui.dart';

class CategoryLoader<T extends Object> extends StatefulWidget {
  const CategoryLoader({super.key, required this.load, required this.builder});
  final Future<T> Function() load;
  final Widget Function(T data) builder;

  @override
  State<CategoryLoader<T>> createState() => _CategoryLoaderState<T>();
}

class _CategoryLoaderState<T extends Object> extends State<CategoryLoader<T>> {
  late Future<T> _data = widget.load();

  @override
  Widget build(BuildContext context) => FutureBuilder<T>(
    future: _data,
    builder: (context, snapshot) {
      if (snapshot.connectionState != ConnectionState.done) {
        return const Center(child: CircularProgressIndicator());
      }
      if (snapshot.hasError) {
        return DawaaErrorState(
          'Could not load this category.',
          onRetry: () => setState(() => _data = widget.load()),
        );
      }
      return widget.builder(snapshot.requireData);
    },
  );
}

AppBar categoryAppBar(BuildContext context, String name, String breadcrumb) {
  final type = Theme.of(context).textTheme;
  final levels = breadcrumb.contains(' > ') ? 2 : 1;
  return AppBar(
    toolbarHeight: MediaQuery.textScalerOf(context)
        .scale(levels == 2 ? 98 : 84),
    title: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          name,
          style: type.titleMedium,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        if (breadcrumb.isNotEmpty)
          Text(
            breadcrumb,
            style: type.bodySmall,
            maxLines: levels,
            overflow: TextOverflow.ellipsis,
          ),
      ],
    ),
  );
}
