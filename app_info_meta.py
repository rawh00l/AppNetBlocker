"""
AppNetBlocker - Central Application Metadata & Constants
"""

APP_NAME = "AppNetBlocker"
APP_VERSION = "3.1.0"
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

• Polished Light Mode & WCAG AA Contrast: Completely fixed Light Mode rendering (crisp text contrast across every label, badge, scroll area, dialog, and tray menu).
• Designer-Grade Minimal UI (6 Core Rules): Eliminated nested borders and button clutter in favor of clean 8dp/16dp surface layering, collapsible More Options, One Primary Action hierarchy, non-color status badges, and contextual empty states.
• Live Connection Inspector: Right-click any app > Inspect to view active TCP/UDP sockets and remote endpoints in real time.
• Profile Backup & Pause Blocking: Export/Import JSON firewall profiles and temporarily Pause All Blocks without losing your blocked app list.
• Slimmer Installer & Binaries: Stripped unused Qt/MFC bloat and built a native fast dark-mode Setup Wizard."""
