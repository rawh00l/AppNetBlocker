"""
AppNetBlocker - Curated Theme System
Provides cohesive dark, light, and Windows System-adaptive palettes for Desktop UI.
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
    green: str
    red: str
    amber: str
    switch_off_rgb: tuple
    switch_on_rgb: tuple
    segment_active_bg: str
    segment_active_border: str
    scrollbar: str
    scrollbar_hover: str


THEMES: Dict[str, ThemePalette] = {
    "obsidian": ThemePalette(
        key="obsidian",
        label="Obsidian",
        is_dark=True,
        bg_window="#121214",
        bg_surface="#1A1A1E",
        bg_surface_hover="#212126",
        bg_input="#1A1A1E",
        bg_input_focus="#1E1E23",
        border="#26262D",
        border_hover="#33333C",
        text_primary="#FFFFFF",
        text_secondary="#8E8E93",
        text_muted="#636366",
        accent="#0A84FF",
        green="#34C759",
        red="#FF453A",
        amber="#FF9F0A",
        switch_off_rgb=(51, 51, 56),
        switch_on_rgb=(52, 199, 89),
        segment_active_bg="#2E2E36",
        segment_active_border="#3E3E48",
        scrollbar="#2E2E36",
        scrollbar_hover="#484852",
    ),
    "amoled": ThemePalette(
        key="amoled",
        label="AMOLED",
        is_dark=True,
        bg_window="#000000",
        bg_surface="#111114",
        bg_surface_hover="#18181D",
        bg_input="#111114",
        bg_input_focus="#16161B",
        border="#222228",
        border_hover="#32323B",
        text_primary="#FFFFFF",
        text_secondary="#98989F",
        text_muted="#636366",
        accent="#0A84FF",
        green="#30D158",
        red="#FF453A",
        amber="#FF9F0A",
        switch_off_rgb=(44, 44, 48),
        switch_on_rgb=(48, 209, 88),
        segment_active_bg="#242429",
        segment_active_border="#383842",
        scrollbar="#27272E",
        scrollbar_hover="#3F3F48",
    ),
    "midnight": ThemePalette(
        key="midnight",
        label="Midnight",
        is_dark=True,
        bg_window="#0D1117",
        bg_surface="#161B22",
        bg_surface_hover="#1C222B",
        bg_input="#161B22",
        bg_input_focus="#1B222C",
        border="#262E3A",
        border_hover="#374252",
        text_primary="#F0F6FC",
        text_secondary="#8B949E",
        text_muted="#6E7681",
        accent="#2F81F7",
        green="#3FB950",
        red="#F85149",
        amber="#D29922",
        switch_off_rgb=(48, 54, 61),
        switch_on_rgb=(63, 185, 80),
        segment_active_bg="#262F3B",
        segment_active_border="#3A4758",
        scrollbar="#2A323D",
        scrollbar_hover="#414D5C",
    ),
    "light": ThemePalette(
        key="light",
        label="Light",
        is_dark=False,
        bg_window="#F2F2F7",
        bg_surface="#FFFFFF",
        bg_surface_hover="#F8F8FA",
        bg_input="#FFFFFF",
        bg_input_focus="#FFFFFF",
        border="#E2E2E8",
        border_hover="#C7C7D1",
        text_primary="#1C1C1E",
        text_secondary="#6C6C70",
        text_muted="#8E8E93",
        accent="#007AFF",
        green="#28CD41",
        red="#FF3B30",
        amber="#FF9500",
        switch_off_rgb=(210, 210, 215),
        switch_on_rgb=(40, 205, 65),
        segment_active_bg="#E5E5EA",
        segment_active_border="#D1D1D6",
        scrollbar="#C7C7CC",
        scrollbar_hover="#AEAEB2",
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


def get_theme_label(theme_key: str) -> str:
    for k, label in THEME_OPTIONS:
        if k == theme_key:
            return label
    return "Obsidian"


def get_theme(theme_key: str) -> ThemePalette:
    if theme_key == "system":
        return THEMES["obsidian"] if is_windows_dark_mode() else THEMES["light"]
    return THEMES.get(theme_key, THEMES["obsidian"])
