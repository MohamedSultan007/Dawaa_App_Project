import 'package:material_ui/material_ui.dart';

import '../theme/dawaa_theme.dart';

// Each specialty keeps its hue, with lighter ink on graphite.
const _specialties = {
  '01': (Icons.restaurant_outlined, Color(0xFF087D6B), Color(0xFF5EEAD4)),
  '02': (Icons.favorite_border_outlined, Color(0xFFD43F5C), Color(0xFFFF8FA5)),
  '03': (Icons.air_outlined, Color(0xFF0084A4), Color(0xFF62DFF7)),
  '04': (Icons.psychology_outlined, Color(0xFF8051C5), Color(0xFFC4A1FF)),
  '05': (Icons.coronavirus_outlined, Color(0xFF0284C7), Color(0xFF38BDF8)),
  '06': (Icons.bloodtype_outlined, Color(0xFF4A59CC), Color(0xFF9EAFFF)),
  '07': (Icons.pregnant_woman_outlined, Color(0xFFBD4087), Color(0xFFF9A8D4)),
  '08': (Icons.biotech_outlined, Color(0xFF8B48A0), Color(0xFFDBA2EF)),
  '09': (Icons.water_drop_outlined, Color(0xFFB94333), Color(0xFFFFA58F)),
  '10': (
    Icons.accessibility_new_outlined,
    Color(0xFFC36509),
    Color(0xFFFFB962),
  ),
  '11': (Icons.visibility_outlined, Color(0xFF007E8F), Color(0xFF5EDAE8)),
  '12': (Icons.hearing_outlined, Color(0xFF306EB2), Color(0xFF89BFFF)),
  '13': (Icons.back_hand_outlined, Color(0xFFC74869), Color(0xFFFFA6B8)),
  '14': (Icons.vaccines_outlined, Color(0xFF317A50), Color(0xFF83DCA4)),
  '15': (Icons.masks_outlined, Color(0xFF52699E), Color(0xFFA4BEFF)),
  '16': (Icons.local_pharmacy_outlined, Color(0xFF137D7B), Color(0xFF73DDCA)),
};

class BnfChapterIcon extends StatelessWidget {
  const BnfChapterIcon(this.code, {super.key, this.large = false});
  final bool large;
  final String code;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final (icon, day, night) =
        _specialties[code] ??
        (Icons.medical_services_outlined, colors.interactive, colors.sky);
    final dark = Theme.of(context).brightness == Brightness.dark;
    final accent = dark ? night : day;
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: Color.alphaBlend(
          accent.withValues(alpha: dark ? .16 : .11),
          colors.card,
        ),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Icon(icon, color: accent, size: large ? 32 : 24),
    );
  }
}
