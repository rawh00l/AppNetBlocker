"""
AppNetBlocker - Curated WCAG AA Theme System
Provides high-contrast dark, light, and Windows System-adaptive palettes
with surface layering tokens for borderless Apple System Settings aesthetics.
"""

import sys
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class ThemePalette:
    key: str
    label: str
    is_dark: bool
    bg_window: str
    bg_surface: str
    bg_surface_hover: str
    bg_input: str
    bg_input_focus: str
    border: str
    border_hover: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_bg: str
    green: str
    green_bg: str
    red: str
    red_bg: str
    amber: str
    amber_bg: str
    switch_off_rgb: tuple
    switch_on_rgb: tuple
    segment_track_bg: str
    segment_active_bg: str
    scrollbar: str
    scrollbar_hover: str


THEMES: Dict[str, ThemePalette] = {
    "obsidian": ThemePalette(
        key="obsidian",
        label="Obsidian",
        is_dark=True,
        bg_window="#121214",
        bg_surface="#1B1B1F",
        bg_surface_hover="#242429",
        bg_input="#1B1B1F",
        bg_input_focus="#222228",
        border="#2B2B32",
        border_hover="#3C3C46",
        text_primary="#F5F5F7",
        text_secondary="#AEAEB2",  # >= 7.8:1 on #1B1B1F
        text_muted="#8E8E93",      # >= 5.2:1 on #1B1B1F (WCAG AA)
        accent="#0A84FF",
        accent_hover="#3399FF",
        accent_bg="rgba(10, 132, 255, 0.16)",
        green="#34C759",
        green_bg="rgba(52, 199, 89, 0.16)",
        red="#FF5A52",
        red_bg="rgba(255, 90, 82, 0.16)",
        amber="#FFB340",
        amber_bg="rgba(255, 179, 64, 0.16)",
        switch_off_rgb=(54, 54, 60),
        switch_on_rgb=(52, 199, 89),
        segment_track_bg="#18181C",
        segment_active_bg="#2E2E36",
        scrollbar="#32323A",
        scrollbar_hover="#4A4A54",
    ),
    "amoled": ThemePalette(
        key="amoled",
        label="AMOLED",
        is_dark=True,
        bg_window="#000000",
        bg_surface="#121215",
        bg_surface_hover="#1C1C21",
        bg_input="#121215",
        bg_input_focus="#18181E",
        border="#24242B",
        border_hover="#383842",
        text_primary="#FFFFFF",
        text_secondary="#AEAEB5",
        text_muted="#8E8E96",
        accent="#0A84FF",
        accent_hover="#3399FF",
        accent_bg="rgba(10, 132, 255, 0.16)",
        green="#30D158",
        green_bg="rgba(48, 209, 88, 0.16)",
        red="#FF5A52",
        red_bg="rgba(255, 90, 82, 0.16)",
        amber="#FFB340",
        amber_bg="rgba(255, 179, 64, 0.16)",
        switch_off_rgb=(46, 46, 52),
        switch_on_rgb=(48, 209, 88),
        segment_track_bg="#0F0F12",
        segment_active_bg="#24242A",
        scrollbar="#2A2A32",
        scrollbar_hover="#44444F",
    ),
    "midnight": ThemePalette(
        key="midnight",
        label="Midnight",
        is_dark=True,
        bg_window="#0D1117",
        bg_surface="#161B22",
        bg_surface_hover="#1F2630",
        bg_input="#161B22",
        bg_input_focus="#1D242E",
        border="#2A3340",
        border_hover="#3C495B",
        text_primary="#F0F6FC",
        text_secondary="#A5B0BC",
        text_muted="#8B949E",
        accent="#2F81F7",
        accent_hover="#5298FA",
        accent_bg="rgba(47, 129, 247, 0.18)",
        green="#3FB950",
        green_bg="rgba(63, 185, 80, 0.18)",
        red="#FF6B63",
        red_bg="rgba(255, 107, 99, 0.18)",
        amber="#E3B341",
        amber_bg="rgba(227, 179, 65, 0.18)",
        switch_off_rgb=(48, 54, 61),
        switch_on_rgb=(63, 185, 80),
        segment_track_bg="#131820",
        segment_active_bg="#262F3B",
        scrollbar="#2C3542",
        scrollbar_hover="#445265",
    ),
    "light": ThemePalette(
        key="light",
        label="Light",
        is_dark=False,
        bg_window="#EFEFF4",          # Clean macOS/iOS light canvas contrast vs #FFFFFF cards
        bg_surface="#FFFFFF",
        bg_surface_hover="#F7F7FA",
        bg_input="#FFFFFF",
        bg_input_focus="#FFFFFF",
        border="#D8D8DF",
        border_hover="#B8B8C4",
        text_primary="#141416",       # 18:1 on #FFFFFF
        text_secondary="#48484E",     # 8.8:1 on #FFFFFF (WCAG AAA)
        text_muted="#5C5C64",         # 6.3:1 on #FFFFFF (WCAG AA!)
        accent="#0062CC",             # 5.9:1 with white text / on white surface
        accent_hover="#0052AC",
        accent_bg="rgba(0, 98, 204, 0.10)",
        green="#157A32",              # 5.2:1 on light green tint
        green_bg="rgba(21, 122, 50, 0.11)",
        red="#C81E1E",                # 5.9:1 on light red tint
        red_bg="rgba(200, 30, 30, 0.10)",
        amber="#9A5400",              # 5.6:1 on light amber tint
        amber_bg="rgba(154, 84, 0, 0.11)",
        switch_off_rgb=(198, 198, 206),
        switch_on_rgb=(40, 178, 72),
        segment_track_bg="#E2E2EA",
        segment_active_bg="#FFFFFF",
        scrollbar="#C4C4CC",
        scrollbar_hover="#9D9DA6",
    ),
}

THEME_OPTIONS: List[Tuple[str, str]] = [
    ("system", "System"),
    ("obsidian", "Obsidian"),
    ("amoled", "AMOLED"),
    ("midnight", "Midnight"),
    ("light", "Light"),
]


def is_windows_dark_mode() -> bool:
    """Reads Windows 10/11 AppsUseLightTheme registry key (0 = Dark, 1 = Light)."""
    if sys.platform != "win32":
        return True
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return int(val) == 0
    except Exception:
        return True


def get_theme(key: str) -> ThemePalette:
    clean = (key or "").strip().lower()
    if clean == "system":
        return THEMES["obsidian"] if is_windows_dark_mode() else THEMES["light"]
    return THEMES.get(clean, THEMES["obsidian"])


def get_theme_label(key: str) -> str:
    clean = (key or "").strip().lower()
    if clean == "system":
        resolved = "Dark" if is_windows_dark_mode() else "Light"
        return f"System ({resolved})"
    return get_theme(clean).label
