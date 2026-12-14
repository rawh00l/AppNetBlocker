"""
AppNetBlocker - Central Application Metadata & Constants
"""

APP_NAME = "AppNetBlocker"
APP_VERSION = "3.0.0"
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

• Zero Repeated UAC Prompts (Permanent Service Mode): During first-time setup, choose between Permanent Access (lightweight background Windows Service with zero UAC prompts on launch) or Temporary Access (session-only UAC).
• Zero PowerShell / Zero Console Popups: Replaced all PowerShell and netsh subprocess calls with 100% native Windows Firewall COM & Win32 APIs.
• Native Windows Installer & Installed Apps Integration: Install cleanly to Program Files with Start Menu shortcuts, Windows Settings > Installed Apps entry, and a full uninstaller.
• System Theme & First-Run Details: Follows Windows Light/Dark mode automatically and displays release notes when updated."""
