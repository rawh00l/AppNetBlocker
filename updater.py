"""
AppNetBlocker - GitHub Releases Auto-Update Service
Checks GitHub Releases API asynchronously and supports direct binary download.
"""

import os
import json
import urllib.request
import urllib.error
from dataclasses import dataclass
from typing import Optional, Callable, Tuple

from app_info_meta import APP_VERSION, GITHUB_RELEASES_API, GITHUB_RELEASES_URL


@dataclass
class UpdateInfo:
    has_update: bool
    current_version: str
    latest_version: str
    release_url: str
    download_url: str = ""
    asset_name: str = ""
    release_notes: str = ""
    error: str = ""


def parse_version(ver_str: str) -> Tuple[int, ...]:
    """Parses semantic version strings like 'v2.1.0' or '2.0.0' safely into integer tuples."""
    cleaned = (ver_str or "").strip().lstrip("vV")
    parts = []
    for token in cleaned.split("."):
        digits = "".join(ch for ch in token if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def check_for_updates(current_version: str = APP_VERSION, timeout: float = 7.0) -> UpdateInfo:
    """
    Queries GitHub Releases latest endpoint and compares versions cleanly.
    """
    req = urllib.request.Request(
        GITHUB_RELEASES_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"AppNetBlocker/{current_version}",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))

        tag_name = str(payload.get("tag_name") or "").strip()
        latest_clean = tag_name.lstrip("vV") or current_version
        html_url = str(payload.get("html_url") or GITHUB_RELEASES_URL)
        notes = str(payload.get("body") or "").strip()

        download_url = ""
        asset_name = ""
        assets = payload.get("assets") or []
        exe_assets = [a for a in assets if str(a.get("name") or "").lower().endswith(".exe")]
        # Prefer Setup installer over Portable executable
        preferred = next(
            (a for a in exe_assets if "setup" in str(a.get("name") or "").lower()),
            exe_assets[0] if exe_assets else None,
        )
        if preferred:
            download_url = str(preferred.get("browser_download_url") or "")
            asset_name = str(preferred.get("name") or "")

        has_update = parse_version(latest_clean) > parse_version(current_version)
        return UpdateInfo(
            has_update=has_update,
            current_version=current_version,
            latest_version=latest_clean,
            release_url=html_url,
            download_url=download_url,
            asset_name=asset_name,
            release_notes=notes,
        )

    except urllib.error.HTTPError as e:
        if e.code == 404:
            return UpdateInfo(
                has_update=False,
                current_version=current_version,
                latest_version=current_version,
                release_url=GITHUB_RELEASES_URL,
                error="No published releases found yet on GitHub.",
            )
        return UpdateInfo(
            has_update=False,
            current_version=current_version,
            latest_version=current_version,
            release_url=GITHUB_RELEASES_URL,
            error=f"Update check failed (HTTP {e.code}).",
        )
    except Exception as e:
        return UpdateInfo(
            has_update=False,
            current_version=current_version,
            latest_version=current_version,
            release_url=GITHUB_RELEASES_URL,
            error=f"Could not reach update server: {e}",
        )


def download_release_asset(
    download_url: str,
    dest_path: str,
    progress_cb: Optional[Callable[[int], None]] = None,
) -> Tuple[bool, str]:
    """Downloads the updated Windows .exe to dest_path with progress reporting (0..100)."""
    if not download_url:
        return False, "No downloadable Windows executable found in latest release."

    req = urllib.request.Request(
        download_url,
        headers={"User-Agent": f"AppNetBlocker/{APP_VERSION}"},
    )
    tmp_path = dest_path + ".download"
    try:
        with urllib.request.urlopen(req, timeout=30.0) as resp:
            total = int(resp.headers.get("Content-Length", "0") or 0)
            downloaded = 0
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            with open(tmp_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb and total > 0:
                        progress_cb(min(99, int((downloaded * 100) / total)))

        os.replace(tmp_path, dest_path)
        if progress_cb:
            progress_cb(100)
        return True, dest_path
    except Exception as e:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        return False, str(e)
