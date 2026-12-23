import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../theme/dawaa_theme.dart';
import '../widgets/dawaa_ui.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key, this.onRetry, this.extracting = false});
  static const backgroundColor = Color(0xFF20B5F3);
  static const emblemAsset = 'assets/images/splash_logo_transparent.png';

  final bool extracting;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final type = Theme.of(context).textTheme;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: const SystemUiOverlayStyle(
        statusBarColor: backgroundColor,
        systemNavigationBarColor: backgroundColor,
        statusBarIconBrightness: Brightness.light,
        systemNavigationBarIconBrightness: Brightness.light,
      ),
      child: Scaffold(
        backgroundColor: backgroundColor,
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(DawaaSpacing.section),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Image.asset(
                    emblemAsset,
                    width: 288,
                    height: 288,
                    fit: BoxFit.contain,
                    excludeFromSemantics: true,
                  ),
                  const SizedBox(height: 12),
                  if (onRetry == null) ...[
                    SizedBox.square(
                      dimension: 34,
                      child: CircularProgressIndicator(
                        strokeWidth: 3,
                        strokeCap: StrokeCap.round,
                        color: Colors.white,
                        backgroundColor: Colors.white.withValues(alpha: .28),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      extracting
                          ? 'Preparing offline database...'
                          : 'Loading clinical reference...',
                      style: type.bodySmall?.copyWith(
                        color: Colors.white.withValues(alpha: .92),
                      ),
                      textAlign: TextAlign.center,
                    ),
                  ] else
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(DawaaSpacing.inset),
                        child: DawaaErrorState(
                          'Could not prepare Dawaa for offline use.',
                          onRetry: onRetry!,
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
