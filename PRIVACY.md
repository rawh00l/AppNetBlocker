# Privacy Policy — AppNetBlocker

**Effective Date:** December 2026  
**Applies to:** AppNetBlocker for Windows & AppNetBlocker for Android

## 1. Local-First Architecture & Zero Data Collection
AppNetBlocker operates **100% locally** on your device. It does **not** operate telemetry servers, collect analytics, record browsing history, inspect network packet contents, or transmit lists of installed applications to any third party.

## 2. How Firewall Blocking Operates
- **Windows:** AppNetBlocker manages only local Windows Defender Firewall rules (`netsh advfirewall` / PowerShell `NetSecurity`) and explicitly scoped entries in the local `hosts` file for applications you choose to toggle.
- **Android:** AppNetBlocker uses Android's built-in `VpnService` in local allowlist-sink mode strictly for blocked applications. Traffic is never sent to external VPN servers or proxies; blocked packets are discarded locally inside device memory, and unblocked applications bypass the local interface entirely.

## 3. Optional Auto-Update Checks
When **Auto-check for updates** is enabled in Settings, the app sends a read-only HTTPS GET request to the public GitHub Releases API (`https://api.github.com/repos/rawh00l/AppNetBlocker/releases/latest`) solely to compare your installed version tag with the latest published release. No personal data or device identifiers are transmitted. You may disable this setting at any time.

## 4. Local Preferences Storage
Settings such as your selected theme, update preference, and blocked package state are stored exclusively in local device storage (`%APPDATA%\AppNetBlocker\settings.json` on Windows and private `SharedPreferences` on Android).

## 5. Questions & Contact
If you have privacy or security questions, please open an issue at [github.com/rawh00l/AppNetBlocker/issues](https://github.com/rawh00l/AppNetBlocker/issues).
