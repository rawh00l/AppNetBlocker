<div align="center">

# AppNetBlocker (ANB)

**Ultra-minimal per-application internet firewall for Windows & Android**

[![Release](https://img.shields.io/github/v/release/rawh00l/AppNetBlocker?style=for-the-badge&color=0A84FF)](https://github.com/rawh00l/AppNetBlocker/releases)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](DOWNLOADS.md#1-windows-desktop-exe)
[![Android Universal](https://img.shields.io/badge/Android%20Full-7.0%2B%20Universal-3DDC84?style=for-the-badge&logo=android&logoColor=white)](DOWNLOADS.md#2-android--full-universal-build-emulator--arm--old-phones)
[![Android ARM](https://img.shields.io/badge/Android%20ARM-arm64%20%2B%20armv7-28CD41?style=for-the-badge&logo=android&logoColor=white)](DOWNLOADS.md#3-android--arm-only-build-arm64-v8a--armeabi-v7a)
[![License: MIT](https://img.shields.io/badge/License-MIT-34C759?style=for-the-badge)](LICENSE)

Cut or restore internet access for any installed desktop app, Windows Store package, Edge PWA, or Android app with a single tap — crafted in a clean iOS / macOS System Settings aesthetic with zero telemetry and zero bloat.

[Downloads & Release History](DOWNLOADS.md) • [All GitHub Releases](https://github.com/rawh00l/AppNetBlocker/releases) • [Privacy Policy](PRIVACY.md) • [Terms of Service](TERMS.md) • [Changelog](CHANGELOG.md)

</div>

---

## Downloads & Version History

All previous releases (`v2.0.0`, `v2.0.1`, `v2.0.2`, `v2.1.0`) remain archived and downloadable on GitHub. Choose your target platform:

### 1. Windows Desktop (`.exe`)
- **Latest (`v2.1.0`)**: [AppNetBlocker-Windows-v2.1.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.1.0/AppNetBlocker-Windows-v2.1.0.exe) — Windows 10/11 (x64), portable standalone executable with UAC admin elevation.
- **Full Windows History**: [View all Windows releases (v2.0.0 – v2.1.0)](DOWNLOADS.md#1-windows-desktop-exe)

### 2. Android Full Universal Build (`EMULATOR + ARM + OLD PHONES`)
- **Latest (`v2.1.0`)**: [ANB-Android-Universal-v2.1.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.1.0/ANB-Android-Universal-v2.1.0.apk) — Android 7.0+ (API 24+), includes `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64` (best for emulators & older Android phones).
- **Full Universal History**: [View all Android Universal releases (v2.0.0 – v2.1.0)](DOWNLOADS.md#2-android--full-universal-build-emulator--arm--old-phones)

### 3. Android ARM-Only Build (`arm64-v8a + armeabi-v7a` Phones)
- **Latest (`v2.1.0`)**: [ANB-Android-ARM-v2.1.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.1.0/ANB-Android-ARM-v2.1.0.apk) — Android 7.0+ (API 24+), dedicated lean ARM phone build without emulator x86 libraries.
- **Full ARM History**: [View ARM-Only releases & archive](DOWNLOADS.md#3-android--arm-only-build-arm64-v8a--armeabi-v7a)

---

## Key Features

- **Ultra-Minimal System Settings Aesthetic**: Compact, zero-clutter layout with custom-painted vector icons, smooth `InOutCubic` animated pill switches, and real-time `Active` / `Blocked` status pills.
- **5 Curated Themes (`System` + 4 Presets)**: Auto-adaptive **System** theme (follows Windows / Android Light & Dark mode), plus **Obsidian Dark**, **Pure AMOLED**, **Midnight Slate**, and **Light**.
- **GitHub Releases Auto-Updater & First-Run What's New**: Automatic background update checks matched to your build variant, release notes preview, and a clean **What's New** dialog shown the first time a new version launches.
- **Safety & Power Controls**: One-click **Restore All Blocked Apps**, system tray mode (Windows), custom `.exe` picker, and right-click Rule & Endpoint inspector.
- **100% Local & Private**: No accounts, no tracking, no packet inspection, no external servers. Built-in **About**, **Privacy Policy**, and **Terms of Service** inside Settings.

---

## How It Works

### Windows 4-Layer Universal Blocker
Standard desktop `.exe` apps, UWP/Store AppContainer packages (e.g., WhatsApp, Apple Music), and browser-hosted PWAs (e.g., Instagram, Photoshop Web) handle networking differently on Windows. AppNetBlocker unifies all of them automatically:
1. **Executable Rules**: Paired Inbound & Outbound Windows Defender Firewall block rules via `netsh advfirewall` for primary and companion binaries.
2. **Store / AppContainer Shield**: `PackageFamilyName` block rules via `NetSecurity` plus temporary suppression of default Allow rules.
3. **DNS / Hosts Loopback Redirection**: Managed `0.0.0.0` routing for PWA/hosted app service endpoints with instant `DnsFlushResolverCache()` for immediate cutoffs without affecting general web browsing.
4. **Socket & Process Teardown**: Terminates active app workers / PWA helpers so persistent TCP & WebSocket connections drop immediately.

### Android Rootless `VpnService` Firewall (**ANB**)
- Uses Android's `VpnService.Builder.addAllowedApplication(packageName)` strictly for blocked packages.
- **Blocked apps** are routed into a local in-memory blackhole TUN interface that discards packets immediately on-device.
- **Allowed apps** completely bypass the local interface and connect natively at full speed with zero battery or bandwidth overhead.

---

## Project Structure

```text
AppNetBlocker/
├── main.py                  # Windows entry point (DPI, UAC, AppUserModelId)
├── ui.py                    # PyQt6 UI, ElidedLabels, System theme, What's New & Legal modals
├── scanner.py               # Windows Store, Start Menu, Registry & PWA domain discovery
├── firewall.py              # 4-layer Windows Defender Firewall & hosts controller
├── elevation.py             # Windows UAC admin elevation helper
├── themes.py                # System (Windows registry), Obsidian, AMOLED, Midnight & Light
├── updater.py               # GitHub Releases version check & binary downloader
├── settings_manager.py      # Persistent %APPDATA% settings JSON store
├── legal_content.py         # Built-in About, Terms & Privacy copy
├── build.py / build.bat     # Standalone PyInstaller build pipeline
├── DOWNLOADS.md             # Platform-separated downloads & full version history
├── PRIVACY.md / TERMS.md    # Standalone legal documentation
└── android/                 # Native Kotlin + Jetpack Compose Android app (ANB)
    ├── app/build.gradle.kts # minSdk 24, 'universal' & 'arm' productFlavors
    ├── app/src/main/kotlin/com/rawh00l/appnetblocker/
    │   ├── vpn/FirewallVpnService.kt
    │   ├── data/{AppScanner,PrefsManager,UpdateChecker,LegalDocs}.kt
    │   └── ui/{AppNetBlockerApp,MainViewModel,components,theme}/
    └── gradlew.bat
```

---

## Building from Source

### Windows (.exe)
```powershell
pip install -r requirements.txt
python build.py
# Output: dist\AppNetBlocker.exe
```

### Android (.apk — Universal & ARM Flavors)
```powershell
cd android
.\gradlew.bat assembleUniversalDebug assembleArmDebug
# Outputs:
#   app\build\outputs\apk\universal\debug\app-universal-debug.apk
#   app\build\outputs\apk\arm\debug\app-arm-debug.apk
```

---

## License
Released under the [MIT License](LICENSE).
