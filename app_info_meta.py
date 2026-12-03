"""
AppNetBlocker - Central Application Metadata & Constants
"""

APP_NAME = "AppNetBlocker"
APP_VERSION = "2.1.0"
APP_AUTHOR = "Rahul Patel (rawh00l)"
APP_DESCRIPTION = (
    "Ultra-minimal cross-platform network firewall utility for instant "
    "per-application internet access control."
)

GITHUB_OWNER = "rawh00l"
GITHUB_REPO = "AppNetBlocker"
GITHUB_REPO_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}"
GITHUB_RELEASES_URL = f"{GITHUB_REPO_URL}/releases"
GITHUB_RELEASES_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
GITHUB_DOWNLOADS_URL = f"{GITHUB_REPO_URL}/blob/main/DOWNLOADS.md"
GITHUB_ISSUES_URL = f"{GITHUB_REPO_URL}/issues"

WHATS_NEW_TEXT = f"""What's New in {APP_NAME} v{APP_VERSION}

• System Theme Support: New "System" option automatically follows your Windows Light or Dark mode preference.
• First-Run Update Notes: Shows a concise summary of what changed whenever you update to a new version.
• Responsive Window Sizing: App names and paths smoothly elide so status pills and toggles remain visible even at compact widths.
• Dedicated GitHub Downloads & History: Separate tracked release history for Windows, Android Universal (Emulators + Old Phones), and Android ARM-Only builds.
• Universal 4-Layer Engine: Improved Windows Defender Firewall, Store AppContainer, PWA DNS redirection, and active process teardown."""
