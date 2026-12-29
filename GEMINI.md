---
description: Reguły wersjonowania, budowania i niezmienniki techniczne projektu AC Mirror.
---

# AC Mirror — Reguły projektu

## Wersjonowanie przy nowych buildach (obowiązkowe)
- Przed każdym nowym zbudowaniem aplikacji Android (APK) **zawsze podbij numer wersji**:
  - w `app/build.gradle.kts` zwiększ `versionCode` (+1) oraz `versionName` (np. `1.1.0` -> `1.1.1` dla poprawek lub `1.2.0` dla nowych funkcji), aby wygenerowany plik miał nową wersję w nazwie (`app/build/outputs/apk/debug/AC_Mirror_v.<versionName>.apk`),
  - usuń stary plik `AC_Mirror_v.*.apk` z `app/build/outputs/apk/debug/`, aby w folderze wyjściowym była wyłącznie najnowsza kompilacja,
  - zsynchronizuj numer wersji w `app/src/main/assets/ui/index.html` (`#appVersionHint`) oraz w `server/ac_mirror_host.py` (pole `version` w `/api/ping` i banner startowy).

## Niezmienniki techniczne (nie łamać przy refaktorach)
- **Android Accessibility (`targetSdk 35`):** `MirrorAccessibilityService` w `app/src/main/AndroidManifest.xml` musi zachować `android:exported="true"` (z `android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"`).
- **Współrzędne dotyku z `Service`:** w `MirrorAccessibilityService` pobieraj wymiary ekranu przez `DisplayManager.getDisplay(DEFAULT_DISPLAY).getRealMetrics()`, a gesty kliknięcia wysyłaj z minimalnym przesunięciem (`>= 0.5 px`) i fallbackiem `ACTION_CLICK` po drzewie Accessibility.
- **HTTP/1.1 Keep-Alive + CORS:** w `MirrorHttpServer.kt` i `server/ac_mirror_host.py` odpowiedzi `204 No Content` (preflight `OPTIONS`) nie mogą zawierać `Content-Length` ani `Content-Type`.
- **Windows EXE:** `start_ac_mirror.bat` preferuje `desktop/dist/AC Mirror.exe` nad skryptem Pythona — po zmianach w `server/` lub `desktop/` sprawdź czy istnieje `AC Mirror.exe` i poinformuj o potrzebie przebudowy przez `desktop/build_exe.bat` (jeśli proces jest uruchomiony w zasobniku).
