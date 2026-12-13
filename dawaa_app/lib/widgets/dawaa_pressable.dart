import 'package:material_ui/material_ui.dart';

/// Keeps the child's own tap, focus and semantics handling intact.
class DawaaPressable extends StatefulWidget {
  const DawaaPressable({super.key, required this.child});

  final Widget child;

  @override
  State<DawaaPressable> createState() => _DawaaPressableState();
}

class _DawaaPressableState extends State<DawaaPressable> {
  int? _pointer;
  Offset _origin = Offset.zero;

  void _release(PointerEvent event) {
    if (_pointer == event.pointer) setState(() => _pointer = null);
  }

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return widget.child;
    return Listener(
      onPointerDown: (event) {
        if (_pointer != null) return;
        _origin = event.position;
        setState(() => _pointer = event.pointer);
      },
      onPointerMove: (event) {
        if ((event.position - _origin).distanceSquared > 144) _release(event);
      },
      onPointerCancel: _release,
      onPointerUp: _release,
      child: AnimatedScale(
        scale: _pointer == null ? 1 : .98,
        duration: const Duration(milliseconds: 90),
        curve: Curves.easeOut,
        child: widget.child,
      ),
    );
  }
}
