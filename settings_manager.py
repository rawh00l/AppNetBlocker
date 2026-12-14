"""
AppNetBlocker - Persistent Settings Manager
Stores user preferences (theme, auto-update, tray behavior, access mode, last seen version)
in %APPDATA%\\AppNetBlocker\\settings.json.
"""

import os
import json
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Any

from app_info_meta import APP_NAME


DEFAULT_THEME = "system"


@dataclass
class AppSettings:
    theme: str = DEFAULT_THEME
    auto_check_updates: bool = True
    minimize_to_tray: bool = False
    confirm_restore_all: bool = True
    last_checked_version: str = ""
    last_seen_version: str = ""
    permission_mode_chosen: bool = False
    preferred_access_mode: str = "service"  # "service" | "temporary"
    firewall_paused: bool = False
    paused_snapshot: List[Dict[str, Any]] = field(default_factory=list)


def _get_settings_path() -> str:
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    config_dir = os.path.join(appdata, APP_NAME)
    os.makedirs(config_dir, exist_ok=True)
    return os.path.join(config_dir, "settings.json")


def load_settings() -> AppSettings:
    """Loads persisted settings from disk, falling back cleanly to defaults."""
    path = _get_settings_path()
    defaults = AppSettings()
    if not os.path.exists(path):
        return defaults

    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            return defaults
        return AppSettings(
            theme=str(raw.get("theme", defaults.theme)),
            auto_check_updates=bool(raw.get("auto_check_updates", defaults.auto_check_updates)),
            minimize_to_tray=bool(raw.get("minimize_to_tray", defaults.minimize_to_tray)),
            confirm_restore_all=bool(raw.get("confirm_restore_all", defaults.confirm_restore_all)),
            last_checked_version=str(raw.get("last_checked_version", "")),
            last_seen_version=str(raw.get("last_seen_version", "")),
            permission_mode_chosen=bool(raw.get("permission_mode_chosen", False)),
            preferred_access_mode=str(raw.get("preferred_access_mode", defaults.preferred_access_mode)),
            firewall_paused=bool(raw.get("firewall_paused", False)),
            paused_snapshot=list(raw.get("paused_snapshot", []) or []),
        )
    except Exception:
        return defaults


def save_settings(settings: AppSettings) -> bool:
    """Persists settings atomically to disk."""
    path = _get_settings_path()
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(asdict(settings), f, indent=2)
        os.replace(tmp_path, path)
        return True
    except Exception:
        return False
