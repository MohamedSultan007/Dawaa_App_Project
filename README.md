# Dawaa

**Offline-first clinical drug monograph reference for Android**, built with Flutter and SQLite.

Dawaa provides fast, structured access to drug monographs completely offline—requiring **zero internet permission** and keeping all clinical data stored locally on the device.

---

## Key Features

- **100% Offline Architecture:** Ships with a pre-populated, compressed local database. No `INTERNET` permission is requested or required.
- **Structured Clinical Monographs:** Clean, numbered clinical sections with clear visual hierarchy for rapid lookup.
- **Accurate Filtering & Search:** Refined substance and formulation filtering (including zero false positives on injection filters for topical/shampoo products).
- **Verified Data Integrity:** Includes 202 preserved monograph corrections and seamless SQLite schema migrations (currently on DB v4).
- **Direct In-Place Upgrades:** Signed release builds support upgrading directly over previous versions without losing local state.

---

## Release Status (`v1.0.1+2`)

| Check | Status |
|---|---|
| Flutter Analyze | 0 issues |
| Unit & Widget Tests | 72 / 72 passed |
| Database Migration | v4 passed |
| Monograph Corrections | 202 preserved |
| `INTERNET` Permission | Absent |
| Release APK Size | 68.02 MB |

---

## Tech Stack

- **Framework:** Flutter (Dart)
- **Local Storage:** SQLite (pre-packaged compressed database with automated versioned migrations)
- **Data Pipeline:** Python (monograph formatting, clinical keyword extraction, and database packaging)

---

## Getting Started

### Prerequisites
- Flutter SDK (stable channel)
- Android SDK / JDK 17+

### Run Locally
```bash
git clone [https://github.com/MohamedSultan007/Dawaa_App_Progect.git](https://github.com/MohamedSultan007/Dawaa_App_Progect.git)
cd dawaa
flutter pub get
flutter run
```

### Run Tests & Static Analysis
```bash
flutter analyze
flutter test
```

### Build Release APK
Configure your local `android/key.properties` (excluded from version control), then run:
```bash
flutter build apk --release
```

---

## Download

Get the latest signed Android APK directly from the [Releases](https://github.com/MohamedSultan007/Dawaa_App_Progect/releases) page.

---

## Disclaimer

Dawaa is intended for informational and educational reference only. It does not replace professional medical advice, diagnosis, or treatment. Always consult a qualified healthcare professional before making clinical decisions.
