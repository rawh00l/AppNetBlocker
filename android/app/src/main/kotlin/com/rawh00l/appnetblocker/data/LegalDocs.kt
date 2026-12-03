package com.rawh00l.appnetblocker.data

object LegalDocs {
    fun whatsNewText(version: String, buildVariant: String): String = """
What's New in ANB v$version (${buildVariant.uppercase()} Build)

• System Theme Option: Added "System" theme mode that automatically matches Android's system Dark/Light appearance.
• First-Run Update Notes: Automatically highlights what changed each time you update to a new release.
• Universal & ARM-Only Releases:
  - Universal APK supports Android 7.0+ (old 32-bit ARM phones, modern 64-bit ARM phones, and x86/x86_64 emulators).
  - ARM-Only APK is a leaner build specifically for ARM smartphones.
• Smart Update Matching: In-app update checker automatically selects the matching APK variant for your device.
    """.trimIndent()

    fun aboutText(version: String, buildVariant: String): String = """
ANB (AppNetBlocker) for Android v$version [$buildVariant]

Author: Rahul Patel (rawh00l)
Repository: ${UpdateChecker.GITHUB_REPO_URL}
Downloads & History: ${UpdateChecker.GITHUB_DOWNLOADS_URL}
License: MIT License

ANB is an ultra-minimal rootless firewall utility designed in an iOS/macOS System Settings aesthetic.

How Rootless Blocking Works:
• Uses Android's native VpnService API in allowlist mode strictly for blocked packages.
• Unblocked applications bypass the local VPN completely and connect natively at full speed with zero overhead.
• Blocked applications are routed to a local dummy TUN interface where outgoing packets are dropped inside memory—never sent to any remote server.
    """.trimIndent()

    val PRIVACY_POLICY = """
Privacy Policy — ANB (AppNetBlocker)
Effective Date: December 2026

1. Zero Data Collection & Local-Only Processing
AppNetBlocker operates 100% locally on your Android device. It never collects telemetry, analytics, usage profiles, IP logs, or installed app lists.

2. Local VPN Service Transparency
Android requires a local VpnService profile to intercept network packets per app without root access. AppNetBlocker NEVER routes traffic through any remote VPN server or proxy. Allowed apps bypass the local interface entirely, and packets from blocked apps are dropped directly on-device.

3. Optional GitHub Update Checks
When "Auto-check for updates" is enabled, AppNetBlocker sends a simple read-only HTTPS GET request to the public GitHub Releases API to check whether a newer release tag exists. No personal data or device identifiers are included.

4. Local Storage
Your theme selection, blocked app list, and preferences remain strictly inside private app SharedPreferences on your device.
    """.trimIndent()

    val TERMS_OF_SERVICE = """
Terms of Service — ANB (AppNetBlocker)
Effective Date: December 2026

1. Acceptance
By installing or using AppNetBlocker, you agree to these Terms of Service and the MIT License.

2. Permissions & Control
You explicitly authorize Android's local VPN dialog so AppNetBlocker can isolate apps you select. Because Android permits only one active VPN-based service at a time, enabling another VPN app will pause AppNetBlocker until re-enabled.

3. Responsibility
You control which installed applications are blocked or allowed. Blocking core system apps or messaging services will stop background notifications and network access for those apps until restored.

4. Warranty Disclaimer
This open-source software is provided "AS IS" without warranties of any kind.
    """.trimIndent()
}
