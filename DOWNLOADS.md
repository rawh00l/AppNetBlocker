# Downloads & Release History — AppNetBlocker / ANB

Choose the package tailored for your device below. **All previous versions remain permanently available on GitHub Releases** for rollback or testing.

---

## 1. Windows Desktop (`.exe`)
**Compatibility:** Windows 10 & Windows 11 (x64).
- **Recommended (`Setup Installer`, ~22 MB)**: Native dark-mode setup wizard that installs cleanly into `C:\Program Files\AppNetBlocker`, registers in **Windows Settings → Apps → Installed Apps** (with built-in Uninstaller), and lets you choose **Permanent Background Service (Zero UAC popups)** vs **Temporary Session Access**.
- **Portable (~22 MB)**: Single-file standalone `.exe` (stripped of unused Qt/MFC bloat) with zero UAC popup on launch.

| Version | Date | Download | Highlights / Changelog |
|---|---|---|---|
| **v3.1.0 (Latest)** | 2026-12-14 | [AppNetBlocker-Setup-v3.1.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.1.0/AppNetBlocker-Setup-v3.1.0.exe) • [Portable](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.1.0/AppNetBlocker-Portable-v3.1.0.exe) | **42%–70% Smaller Binaries (`~22 MB`)**, fixed **Light Mode & WCAG AA Contrast**, redesigned 6-rule minimal UI (8dp spacing, progressive disclosure, non-color status badges, empty states), **Live TCP/UDP Socket Inspector**, **JSON Rule Export/Import**, **Pause All Blocking**, and `SHA256SUMS.txt`. |
| **v3.0.0** | 2026-12-14 | [AppNetBlocker-Setup-v3.0.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/AppNetBlocker-Setup-v3.0.0.exe) • [Portable](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/AppNetBlocker-Portable-v3.0.0.exe) | **Zero UAC on launch** (native .NET Windows Background Service `AppNetBlockerSvc`), **Zero PowerShell/console popups** (100% pure COM & Win32 APIs), real **Windows Setup Installer** + **Installed Apps** registration & uninstaller, and 1st-run **Permanent vs Temporary Access** selector. |
| **v2.1.0** | 2026-12-03 | [AppNetBlocker-Windows-v2.1.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.1.0/AppNetBlocker-Windows-v2.1.0.exe) | Added `System` theme option (auto Windows Light/Dark), first-run post-update **What's New** dialog, release notes preview, and Downloads history links. |
| **v2.0.2** | 2026-12-03 | [AppNetBlocker-Windows-v2.0.2.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.0.2/AppNetBlocker-Windows-v2.0.2.exe) | Fixed right-edge toggle clipping on narrow window sizes with `ElidedLabel` text truncation and `ScrollBarAlwaysOff`. |
| **v2.0.1** | 2026-12-03 | [AppNetBlocker-Windows-v2.0.1.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.0.1/AppNetBlocker-Windows-v2.0.1.exe) | Unified v2.0.1 cross-platform alignment release. |
| **v2.0.0** | 2026-12-03 | [AppNetBlocker-Windows-v2.0.0.exe](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.0.0/AppNetBlocker-Windows-v2.0.0.exe) | Major v2 upgrade: 4 themes (`Obsidian`, `AMOLED`, `Midnight`, `Light`), GitHub Releases auto-updater, System Tray mode, 1-click Restore All, About / Privacy / Terms, and 4-layer universal blocker. |

---

## 2. Android — Full Universal Build (`EMULATOR + ARM + OLD PHONES`)
**Compatibility:** Android **7.0+ (API 24+)** — Includes `arm64-v8a`, `armeabi-v7a`, `x86`, and `x86_64` libraries. Ideal for **Android Emulators, older 32-bit/Android 7+ devices, and unknown architectures**. App displays on home screen as **ANB**.

| Version | Date | Download | Highlights / Changelog |
|---|---|---|---|
| **v3.1.0 (Latest)** | 2026-12-14 | [ANB-Android-Universal-v3.1.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.1.0/ANB-Android-Universal-v3.1.0.apk) | WCAG AA Light Mode & contrast palette improvements + v3.1.0 release alignment. |
| **v3.0.0** | 2026-12-14 | [ANB-Android-Universal-v3.0.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/ANB-Android-Universal-v3.0.0.apk) | Version alignment with v3.0.0 release & updated What's New notes. |
| **v2.1.0** | 2026-12-03 | [ANB-Android-Universal-v2.1.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.1.0/ANB-Android-Universal-v2.1.0.apk) | Lowered minimum SDK to Android 7.0 (API 24) for old phones, added `System` theme option, first-run **What's New** dialog, smart variant auto-updater, and full `Universal` multi-ABI build. |
| **v2.0.2** | 2026-12-03 | [AppNetBlocker-Android-v2.0.2.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.0.2/AppNetBlocker-Android-v2.0.2.apk) | Shortened home screen launcher label to **ANB** so it displays cleanly without truncation. *(Universal ABIs, Android 8.0+)* |
| **v2.0.1** | 2026-12-03 | [AppNetBlocker-Android-v2.0.1.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.0.1/AppNetBlocker-Android-v2.0.1.apk) | Added custom adaptive Shield + Toggle icon, fixed `IllegalArgumentException: Bad address` VPN DNS crash, and synced live `FirewallVpnService` state. *(Universal ABIs, Android 8.0+)* |
| **v2.0.0** | 2026-12-03 | [AppNetBlocker-Android-v2.0.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.0.0/AppNetBlocker-Android-v2.0.0.apk) | Initial Android Jetpack Compose rootless `VpnService` release with themes, auto-updater, and legal pages. |

---

## 3. Android — ARM-Only Build (`arm64-v8a + armeabi-v7a`)
**Compatibility:** Android **7.0+ (API 24+)** physical **ARM smartphones & tablets** (both modern 64-bit `arm64-v8a` and older 32-bit `armeabi-v7a`). Excludes x86/x86_64 emulator binaries for a cleaner phone-only footprint. App displays on home screen as **ANB**.

| Version | Date | Download | Highlights / Changelog |
|---|---|---|---|
| **v3.1.0 (Latest)** | 2026-12-14 | [ANB-Android-ARM-v3.1.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.1.0/ANB-Android-ARM-v3.1.0.apk) | WCAG AA Light Mode & contrast palette improvements + v3.1.0 release alignment. |
| **v3.0.0** | 2026-12-14 | [ANB-Android-ARM-v3.0.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v3.0.0/ANB-Android-ARM-v3.0.0.apk) | Version alignment with v3.0.0 release & updated What's New notes. |
| **v2.1.0** | 2026-12-03 | [ANB-Android-ARM-v2.1.0.apk](https://github.com/rawh00l/AppNetBlocker/releases/download/v2.1.0/ANB-Android-ARM-v2.1.0.apk) | First dedicated ARM-Only release (`arm64-v8a` + `armeabi-v7a`), Android 7.0+ support, `System` theme option, first-run **What's New** dialog, and automatic ARM update matching. |
| *Earlier (v2.0.0–v2.0.2)* | 2026-12-03 | [All Releases Archive](https://github.com/rawh00l/AppNetBlocker/releases) | Shipped as unified multi-ABI universal APKs (listed in Section 2 above). |
