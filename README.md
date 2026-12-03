<div align="center">

# AppNetBlocker

**Ultra-minimal per-application internet firewall for Windows & Android**

[![Release](https://img.shields.io/github/v/release/rawh00l/AppNetBlocker?style=for-the-badge&color=0A84FF)](https://github.com/rawh00l/AppNetBlocker/releases)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/rawh00l/AppNetBlocker/releases)
[![Android](https://img.shields.io/badge/Android-8.0%2B%20(No%20Root)-3DDC84?style=for-the-badge&logo=android&logoColor=white)](https://github.com/rawh00l/AppNetBlocker/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-34C759?style=for-the-badge)](LICENSE)

Cut or restore internet access for any installed desktop app, Windows Store package, Edge PWA, or Android app with a single tap — crafted in a clean iOS / macOS System Settings aesthetic with zero telemetry and zero bloat.

[Download Latest Release](https://github.com/rawh00l/AppNetBlocker/releases/latest) • [Privacy Policy](PRIVACY.md) • [Terms of Service](TERMS.md) • [Changelog](CHANGELOG.md)

</div>

---

## Downloads (Ready-to-Run)

Head to [**GitHub Releases**](https://github.com/rawh00l/AppNetBlocker/releases/latest) to download prebuilt binaries:

| Platform | File | Requirements |
|---|---|---|
| **Windows 10 / 11 (x64)** | `AppNetBlocker-Windows-v2.0.0.exe` | Standalone `.exe` (auto-prompts UAC Admin) |
| **Android 8.0+ (No Root)** | `AppNetBlocker-Android-v2.0.0.apk` | Signed APK (uses local `VpnService`, no root required) |

---

## Key Features

- **Ultra-Minimal System Settings Aesthetic**: Compact, zero-clutter layout with custom-painted vector icons, smooth `InOutCubic` animated pill switches, and real-time `Active` / `Blocked` status pills.
- **4 Curated Themes**: Live switching between **Obsidian Dark**, **Pure AMOLED**, **Midnight Slate**, and **System Light** across both Windows and Android.
- **GitHub Releases Auto-Updater**: Optional silent update check on launch plus one-click in-app download and release notes viewer.
- **Safety & Power Controls**: One-click **Restore All Blocked Apps**, system tray mode (Windows), custom `.exe` picker, and right-click Rule & Endpoint inspector.
- **100% Local & Private**: No accounts, no tracking, no packet inspection, no external servers. Built-in **About**, **Privacy Policy**, and **Terms of Service** dialogs inside Settings.

---

## How It Works

### Windows 4-Layer Universal Blocker
Standard desktop `.exe` apps, UWP/Store AppContainer packages (e.g., WhatsApp, Apple Music), and browser-hosted PWAs (e.g., Instagram, Photoshop Web) handle networking differently on Windows. AppNetBlocker unifies all of them automatically:
1. **Executable Rules**: Paired Inbound & Outbound Windows Defender Firewall block rules via `netsh advfirewall` for primary and companion binaries.
2. **Store / AppContainer Shield**: `PackageFamilyName` block rules via `NetSecurity` plus temporary suppression of default Allow rules.
3. **DNS / Hosts Loopback Redirection**: Managed `0.0.0.0` routing for PWA/hosted app service endpoints with instant `DnsFlushResolverCache()` for immediate cutoffs without affecting general web browsing.
4. **Socket & Process Teardown**: Terminates active app workers / PWA helpers so persistent TCP & WebSocket connections drop immediately.

### Android Rootless `VpnService` Firewall
- Uses Android's `VpnService.Builder.addAllowedApplication(packageName)` strictly for blocked packages.
- **Blocked apps** are routed into a local in-memory blackhole TUN interface that discards packets immediately on-device.
- **Allowed apps** completely bypass the local interface and connect natively at full speed with zero battery or bandwidth overhead.

---

## Project Structure

```text
AppNetBlocker/
├── main.py                  # Windows entry point (DPI, UAC, AppUserModelId)
├── ui.py                    # PyQt6 UI, animated switches, Settings & Legal modals
├── scanner.py               # Windows Store, Start Menu, Registry & PWA domain discovery
├── firewall.py              # 4-layer Windows Defender Firewall & hosts controller
├── elevation.py             # Windows UAC admin elevation helper
├── themes.py                # Obsidian, AMOLED, Midnight & Light palettes
├── updater.py               # GitHub Releases version check & binary downloader
├── settings_manager.py      # Persistent %APPDATA% settings JSON store
├── legal_content.py         # Built-in About, Terms & Privacy copy
├── build.py / build.bat     # Standalone PyInstaller build pipeline
├── requirements.txt         # Python dependencies
├── PRIVACY.md / TERMS.md    # Standalone legal documentation
└── android/                 # Native Kotlin + Jetpack Compose Android app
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
Or run directly from source:
```powershell
python main.py
```

### Android (.apk)
```powershell
cd android
.\gradlew.bat assembleDebug
# Output: app\build\outputs\apk\debug\app-debug.apk
```

---

## License
Released under the [MIT License](LICENSE).
