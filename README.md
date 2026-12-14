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

All previous releases (`v2.0.0`, `v2.0.1`, `v2.0.2`, `v2.1.0`, `v3.0.0`) remain archived and downloadable on GitHub. Choose your target platform:

### 1. Windows Desktop (`.exe`)
- **Latest (`v3.0.0` Setup — Recommended)**: [AppNetBlocker-Setup-v3.0.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/AppNetBlocker-Setup-v3.0.0.exe) — Native installer (`Program Files`, **Installed Apps** entry, Start Menu, Uninstaller, and 1-time **Permanent Service** setup for **zero UAC on future launches**).
- **Latest (`v3.0.0` Portable)**: [AppNetBlocker-Portable-v3.0.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/AppNetBlocker-Portable-v3.0.0.exe) — Standalone single-file executable (zero UAC popup on open; lets you choose Permanent Service or Temporary Access inside Settings).
- **Full Windows History**: [View all Windows releases (v2.0.0 – v3.0.0)](DOWNLOADS.md#1-windows-desktop-exe)

### 2. Android Full Universal Build (`EMULATOR + ARM + OLD PHONES`)
- **Latest (`v3.0.0`)**: [ANB-Android-Universal-v3.0.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/ANB-Android-Universal-v3.0.0.apk) — Android 7.0+ (API 24+), includes `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64` (best for emulators & older Android phones).
- **Full Universal History**: [View all Android Universal releases (v2.0.0 – v3.0.0)](DOWNLOADS.md#2-android--full-universal-build-emulator--arm--old-phones)

### 3. Android ARM-Only Build (`arm64-v8a + armeabi-v7a` Phones)
- **Latest (`v3.0.0`)**: [ANB-Android-ARM-v3.0.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/ANB-Android-ARM-v3.0.0.apk) — Android 7.0+ (API 24+), dedicated lean ARM phone build without emulator x86 libraries.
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

### Windows 4-Layer Universal Blocker (Zero PowerShell • Service-Powered)
Standard desktop `.exe` apps, UWP/Store AppContainer packages (e.g., WhatsApp, Apple Music), and browser-hosted PWAs (e.g., Instagram, Photoshop Web) handle networking differently on Windows. AppNetBlocker unifies all of them cleanly through the `AppNetBlockerSvc` background service or direct Windows COM APIs (zero PowerShell popups):
1. **Executable Rules**: Paired Inbound & Outbound Windows Defender Firewall block rules via `HNetCfg.FwPolicy2` COM for primary and companion binaries.
2. **Store / AppContainer Shield**: `LocalAppPackageId` rules via `INetFwRule3` + `userenv.dll!DeriveAppContainerSidFromAppContainerName` with automatic suppression of conflicting default Allow rules.
3. **DNS / Hosts Loopback Redirection**: Managed `0.0.0.0` routing for PWA/hosted app service endpoints with instant `dnsapi.dll!DnsFlushResolverCache()` for immediate cutoffs without affecting general web browsing.
4. **Socket & Process Teardown**: Terminates active app workers via WMI / `TerminateProcess` so persistent TCP & WebSocket connections drop immediately.

### Android Rootless `VpnService` Firewall (**ANB**)
- Uses Android's `VpnService.Builder.addAllowedApplication(packageName)` strictly for blocked packages.
- **Blocked apps** are routed into a local in-memory blackhole TUN interface that discards packets immediately on-device.
- **Allowed apps** completely bypass the local interface and connect natively at full speed with zero battery or bandwidth overhead.

---

## Project Structure

```text
AppNetBlocker/
├── main.py                      # Windows entry point (service/setup CLI, DPI, AppUserModelId)
├── ui.py                        # PyQt6 UI, 1st-run AccessSetupDialog, System theme, What's New & Legal
├── service/
│   └── AppNetBlockerService.cs  # Native .NET 4.x Windows Service (Named Pipe + COM firewall)
├── service_client.py            # Local Named Pipe client & Win32 SCM service installer
├── setup_wizard.py              # Standalone dark-mode Windows Setup Wizard (.exe)
├── installer_utils.py           # Program Files install, Installed Apps registry & shortcuts
├── scanner.py                   # Pure COM Shell.Application, Start Menu, Registry & PWA discovery
├── firewall.py                  # Service-first / pure COM 4-layer Defender Firewall & hosts controller
├── elevation.py                 # One-time & temporary UAC elevation helper
├── themes.py                    # System (Windows registry), Obsidian, AMOLED, Midnight & Light
├── updater.py                   # GitHub Releases version check & binary downloader
├── settings_manager.py          # Persistent %APPDATA% settings JSON store
├── legal_content.py             # Built-in About, Terms & Privacy copy
├── build.py / build.bat         # Complete C# service + Portable + Setup PyInstaller pipeline
├── DOWNLOADS.md                 # Platform-separated downloads & full version history
├── PRIVACY.md / TERMS.md        # Standalone legal documentation
└── android/                     # Native Kotlin + Jetpack Compose Android app (ANB)
    ├── app/build.gradle.kts     # minSdk 24, 'universal' & 'arm' productFlavors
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
