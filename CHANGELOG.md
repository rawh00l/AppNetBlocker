# Changelog

## [2.0.0] - 2026-12-03
### Added
- **Cross-Platform Android Companion (`android/`)**: Native Jetpack Compose rootless Android firewall powered by local `VpnService` packet isolation (`addAllowedApplication` mode so allowed apps run at full native speed).
- **Theme Engine**: 4 curated themes on both Windows & Android (`Obsidian`, `AMOLED`, `Midnight`, `Light`) with native Windows titlebar adaptation.
- **GitHub Releases Auto-Updater**: Silent startup version checks + in-app download progress and release changelog links.
- **Settings, About, Privacy Policy & Terms of Service**: Dedicated System Settings preferences screen with 1-click **Restore All Blocked Apps**, Windows System Tray minimize option, and right-click rule/endpoint inspection.
- **Universal Multi-Layer Windows Blocker**: Combines Windows Defender Firewall (`netsh` + `NetSecurity`), Store `PackageFamilyName` shield, local `hosts` DNS loopback redirection (`0.0.0.0`) + `DnsFlushResolverCache()` for Edge/Chrome PWAs (Instagram, Photoshop Web, etc.), and instant socket/process teardown.

## [1.0.0] - 2026-10-01
### Added
- Initial Windows PyQt6 release with animated iOS-style pill switches, Start Menu + Registry + Store app discovery, and Windows Defender Firewall blocking.
