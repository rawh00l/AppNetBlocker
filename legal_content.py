"""
AppNetBlocker - Legal, Privacy, Terms & About Copy
"""

from app_info_meta import APP_NAME, APP_VERSION, APP_AUTHOR, GITHUB_REPO_URL


ABOUT_TEXT = f"""{APP_NAME} v{APP_VERSION}

Author: {APP_AUTHOR}
Source Repository: {GITHUB_REPO_URL}
License: MIT License

{APP_NAME} is a zero-bloat, high-precision per-application network controller engineered for Windows and Android.

Windows Engine:
• Native Windows Defender Firewall rule orchestration (netsh advfirewall & PowerShell NetSecurity)
• Store / AppContainer package shield and default allow-rule suppression
• Local DNS/Hosts loopback redirection for browser-hosted Progressive Web Apps (PWAs)
• Active socket & helper process termination for instant disconnection

Android Engine:
• Rootless local VpnService packet sink (zero remote servers, zero traffic forwarding)
• Per-application split routing so unblocked apps connect natively at full speed"""


PRIVACY_POLICY_TEXT = f"""Privacy Policy — {APP_NAME}
Effective Date: December 2026

1. Local-First Architecture
{APP_NAME} runs 100% locally on your device. It does not operate backend servers, collect analytics, record browsing history, inspect packet payloads, or transmit installed application lists anywhere.

2. Network & Firewall Operations
• On Windows, {APP_NAME} modifies only local Windows Defender Firewall rules and managed entries in the local system hosts file explicitly toggled by you.
• On Android, {APP_NAME} uses Android's local VpnService API solely to drop packets belonging to apps you have marked as blocked. No traffic leaves your device through any external VPN tunnel or proxy.

3. Optional Update Checks
If "Auto-check for updates" is enabled, {APP_NAME} makes a read-only HTTPS GET request to the public GitHub Releases API ({GITHUB_REPO_URL}/releases) to compare your local version number with the latest published tag. No device identifiers or personal telemetry are sent. You may disable this setting at any time.

4. Data Storage
User preferences (selected theme, update preferences, and blocked app selections) are stored exclusively in local application storage on your device.

5. Contact
For privacy questions or security disclosures, open an issue at {GITHUB_REPO_URL}/issues."""


TERMS_OF_SERVICE_TEXT = f"""Terms of Service — {APP_NAME}
Effective Date: December 2026

1. Acceptance of Terms
By downloading, installing, or using {APP_NAME}, you agree to these Terms of Service and the accompanying MIT License.

2. Intended Use & Permissions
{APP_NAME} is an administrative network control utility. On Windows, you must hold Administrator privileges to modify system firewall rules and hosts mappings. On Android, you must explicitly grant VPN permission via the Android OS system prompt.

3. System Modifications & Responsibility
You are solely responsible for choosing which applications to block or restore. Blocking core operating system services, security tools, or cloud sync utilities may interrupt system functionality until restored via the "Restore All Access" control or manual rule removal.

4. Open Source Software ("AS IS")
{APP_NAME} is provided "AS IS", without warranty of any kind, express or implied, including but not limited to merchantability, fitness for a particular purpose, or non-infringement.

5. Updates & Distribution
Official releases and source code are published exclusively at {GITHUB_REPO_URL}."""
