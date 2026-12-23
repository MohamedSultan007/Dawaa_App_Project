import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

class AppSettings extends ChangeNotifier {
  AppSettings._(this._preferences)
    : _themeMode = switch (_preferences.getString('themeMode')) {
        'light' => ThemeMode.light,
        'dark' => ThemeMode.dark,
        'system' => ThemeMode.system,
        _ => ThemeMode.light,
      },
      _textScale = _preferences.getDouble('textScale') ?? 1.0,
      _defaultMarket = _preferences.getString('defaultMarket') ?? 'EG',
      _hasSeenOnboarding = _preferences.getBool('hasSeenOnboarding') ?? false,
      _recentSearches = _dedupeSearches(
        _preferences.getStringList('recentSearches') ?? const <String>[],
      ),
      _bookmarks = _readIds(_preferences, 'bookmarks'),
      _recents = _readIds(_preferences, 'recents').take(maxRecents).toList() {
    if (!textScales.contains(_textScale)) _textScale = 1.0;
    if (!markets.contains(_defaultMarket)) _defaultMarket = 'EG';
  }

  static Future<AppSettings> load() async =>
      AppSettings._(await SharedPreferences.getInstance());

  static const textScales = [0.9, 1.0, 1.15, 1.3];
  static const markets = ['ALL', 'EG', 'UK'];
  static const maxSearches = 8;
  static const maxRecents = 20;

  final SharedPreferences _preferences;
  Future<void> _pending = Future<void>.value();
  bool _disposed = false;

  ThemeMode _themeMode;
  double _textScale;
  String _defaultMarket;
  bool _hasSeenOnboarding;
  List<int> _bookmarks;
  List<int> _recents;
  List<String> _recentSearches;

  ThemeMode get themeMode => _themeMode;
  double get textScale => _textScale;
  String get defaultMarket => _defaultMarket;
  bool get hasSeenOnboarding => _hasSeenOnboarding;
  List<int> get bookmarks => List.unmodifiable(_bookmarks);
  List<String> get recentSearches => List.unmodifiable(_recentSearches);
  List<int> get recents => List.unmodifiable(_recents);

  Future<void> setThemeMode(ThemeMode mode) => _enqueue(() async {
    if (mode == _themeMode) return;
    _checkSaved(await _preferences.setString('themeMode', mode.name));
    _themeMode = mode;
    _notify();
  });

  Future<void> setTextScale(double scale) {
    if (!textScales.contains(scale)) {
      throw ArgumentError.value(scale, 'scale', 'Unsupported text scale');
    }
    return _enqueue(() async {
      if (scale == _textScale) return;
      _checkSaved(await _preferences.setDouble('textScale', scale));
      _textScale = scale;
      _notify();
    });
  }

  Future<void> setDefaultMarket(String market) {
    if (!markets.contains(market)) {
      throw ArgumentError.value(market, 'market', 'Unsupported market');
    }
    return _enqueue(() async {
      if (market == _defaultMarket) return;
      _checkSaved(await _preferences.setString('defaultMarket', market));
      _defaultMarket = market;
      _notify();
    });
  }

  Future<void> setHasSeenOnboarding(bool seen) => _enqueue(() async {
    if (seen == _hasSeenOnboarding) return;
    _checkSaved(await _preferences.setBool('hasSeenOnboarding', seen));
    _hasSeenOnboarding = seen;
    _notify();
  });

  Future<void> toggleBookmark(int id) => _enqueue(() async {
    final updated = [..._bookmarks];
    if (!updated.remove(id)) updated.add(id);
    await _saveIds('bookmarks', updated);
    _bookmarks = updated;
    _notify();
  });

  Future<void> recordRecent(int id) => _enqueue(() async {
    if (_recents.firstOrNull == id) return;
    final updated = [
      id,
      ..._recents.where((recent) => recent != id),
    ].take(maxRecents).toList();
    await _saveIds('recents', updated);
    _recents = updated;
    _notify();
  });

  Future<void> recordSearch(String query) => _enqueue(() async {
    final text = query.trim().replaceAll(RegExp(r'\s+'), ' ');
    if (text.isEmpty) return;
    final updated = _dedupeSearches([text, ..._recentSearches]);
    var unchanged = updated.length == _recentSearches.length;
    for (var i = 0; unchanged && i < updated.length; i++) {
      unchanged = updated[i] == _recentSearches[i];
    }
    if (unchanged) return;
    await _saveSearches(updated);
  });

  static List<String> _dedupeSearches(Iterable<String> raw) {
    final seen = <String>{};
    final result = <String>[];
    for (final entry in raw) {
      final normalized = entry.trim().replaceAll(RegExp(r'\s+'), ' ');
      if (normalized.isEmpty) continue;
      if (seen.add(normalized.toLowerCase())) {
        result.add(normalized);
        if (result.length >= maxSearches) break;
      }
    }
    return result;
  }

  Future<void> clearRecentSearches() => _enqueue(() => _saveSearches([]));

  Future<void> _saveSearches(List<String> searches) async {
    _checkSaved(await _preferences.setStringList('recentSearches', searches));
    _recentSearches = searches;
    _notify();
  }

  Future<void> clearRecents() => _enqueue(() async {
    if (_recents.isEmpty) return;
    await _saveIds('recents', const []);
    _recents = [];
    _notify();
  });

  Future<void> clearBookmarks() => _enqueue(() async {
    if (_bookmarks.isEmpty) return;
    await _saveIds('bookmarks', const []);
    _bookmarks = [];
    _notify();
  });

  Future<void> _enqueue(Future<void> Function() write) {
    // Later updates still run if a write fails.
    final operation = _pending.then((_) => write());
    _pending = operation.then<void>(
      (_) {},
      onError: (Object _, StackTrace _) {},
    );
    return operation;
  }

  static List<int> _readIds(SharedPreferences preferences, String key) =>
      (preferences.getStringList(key) ?? const <String>[])
          .map(int.tryParse)
          .whereType<int>()
          .toSet()
          .toList();

  Future<void> _saveIds(String key, List<int> ids) async {
    _checkSaved(
      await _preferences.setStringList(
        key,
        ids.map((id) => id.toString()).toList(),
      ),
    );
  }

  static void _checkSaved(bool saved) {
    if (!saved) throw StateError('Could not save app settings.');
  }

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
