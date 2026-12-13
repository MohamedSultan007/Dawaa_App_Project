import 'package:material_ui/material_ui.dart';

class BrandMark extends StatelessWidget {
  const BrandMark({super.key, this.size = 36, this.radius = 10});
  final double size;
  final double radius;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(radius),
    child: Image.asset(
      'assets/images/dawaa_logo.png',
      width: size,
      height: size,
      cacheWidth: 216,
      excludeFromSemantics: true,
    ),
  );
}
