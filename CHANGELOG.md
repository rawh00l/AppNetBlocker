# Changelog

All versions remain archived on [GitHub Releases](https://github.com/rawh00l/AppNetBlocker/releases).

## [3.1.0] - 2026-12-14
### Added, Fixed & Optimized
- **Binary Size Reduction (-42% Portable / -70% Setup)**: Stripped unused `opengl32sw.dll`, `Qt6Pdf`, `Qt6Network`, `Qt6Svg`, `mfc140u.dll` (`Pythonwin`), and translations from the PyInstaller bundle (`38.16 MB -> 22.21 MB`) and replaced the double-PyQt setup wrapper with a native `.NET 4.x` Setup Wizard (`setup/SetupWizard.cs`, `75.19 MB -> 22.25 MB`).
- **Light Mode & WCAG AA Contrast Fix**: Fixed `ElidedLabel` custom painting to track theme foreground colors reliably across Light ↔ Dark switching, eliminated stale OS dark-mode scroll/dialog backgrounds, and upgraded Light & Dark theme color tokens to meet >= 4.5:1 WCAG AA contrast.
- **6-Rule Designer UI Refinement**: Surface shade layering on an 8dp/16dp grid (no nested borders), One Primary Action button hierarchy, Segmented Mode pills (`AccessSetupDialog`), collapsible `More Options` in Settings, contextual Empty States with `Clear Filter`, and non-color badge indicators (`● Active`, `✕ Blocked`, `✓ Service`).
- **Public Launch Firewall Features**:
  - **Live TCP/UDP Connection Inspector (`network_monitor.py`)**: Inspect active sockets & remote endpoints natively via `iphlpapi.dll` inside Rule Details.
  - **Profile Export & Import (`JSON`)**: Back up and restore blocked application profiles cleanly across PCs.
  - **Pause All Blocking**: Non-destructively allow all internet traffic temporarily without losing your saved block list.
  - **Integrity Checksums (`SHA256SUMS.txt`)** & Keyboard Shortcuts (`Ctrl+F`, `F5`, `Esc`).

## [3.0.0] - 2026-12-14
### Added & Changed (Windows Standard Upgrade)
- **Zero UAC on Launch (`AppNetBlockerSvc`)**: Built a lightweight native .NET 4.x Windows Background Service communicating over a local Named Pipe (`\\.\pipe\AppNetBlockerService`). Once granted 1-time permission, future app launches and firewall toggles require zero UAC prompts.
- **1st-Run Access Setup**: Lets users choose cleanly on initial launch or installation between **Permanent Background Service (Recommended)** and **Temporary Session Access**.
- **Zero PowerShell & Zero Console Popups**: Rewrote app scanning and firewall enforcement in 100% pure Windows COM (`Shell.Application`, `HNetCfg.FwPolicy2`, `INetFwRule3`, WMI) and Win32 APIs (`DnsFlushResolverCache`, `TerminateProcess`).
- **Proper Windows Setup & Installed Apps Registration**: Added `AppNetBlocker-Setup-v3.0.0.exe` (`setup_wizard.py` + `installer_utils.py`) that installs to `C:\Program Files\AppNetBlocker`, registers inside **Windows Settings → Apps → Installed Apps** with icon and working uninstaller, and creates Start Menu/Desktop shortcuts.

## [2.1.0] - 2026-12-03
### Added
- **System Theme Option**: Both Windows and Android now include a `System` theme option that automatically follows OS Light/Dark appearance.
- **First-Run Post-Update "What's New" Dialog**: Automatically summarizes changes on the first launch after updating to a new version (and adds a `What's New` viewer inside Settings).
- **Separate Android Universal & ARM-Only Flavors**:
  - `ANB-Android-Universal-v2.1.0.apk`: Multi-ABI (`arm64-v8a`, `armeabi-v7a`, `x86`, `x86_64`) for emulators and older Android 7.0+ (`minSdk 24`) phones.
  - `ANB-Android-ARM-v2.1.0.apk`: Dedicated lean ARM-only build (`arm64-v8a`, `armeabi-v7a`) for physical ARM phones.
- **Structured Downloads & History Page (`DOWNLOADS.md`)**: Dedicated download sections and complete version history for Windows, Android Universal, and Android ARM.
- **Smart APK Update Matching**: Android `UpdateChecker` automatically selects the `ARM` or `Universal` asset matching the installed flavor.

## [2.0.2] - 2026-12-03
### Changed & Fixed
- **Android Launcher Name (`ANB`)**: Shortened Android launcher label to `ANB` so it renders cleanly without truncation on home screens and app drawers.
- **Windows Responsive Layout**: Added `ElidedLabel` truncation and `ScrollBarAlwaysOff` clamping so right-side status pills and switches stay visible at all window widths.

## [2.0.1] - 2026-12-03
### Fixed (Android)
- **Custom Launcher & Notification Icon**: Added custom adaptive Shield + Toggle icons across all DPIs.
- **VPN Toggle Crash (`IllegalArgumentException: Bad address`)**: Replaced loopback DNS `127.0.0.1` in `VpnService.Builder.addDnsServer` with `10.215.173.2` and safe IPv6 routing fallback.
- **Live Firewall State Sync**: Synced `FirewallVpnService.isRunning` directly with UI state and `MainActivity.onResume()`.

## [2.0.0] - 2026-12-03
### Added
- **Cross-Platform Android Companion (`android/`)**: Native Jetpack Compose rootless Android firewall powered by local `VpnService`.
- **Theme Engine & Auto-Updater**: 4 dark/light themes, GitHub Releases auto-updater, 1-click Restore All, System Tray support, and About / Privacy / Terms views.
- **Universal Multi-Layer Windows Blocker**: Combines Defender Firewall, Store `PackageFamilyName` shield, PWA DNS loopback redirection, and socket/process teardown.

## [1.0.0] - 2026-10-01
### Added
- Initial Windows PyQt6 release with animated iOS pill switches and Windows Defender Firewall blocking.
