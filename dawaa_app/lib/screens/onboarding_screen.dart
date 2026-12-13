import 'package:material_ui/material_ui.dart';

import '../state/app_settings.dart';
import '../theme/dawaa_theme.dart';
import '../widgets/brand_mark.dart';
import '../widgets/dawaa_pressable.dart';

class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key, required this.settings, this.onComplete});

  final AppSettings settings;
  final VoidCallback? onComplete;

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  bool _saving = false;

  Future<void> _start() async {
    if (_saving) return;
    setState(() => _saving = true);
    try {
      await widget.settings.setHasSeenOnboarding(true);
      if (mounted) widget.onComplete?.call();
    } catch (_) {
      if (!mounted) return;
      setState(() => _saving = false);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Could not save your preferences. Please try again.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final theme = Theme.of(context);
    final dark = theme.brightness == Brightness.dark;
    return Scaffold(
      backgroundColor: dark ? colors.canvas : colors.card,
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: CustomScrollView(
              slivers: [
                SliverPadding(
                  padding: const EdgeInsets.all(DawaaSpacing.section),
                  sliver: SliverFillRemaining(
                    hasScrollBody: false,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            const BrandMark(),
                            const SizedBox(width: 10),
                            Text('Dawaa', style: theme.textTheme.titleLarge),
                          ],
                        ),
                        _WelcomeHero(dark: dark),
                        const SizedBox(height: 24),
                        Text(
                          'Clinical Reference, Simplified',
                          style: theme.textTheme.headlineLarge?.copyWith(
                            fontSize: 34,
                            height: 1.16,
                            letterSpacing: -1,
                          ),
                        ),
                        const SizedBox(height: 14),
                        Text(
                          'Instant offline access to 51,021 Egyptian and UK BNF medicines, clinical monographs, equivalents, and therapeutic alternatives.',
                          style: theme.textTheme.bodyLarge?.copyWith(
                            color: colors.secondaryText,
                          ),
                        ),
                        const SizedBox(height: 32),
                        _WelcomeButton(onPressed: _saving ? null : _start),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _WelcomeHero extends StatelessWidget {
  const _WelcomeHero({required this.dark});
  final bool dark;

  @override
  Widget build(BuildContext context) => Expanded(
    child: Center(
      child: ClipRRect(
        borderRadius: BorderRadius.circular(DawaaRadius.card),
        child: AspectRatio(
          aspectRatio: 1,
          child: Image.asset(
            'assets/images/doctor_hero.jpg',
            fit: BoxFit.contain,
            excludeFromSemantics: true,
            color: dark ? const Color(0xFFC8D7E8) : null,
            colorBlendMode: BlendMode.modulate,
          ),
        ),
      ),
    ),
  );
}

class _WelcomeButton extends StatelessWidget {
  const _WelcomeButton({required this.onPressed});
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final dark = Theme.of(context).brightness == Brightness.dark;
    return DawaaPressable(
      child: FilledButton(
        onPressed: onPressed,
        style: FilledButton.styleFrom(padding: const EdgeInsets.all(8)),
        child: Row(
          children: [
            const SizedBox(width: 44),
            const Expanded(
              child: Text('Get Started', textAlign: TextAlign.center),
            ),
            CircleAvatar(
              radius: 22,
              backgroundColor: dark ? colors.canvas : colors.highlight,
              foregroundColor: dark ? colors.sky : DawaaColors.ink,
              child: const Icon(Icons.arrow_forward_outlined),
            ),
          ],
        ),
      ),
    );
  }
}
