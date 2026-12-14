"""
AppNetBlocker - Application Scanner
Discovers installed applications with clean, user-friendly names (e.g. WhatsApp, Instagram,
Brave, VLC, WinRAR, Apple Music, Photoshop) across Windows Start Menu, Store/UWP packages, and Registry.
Extracts native icons, real executable targets, companion executables, package families,
and associated service domains for universal network blocking.
"""

import os
import sys
import json
import re
import winreg
import ctypes
from ctypes import wintypes
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Set

# Attempt to import win32com / pythoncom for .lnk & shell:AppsFolder resolution
try:
    import pythoncom
    import win32com.client
    HAS_WIN32COM = True
except ImportError:
    HAS_WIN32COM = False

# PyQt6 imports for icon extraction
try:
    from PyQt6.QtWidgets import QFileIconProvider
    from PyQt6.QtCore import QFileInfo
    from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor
    HAS_QT = True
except ImportError:
    HAS_QT = False


# Known service domain mappings for major platforms and apps
KNOWN_PLATFORM_DOMAINS: Dict[str, List[str]] = {
    "instagram": [
        "instagram.com", "www.instagram.com", "graph.instagram.com",
        "edge-chat.instagram.com", "i.instagram.com", "api.instagram.com",
        "static.cdninstagram.com", "scontent.cdninstagram.com", "cdninstagram.com",
        "threads.net", "www.threads.net", "b.scorecardresearch.com"
    ],
    "whatsapp": [
        "whatsapp.com", "web.whatsapp.com", "api.whatsapp.com",
        "chat.whatsapp.com", "static.whatsapp.net", "mmg.whatsapp.net",
        "crashlogs.whatsapp.net", "v.whatsapp.net"
    ],
    "spotify": [
        "spotify.com", "www.spotify.com", "api.spotify.com",
        "dealer.spotify.com", "spclient.wg.spotify.com", "audio-ak-spotify-com.akamaized.net",
        "heads-ak-spotify-com.akamaized.net"
    ],
    "discord": [
        "discord.com", "www.discord.com", "discordapp.com", "gateway.discord.gg",
        "cdn.discordapp.com", "status.discord.com", "media.discordapp.net"
    ],
    "tiktok": [
        "tiktok.com", "www.tiktok.com", "m.tiktok.com", "api.tiktokv.com",
        "v16.tiktokcdn.com", "tiktokcdn.com", "ib.tiktokv.com", "sf16-website-login.neutral.ttwstatic.com"
    ],
    "twitter": [
        "twitter.com", "www.twitter.com", "x.com", "www.x.com",
        "api.twitter.com", "api.x.com", "abs.twimg.com", "pbs.twimg.com"
    ],
    "telegram": [
        "telegram.org", "web.telegram.org", "api.telegram.org", "core.telegram.org"
    ],
    "netflix": [
        "netflix.com", "www.netflix.com", "api-global.netflix.com",
        "nflxext.com", "nflximg.net", "nflxvideo.net"
    ],
    "apple music": [
        "music.apple.com", "apple-music.apple.com", "play.itunes.apple.com", "itunes.apple.com"
    ],
}

TLD_REGEX = r'([a-zA-Z0-9\-]+(?:\.[a-zA-Z0-9\-]+)*\.(?:com|org|net|io|app|co|ai|tv|gg|me|dev|us|in|de|uk|ca|fr|jp|tech|xyz))(?=[_\-\s/\?]|$)'


def expand_domain(base_domain: str) -> List[str]:
    """Expands a domain like example.com into common service endpoints."""
    base = base_domain.strip().lower()
    if base.startswith("www."):
        base = base[4:]
    endpoints = {base, f"www.{base}", f"api.{base}", f"app.{base}", f"web.{base}", f"cdn.{base}", f"static.{base}"}
    return sorted(list(endpoints))


def resolve_domains_for_app(app_name: str, manifest_text: str = "", package_name: str = "") -> List[str]:
    """
    Extracts and expands all network service domains for any application.
    Supports known platform lookup, manifest URL parsing, and package name domain extraction.
    """
    domains: Set[str] = set()
    low_name = app_name.lower()
    low_pkg = package_name.lower()

    # 1. Match known platform
    for key, dom_list in KNOWN_PLATFORM_DOMAINS.items():
        if key in low_name or key in low_pkg:
            domains.update(dom_list)

    # 2. Extract URLs from manifest text
    if manifest_text:
        urls = re.findall(r'https?://([a-zA-Z0-9\.\-]+)', manifest_text)
        for u in urls:
            u_clean = u.split(":")[0].strip().lower()
            if u_clean and "." in u_clean and not u_clean.endswith(".local") and not u_clean.endswith(".microsoft.com"):
                for d in expand_domain(u_clean):
                    domains.add(d)

    # 3. Extract domain from package name (e.g. photoshop.adobe.com-1B38950_...)
    m = re.search(TLD_REGEX, package_name, re.IGNORECASE)
    if m:
        cand = m.group(1).lower()
        if cand not in ("windows.desktop", "neutral", "x64"):
            for d in expand_domain(cand):
                domains.add(d)

    return sorted(list(domains))


@dataclass
class AppInfo:
    id: str
    name: str                           # User-friendly display name (e.g. "WhatsApp", "Instagram")
    exe_path: str = ""                  # Real executable path if available
    package_family: str = ""            # PackageFamilyName for Windows Store / UWP apps
    version: str = ""
    publisher: str = ""
    icon_source: str = ""
    is_blocked: bool = False
    source: str = "auto"
    domains: List[str] = field(default_factory=list)
    companion_exes: List[str] = field(default_factory=list)
    pwa_app_id: str = ""

    def __post_init__(self):
        if not self.id:
            if self.exe_path:
                self.id = os.path.normcase(os.path.abspath(self.exe_path))
            elif self.package_family:
                self.id = f"pkg:{self.package_family.lower()}"
            else:
                self.id = self.name.lower()


# Cache for extracted QIcon objects to maximize UI responsiveness
_ICON_CACHE: Dict[str, any] = {}
_FALLBACK_ICON: Optional[any] = None


def get_fallback_icon():
    """Generates an ultra-minimal default app icon if native icon extraction fails."""
    global _FALLBACK_ICON
    if _FALLBACK_ICON is not None:
        return _FALLBACK_ICON

    if not HAS_QT:
        return None

    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor(0, 0, 0, 0))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Dark rounded background
    painter.setBrush(QColor("#24242A"))
    painter.setPen(QColor("#3A3A42"))
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

    # Clean app symbol
    painter.setPen(QColor("#8E8E93"))
    painter.setBrush(QColor("#8E8E93"))
    painter.drawRoundedRect(18, 18, 10, 10, 2, 2)
    painter.drawRoundedRect(36, 18, 10, 10, 2, 2)
    painter.drawRoundedRect(18, 36, 10, 10, 2, 2)
    painter.drawRoundedRect(36, 36, 10, 10, 2, 2)
    painter.end()

    _FALLBACK_ICON = QIcon(pixmap)
    return _FALLBACK_ICON


def extract_app_icon(exe_path: str = "", icon_source: str = ""):
    """
    Extracts high-resolution native QIcon for the given application.
    Supports .ico, .exe, and .png (UWP store icons).
    """
    if not HAS_QT:
        return None

    target = icon_source if (icon_source and os.path.exists(icon_source)) else exe_path
    if not target or not os.path.exists(target):
        return get_fallback_icon()

    norm_target = os.path.normcase(os.path.abspath(target))
    if norm_target in _ICON_CACHE:
        return _ICON_CACHE[norm_target]

    try:
        # If target is an image file (PNG, ICO, etc.)
        if norm_target.lower().endswith((".png", ".jpg", ".jpeg", ".ico")):
            pix = QPixmap(norm_target)
            if not pix.isNull():
                icon = QIcon(pix)
                _ICON_CACHE[norm_target] = icon
                return icon

        # Otherwise extract from Windows Shell / Executable
        provider = QFileIconProvider()
        file_info = QFileInfo(target)
        icon = provider.icon(file_info)

        if not icon.isNull():
            _ICON_CACHE[norm_target] = icon
            return icon
    except Exception:
        pass

    fallback = get_fallback_icon()
    _ICON_CACHE[norm_target] = fallback
    return fallback


def clean_target_path(path: str) -> Optional[str]:
    """Cleans and validates an executable path from quotes, parameters, or index markers."""
    if not path:
        return None

    clean = path.strip().strip('"').strip("'")
    if "," in clean:
        clean = clean.split(",")[0].strip().strip('"')

    clean = os.path.expandvars(clean)

    if not clean.lower().endswith(".exe"):
        return None

    if os.path.exists(clean) and os.path.isfile(clean):
        return os.path.normcase(os.path.abspath(clean))

    return None


def resolve_guid_path(raw_path: str) -> str:
    """Resolves Windows Shell known folder GUID paths (e.g. {6D809377-...}\\notepad.exe)."""
    if not raw_path:
        return ""

    if raw_path.startswith("{") and "}\\" in raw_path:
        guid_part, rel_part = raw_path.split("}\\", 1)
        guid_str = guid_part + "}"

        guid_map = {
            "{6D809377-6AF0-444B-8957-A3773F02200E}": os.environ.get("ProgramFiles", r"C:\Program Files"),
            "{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}": os.environ.get("SystemRoot", r"C:\Windows") + r"\System32",
            "{F38BF404-1D43-42F2-9305-67DE0B28FC23}": os.environ.get("SystemRoot", r"C:\Windows"),
            "{D65231B0-B2F1-4857-A4CE-A8E7C6EA7D27}": os.environ.get("SystemRoot", r"C:\Windows") + r"\SysWOW64",
        }

        if guid_str.upper() in guid_map:
            base_dir = guid_map[guid_str.upper()]
            resolved = os.path.join(base_dir, rel_part)
            if os.path.exists(resolved):
                return resolved

    return raw_path


def is_ignored_executable(exe_name: str, display_name: str = "") -> bool:
    """Filters out Windows OS internal helpers, background updaters, and uninstallation stubs."""
    low_exe = exe_name.lower()
    low_name = display_name.lower()

    exact_ignored = {
        "uninstall.exe",
        "unins000.exe",
        "unins001.exe",
        "helper.exe",
        "crashpad_handler.exe",
        "notification_helper.exe",
        "setup.exe",
        "installer.exe",
        "update.exe",
        "svchost.exe",
        "rundll32.exe",
        "dllhost.exe",
        "conhost.exe",
        "cmd.exe",
        "powershell.exe",
        "pwsh.exe",
        "wscript.exe",
        "cscript.exe",
    }
    if low_exe in exact_ignored:
        return True

    ignored_keywords = [
        "uninstall",
        "remove",
        "crashreporter",
        "crashhandler",
        "feedback",
        "elevated",
        "elevate",
        "notification",
        "diagnostics",
        "troubleshoot",
        "qtwebengineprocess",
        "chrome_proxy",
        "language_server",
        "browser_broker",
    ]

    for kw in ignored_keywords:
        if kw in low_exe:
            return True

    return False


def clean_app_display_name(raw_name: str) -> str:
    """Normalizes application names to clean, friendly titles."""
    name = raw_name.strip()
    if name.lower().endswith(".exe"):
        name = name[:-4].strip()

    # Remove trailing version or architecture tags
    for suffix in [" (64-bit)", " (32-bit)", " (x64)", " (x86)", " 64-bit", " 32-bit"]:
        if name.endswith(suffix):
            name = name[:-len(suffix)].strip()

    # Special friendly name overrides
    clean_map = {
        "5319275a.whatsappdesktop": "WhatsApp",
        "whatsappdesktop": "WhatsApp",
        "whatsapp": "WhatsApp",
        "facebook.instagrambeta": "Instagram",
        "instagram": "Instagram",
        "appleinc.applemusicwin": "Apple Music",
        "applemusicwin": "Apple Music",
        "applemusic": "Apple Music",
        "amplibraryagent": "Apple Music",
        "defaults": "Apple Music",
        "openai.chatgpt-desktop": "ChatGPT",
        "chatgpt classic": "ChatGPT",
        "brave-browser": "Brave",
        "brave": "Brave",
        "photoshop.adobe.com": "Photoshop (Web)",
        "adobe photoshop web": "Photoshop (Web)",
        "microsoft.windowsnotpad": "Notepad",
        "microsoft.windowscalculator": "Calculator",
        "microsoft.windowscamera": "Camera",
        "microsoft.windowsalarms": "Clock",
        "microsoft.windows.photos": "Photos",
        "microsoft.windowsterminal": "Terminal",
        "microsoft.paint": "Paint",
        "microsoft.screensketch": "Snipping Tool",
        "microsoft.xboxgamingoverlay": "Xbox Game Bar",
    }

    low = name.lower()
    if low in clean_map:
        return clean_map[low]

    return name


def _find_uwp_logo(root_dir: str, rel_logo: str) -> str:
    """Resolves highest-fidelity logo file in UWP package directory."""
    if not rel_logo:
        for sub in ["Assets", "Images"]:
            sdir = os.path.join(root_dir, sub)
            if os.path.exists(sdir):
                for f in os.listdir(sdir):
                    if ("44" in f or "logo" in f.lower() or "tile" in f.lower()) and f.lower().endswith(".png"):
                        return os.path.join(sdir, f)
        return ""

    full = os.path.join(root_dir, rel_logo)
    if os.path.exists(full):
        return full

    base, ext = os.path.splitext(full)
    for suffix in [
        ".targetsize-44",
        ".targetsize-48",
        ".targetsize-36",
        ".targetsize-32",
        ".targetsize-256",
        ".scale-200",
        ".scale-150",
        ".scale-100",
        ".altform-unplated_targetsize-44",
        ".altform-lightunplated_targetsize-44",
    ]:
        cand = base + suffix + ext
        if os.path.exists(cand):
            return cand

    pdir = os.path.dirname(full)
    if os.path.exists(pdir):
        for f in os.listdir(pdir):
            if ("44" in f or "logo" in f.lower()) and f.lower().endswith(".png"):
                return os.path.join(pdir, f)

    return ""


def _scan_uwp_store_packages() -> List[AppInfo]:
    """
    Scans Windows Store / UWP packages (WhatsApp, Instagram, Apple Music, ChatGPT, Photoshop, etc.).
    Extracts friendly display names, logos, real executables, companion executables, package family names,
    and associated service domains.
    """
    results: List[AppInfo] = []
    key_path = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"

    ignored_pkgs = [
        "vclibs", "native.framework", "ui.xaml", "directx", "languagepack",
        "mediaengine", "webexperience", "services", "sync", "runtime",
        "extension", "cbs", "coreai", "aifabric"
    ]

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as parent_key:
            num = winreg.QueryInfoKey(parent_key)[0]
            for i in range(num):
                pkg_name = winreg.EnumKey(parent_key, i)
                low_pkg = pkg_name.lower()
                if any(ign in low_pkg for ign in ignored_pkgs):
                    continue

                parts = pkg_name.split("_")
                pkg_family = f"{parts[0]}_{parts[-1]}" if len(parts) >= 3 else pkg_name

                try:
                    with winreg.OpenKey(parent_key, pkg_name) as pk:
                        root_dir = winreg.QueryValueEx(pk, "PackageRootFolder")[0]
                        if not root_dir or not os.path.exists(root_dir):
                            continue

                        manifest_file = os.path.join(root_dir, "AppxManifest.xml")
                        if not os.path.exists(manifest_file):
                            continue

                        manifest_content = ""
                        try:
                            with open(manifest_file, "r", encoding="utf-8", errors="replace") as mf:
                                manifest_content = mf.read()
                        except Exception:
                            pass

                        # Scan root_dir for all companion executables
                        companion_exes: List[str] = []
                        try:
                            for r, _, fs in os.walk(root_dir):
                                for f in fs:
                                    if f.lower().endswith(".exe") and not is_ignored_executable(f):
                                        companion_exes.append(os.path.join(r, f))
                        except Exception:
                            pass

                        # PWA App ID
                        pwa_match = re.search(r'--app-id=([a-zA-Z0-9]+)', manifest_content)
                        pwa_app_id = pwa_match.group(1) if pwa_match else ""

                        tree = ET.parse(manifest_file)
                        mroot = tree.getroot()

                        dname = ""
                        logo_rel = ""
                        exe_target = ""

                        # Parse AppxManifest elements
                        for elem in mroot.iter():
                            tag = elem.tag.split("}")[-1]
                            if tag == "VisualElements":
                                cand_name = elem.attrib.get("DisplayName", "")
                                app_entry = elem.attrib.get("AppListEntry", "").lower()
                                if cand_name and not cand_name.startswith("ms-resource:") and app_entry != "none":
                                    if cand_name.lower() not in ("defaults", "app", "none", "amplibraryagent"):
                                        dname = cand_name
                                logo_rel = elem.attrib.get("Square44x44Logo") or elem.attrib.get("Square150x150Logo") or ""
                            elif tag == "Properties" and not dname:
                                for ch in elem:
                                    if ch.tag.split("}")[-1] == "DisplayName" and ch.text and not ch.text.startswith("ms-resource:"):
                                        dname = ch.text
                                        break
                            elif tag == "Application" and "Executable" in elem.attrib and not exe_target:
                                cand_exe = os.path.join(root_dir, elem.attrib["Executable"])
                                if os.path.exists(cand_exe) and not is_ignored_executable(os.path.basename(cand_exe)):
                                    exe_target = cand_exe

                        if not exe_target and companion_exes:
                            for c in companion_exes:
                                bname = os.path.basename(c).lower()
                                if any(x in bname for x in ["app", "main", "root", parts[0].lower()]):
                                    exe_target = c
                                    break
                            if not exe_target:
                                exe_target = companion_exes[0]

                        # Fallback friendly name
                        if not dname or dname.startswith("ms-resource:") or dname.lower() in ("defaults", "app", "amplibraryagent"):
                            short = parts[0].split(".")[-1]
                            dname = short.replace("Desktop", "").replace("Beta", "").replace("Win", "")

                        friendly_name = clean_app_display_name(dname)
                        logo_path = _find_uwp_logo(root_dir, logo_rel)

                        # Resolve domains
                        domains = resolve_domains_for_app(friendly_name, manifest_content, pkg_name)

                        results.append(AppInfo(
                            id=os.path.normcase(os.path.abspath(exe_target)) if exe_target else f"pkg:{pkg_family.lower()}",
                            name=friendly_name,
                            exe_path=exe_target,
                            companion_exes=companion_exes,
                            package_family=pkg_family,
                            domains=domains,
                            pwa_app_id=pwa_app_id,
                            icon_source=logo_path or exe_target,
                            source="Windows Store",
                        ))
                except Exception:
                    continue
    except Exception:
        pass

    return results


def _scan_start_apps_com() -> List[Dict[str, str]]:
    """
    Queries Windows shell:AppsFolder directly via Shell.Application COM
    to retrieve human-friendly Start Menu & Store application names
    with ZERO subprocesses and ZERO PowerShell windows.
    """
    results: List[Dict[str, str]] = []
    if not HAS_WIN32COM:
        return results

    co_init = False
    try:
        pythoncom.CoInitialize()
        co_init = True
        shell = win32com.client.Dispatch("Shell.Application")
        ns = shell.NameSpace("shell:AppsFolder")
        if ns is not None:
            for item in ns.Items():
                try:
                    name = (item.Name or "").strip()
                    app_id = (item.Path or "").strip()
                    if name and app_id:
                        results.append({"Name": name, "AppID": app_id})
                except Exception:
                    continue
    except Exception:
        pass
    finally:
        if co_init:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass
    return results


def _scan_start_menu_shortcuts() -> List[Tuple[str, str, str]]:
    """Scans Windows Start Menu .lnk shortcuts."""
    results: List[Tuple[str, str, str]] = []
    if not HAS_WIN32COM:
        return results

    menu_directories = [
        os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
        os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
    ]

    co_init = False
    try:
        pythoncom.CoInitialize()
        co_init = True
        shell = win32com.client.Dispatch("WScript.Shell")
    except Exception:
        if co_init:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass
        return results

    try:
        for mdir in menu_directories:
            if not os.path.exists(mdir):
                continue
            for root, _, files in os.walk(mdir):
                for file in files:
                    if not file.lower().endswith(".lnk"):
                        continue

                    display_name = file[:-4].strip()
                    if is_ignored_executable("", display_name):
                        continue

                    shortcut_path = os.path.join(root, file)
                    try:
                        shortcut = shell.CreateShortcut(shortcut_path)
                        target = clean_target_path(shortcut.TargetPath)
                        if target and not is_ignored_executable(os.path.basename(target), display_name):
                            icon_loc = clean_target_path(shortcut.IconLocation) if shortcut.IconLocation else ""
                            results.append((clean_app_display_name(display_name), target, icon_loc or target))
                    except Exception:
                        continue
    finally:
        if co_init:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass

    return results


def _scan_registry_uninstall() -> List[Dict[str, str]]:
    """Scans Windows Registry Uninstall keys."""
    results: List[Dict[str, str]] = []
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]

    for root_hkey, subkey_path in reg_paths:
        try:
            with winreg.OpenKey(root_hkey, subkey_path) as parent_key:
                num_subkeys = winreg.QueryInfoKey(parent_key)[0]
                for i in range(num_subkeys):
                    try:
                        key_name = winreg.EnumKey(parent_key, i)
                        with winreg.OpenKey(parent_key, key_name) as app_key:
                            def get_val(vname):
                                try:
                                    return winreg.QueryValueEx(app_key, vname)[0]
                                except Exception:
                                    return ""

                            disp_name = get_val("DisplayName")
                            if not disp_name or get_val("SystemComponent") == 1:
                                continue

                            if is_ignored_executable("", disp_name):
                                continue

                            install_loc = get_val("InstallLocation")
                            disp_icon = get_val("DisplayIcon")
                            version = get_val("DisplayVersion")
                            publisher = get_val("Publisher")

                            resolved_exe = clean_target_path(disp_icon)
                            if not resolved_exe and install_loc and os.path.exists(install_loc):
                                try:
                                    for fname in os.listdir(install_loc):
                                        if fname.lower().endswith(".exe") and not is_ignored_executable(fname, disp_name):
                                            resolved_exe = os.path.join(install_loc, fname)
                                            break
                                except Exception:
                                    pass

                            if resolved_exe:
                                results.append({
                                    "name": clean_app_display_name(disp_name),
                                    "exe_path": resolved_exe,
                                    "version": str(version),
                                    "publisher": str(publisher),
                                    "icon_source": clean_target_path(disp_icon) or resolved_exe,
                                })
                    except Exception:
                        continue
        except Exception:
            continue

    return results


def discover_installed_apps(sync_firewall_data: Optional[Dict] = None) -> List[AppInfo]:
    """
    Universal multi-source scanner:
    Aggregates applications across Windows Store/UWP packages, Get-StartApps,
    Start Menu shortcuts (.lnk), and Registry Uninstall databases.
    Resolves clean user-friendly names, companion executables, package families,
    and associated service domains.
    Returns sorted list of AppInfo objects with updated firewall blocked states.
    """
    apps_by_id: Dict[str, AppInfo] = {}

    # 1. First Pass: Windows Store & UWP packages (WhatsApp, Instagram, Apple Music, ChatGPT, Photoshop, etc.)
    uwp_apps = _scan_uwp_store_packages()
    for app in uwp_apps:
        apps_by_id[app.id] = app

    # 2. Second Pass: Windows shell:AppsFolder COM for official Start Menu friendly names
    start_apps_raw = _scan_start_apps_com()
    for item in start_apps_raw:
        raw_name = item.get("Name", "")
        app_id = item.get("AppID", "")
        if not raw_name or not app_id:
            continue

        if any(ign in raw_name.lower() for ign in ["uninstall", "help", "readme", "documentation", "release notes", "license"]):
            continue
        if any(app_id.lower().endswith(ext) for ext in [".txt", ".chm", ".html", ".htm", ".url"]) or app_id.startswith("http"):
            continue

        friendly_name = clean_app_display_name(raw_name)

        # UWP App from StartApps
        if "!" in app_id:
            pkg_family = app_id.split("!")[0]
            pkg_id = f"pkg:{pkg_family.lower()}"

            matched = False
            for k, app in apps_by_id.items():
                if app.package_family.lower() == pkg_family.lower() or app.name.lower() == friendly_name.lower():
                    app.name = friendly_name
                    matched = True
                    break

            if not matched:
                domains = resolve_domains_for_app(friendly_name, "", pkg_family)
                apps_by_id[pkg_id] = AppInfo(
                    id=pkg_id,
                    name=friendly_name,
                    package_family=pkg_family,
                    domains=domains,
                    source="Windows Store",
                )
        else:
            # Desktop application
            resolved = resolve_guid_path(app_id)
            if resolved.lower().endswith(".exe") and os.path.exists(resolved):
                norm_key = os.path.normcase(os.path.abspath(resolved))
                domains = resolve_domains_for_app(friendly_name)
                if norm_key in apps_by_id:
                    apps_by_id[norm_key].name = friendly_name
                    if not apps_by_id[norm_key].domains:
                        apps_by_id[norm_key].domains = domains
                else:
                    apps_by_id[norm_key] = AppInfo(
                        id=norm_key,
                        name=friendly_name,
                        exe_path=resolved,
                        icon_source=resolved,
                        domains=domains,
                        source="Start Menu",
                    )

    # 3. Third Pass: Start Menu Shortcuts (.lnk files)
    for name, path, icon_loc in _scan_start_menu_shortcuts():
        norm_key = os.path.normcase(os.path.abspath(path))
        domains = resolve_domains_for_app(name)
        if norm_key in apps_by_id:
            if not apps_by_id[norm_key].icon_source:
                apps_by_id[norm_key].icon_source = icon_loc
            if not apps_by_id[norm_key].domains:
                apps_by_id[norm_key].domains = domains
        else:
            apps_by_id[norm_key] = AppInfo(
                id=norm_key,
                name=clean_app_display_name(name),
                exe_path=path,
                icon_source=icon_loc or path,
                domains=domains,
                source="Start Menu",
            )

    # 4. Fourth Pass: Registry Uninstall
    for entry in _scan_registry_uninstall():
        norm_key = os.path.normcase(os.path.abspath(entry["exe_path"]))
        domains = resolve_domains_for_app(entry["name"])
        if norm_key in apps_by_id:
            existing = apps_by_id[norm_key]
            if entry.get("version"):
                existing.version = entry["version"]
            if entry.get("publisher"):
                existing.publisher = entry["publisher"]
            if entry.get("icon_source") and not existing.icon_source:
                existing.icon_source = entry["icon_source"]
            if not existing.domains:
                existing.domains = domains
        else:
            apps_by_id[norm_key] = AppInfo(
                id=norm_key,
                name=clean_app_display_name(entry["name"]),
                exe_path=entry["exe_path"],
                version=entry.get("version", ""),
                publisher=entry.get("publisher", ""),
                icon_source=entry.get("icon_source", entry["exe_path"]),
                domains=domains,
                source="Registry",
            )

    # Filter out empty, self, or duplicate entries
    deduped: Dict[str, AppInfo] = {}
    for app in apps_by_id.values():
        key = app.name.lower()
        if "appnetblocker" in key:
            continue
        if key in deduped:
            existing = deduped[key]
            # Merge domains and companion exes
            if app.domains:
                existing.domains = sorted(list(set(existing.domains + app.domains)))
            if app.companion_exes:
                existing.companion_exes = sorted(list(set(existing.companion_exes + app.companion_exes)))
            if not existing.pwa_app_id and app.pwa_app_id:
                existing.pwa_app_id = app.pwa_app_id
            if app.exe_path and not existing.exe_path:
                existing.exe_path = app.exe_path
                existing.id = app.id
        else:
            deduped[key] = app

    # Check blocked state using firewall & hosts sync data
    if sync_firewall_data is not None:
        import firewall
        blocked_hashes = sync_firewall_data.get("blocked_hashes", set())
        blocked_paths = sync_firewall_data.get("blocked_paths", set())
        disabled_pkgs = sync_firewall_data.get("disabled_pkgs", set())
        disabled_sids = sync_firewall_data.get("disabled_sids", set())

        for app in deduped.values():
            app_hash = firewall.get_app_hash(app.id)
            is_blocked = app_hash in blocked_hashes
            if not is_blocked and app.package_family:
                is_blocked = app.package_family.lower() in disabled_pkgs
                if not is_blocked and disabled_sids:
                    sid = firewall.derive_package_sid(app.package_family)
                    if sid and sid.lower() in disabled_sids:
                        is_blocked = True
            if not is_blocked and app.exe_path:
                norm_p = os.path.normcase(os.path.abspath(app.exe_path))
                is_blocked = norm_p in blocked_paths
            app.is_blocked = is_blocked

    # Sort alphabetically by friendly name
    sorted_apps = sorted(deduped.values(), key=lambda a: a.name.lower())
    return sorted_apps


if __name__ == "__main__":
    print("Scanning installed applications...")
    discovered = discover_installed_apps()
    print(f"Total applications discovered: {len(discovered)}")
    target_keywords = ["whatsapp", "instagram", "apple music", "chatgpt", "brave", "vlc", "winrar"]
    print("\nVerified friendly apps:")
    for app in discovered:
        if any(k in app.name.lower() for k in target_keywords):
            print(f"  • Name: {app.name:20} | Exe: {app.exe_path or 'Store Package'} | Domains: {len(app.domains)}")
