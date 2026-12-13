import 'package:material_ui/material_ui.dart';

import '../theme/dawaa_theme.dart';
import '../widgets/brand_mark.dart';
import '../widgets/dawaa_ui.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key, this.onRetry, this.extracting = false});
  final bool extracting;

  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final colors = DawaaColors.of(context);
    final type = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(DawaaSpacing.section),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DecoratedBox(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(24),
                    boxShadow: [
                      BoxShadow(
                        color: colors.sky.withValues(alpha: .22),
                        blurRadius: 36,
                        offset: const Offset(0, 8),
                      ),
                    ],
                  ),
                  child: const BrandMark(size: 96, radius: 24),
                ),
                const SizedBox(height: 16),
                Text('Dawaa', style: type.displaySmall),
                const SizedBox(height: 28),
                if (onRetry == null) ...[
                  SizedBox.square(
                    dimension: 34,
                    child: CircularProgressIndicator(
                      strokeWidth: 3,
                      strokeCap: StrokeCap.round,
                      color: colors.sky,
                      backgroundColor: colors.selected,
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    extracting
                        ? 'Preparing offline database...'
                        : 'Loading clinical reference...',
                    style: type.bodySmall,
                    textAlign: TextAlign.center,
                  ),
                ] else
                  DawaaErrorState(
                    'Could not prepare Dawaa for offline use.',
                    onRetry: onRetry!,
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
