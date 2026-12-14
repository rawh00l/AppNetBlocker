"""
AppNetBlocker - Shared Windows Installation & Uninstallation Utilities
Registers Windows Installed Apps entry, Start Menu & Desktop shortcuts (COM WScript.Shell),
installs/removes the background service, and cleans up cleanly on uninstall.
"""

import os
import sys
import shutil
import winreg
import ctypes
import subprocess
from typing import Tuple

try:
    import win32com.client
    HAS_WSH = True
except ImportError:
    HAS_WSH = False

from app_info_meta import APP_NAME, APP_VERSION, APP_AUTHOR, GITHUB_REPO_URL
import elevation
import service_client
import settings_manager
import firewall

DEFAULT_INSTALL_DIR = r"C:\Program Files\AppNetBlocker"
UNINSTALL_REG_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\AppNetBlocker"


def is_app_installed_in_system() -> bool:
    """Checks if AppNetBlocker is registered in Windows Installed Apps."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_REG_PATH, 0, winreg.KEY_READ):
            return True
    except FileNotFoundError:
        return False
    except Exception:
        return False


def get_installed_dir() -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_REG_PATH, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, "InstallLocation")
            if val:
                return str(val)
    except Exception:
        pass
    return DEFAULT_INSTALL_DIR


def _create_shortcut(shortcut_path: str, target_path: str, icon_path: str, working_dir: str):
    if not HAS_WSH:
        return
    os.makedirs(os.path.dirname(shortcut_path), exist_ok=True)
    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut = shell.CreateShortcut(shortcut_path)
    shortcut.TargetPath = target_path
    shortcut.WorkingDirectory = working_dir
    shortcut.IconLocation = icon_path if os.path.exists(icon_path) else target_path
    shortcut.Description = "Instant Per-App Internet Access Controller"
    shortcut.Save()


def _write_uninstall_registry(install_dir: str, exe_path: str, icon_path: str):
    total_kb = 0
    for root, _, files in os.walk(install_dir):
        for f in files:
            try:
                total_kb += os.path.getsize(os.path.join(root, f)) // 1024
            except Exception:
                pass

    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_REG_PATH, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, APP_AUTHOR)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, icon_path if os.path.exists(icon_path) else exe_path)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, install_dir)
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{exe_path}" --uninstall')
        winreg.SetValueEx(key, "QuietUninstallString", 0, winreg.REG_SZ, f'"{exe_path}" --uninstall --silent')
        winreg.SetValueEx(key, "URLInfoAbout", 0, winreg.REG_SZ, GITHUB_REPO_URL)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, max(1024, total_kb))
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def perform_install(
    src_app_exe: str,
    src_service_exe: str,
    src_icon: str,
    install_dir: str = DEFAULT_INSTALL_DIR,
    create_desktop_shortcut: bool = True,
    install_permanent_service: bool = True,
) -> Tuple[bool, str]:
    """
    Performs complete Windows application installation (requires Admin):
      1. Copies AppNetBlocker.exe, AppNetBlockerService.exe, and app.ico into install_dir.
      2. Stops running service if upgrading, then installs & starts AppNetBlockerSvc if selected.
      3. Registers Windows Settings > Installed Apps Uninstall key.
      4. Creates Start Menu and Desktop shortcuts cleanly via WScript.Shell COM.
    """
    if not elevation.is_admin():
        return False, "Administrator privileges required for installation."

    try:
        os.makedirs(install_dir, exist_ok=True)
        dest_exe = os.path.join(install_dir, "AppNetBlocker.exe")
        dest_svc = os.path.join(install_dir, "AppNetBlockerService.exe")
        dest_ico = os.path.join(install_dir, "app.ico")

        # Stop service cleanly before overwriting binaries if upgrading
        if service_client.is_service_installed():
            service_client.stop_and_remove_service()

        if src_app_exe and os.path.exists(src_app_exe):
            if os.path.normcase(os.path.abspath(src_app_exe)) != os.path.normcase(os.path.abspath(dest_exe)):
                shutil.copy2(src_app_exe, dest_exe)
        if src_service_exe and os.path.exists(src_service_exe):
            if os.path.normcase(os.path.abspath(src_service_exe)) != os.path.normcase(os.path.abspath(dest_svc)):
                shutil.copy2(src_service_exe, dest_svc)
        if src_icon and os.path.exists(src_icon):
            if os.path.normcase(os.path.abspath(src_icon)) != os.path.normcase(os.path.abspath(dest_ico)):
                shutil.copy2(src_icon, dest_ico)

        # Install or remove background service based on user choice
        if install_permanent_service:
            svc_ok, svc_msg = service_client.install_and_start_service(dest_svc)
            if not svc_ok:
                return False, svc_msg

        # Register in Windows Installed Apps
        _write_uninstall_registry(install_dir, dest_exe, dest_ico)

        # Start Menu & Desktop shortcuts
        start_menu_lnk = os.path.join(
            os.environ.get("ProgramData", r"C:\ProgramData"),
            r"Microsoft\Windows\Start Menu\Programs\AppNetBlocker\AppNetBlocker.lnk",
        )
        _create_shortcut(start_menu_lnk, dest_exe, dest_ico, install_dir)

        if create_desktop_shortcut:
            desktop_lnk = os.path.join(os.path.expanduser("~"), "Desktop", "AppNetBlocker.lnk")
            _create_shortcut(desktop_lnk, dest_exe, dest_ico, install_dir)

        # Save chosen mode
        st = settings_manager.load_settings()
        st.permission_mode_chosen = True
        st.preferred_access_mode = "service" if install_permanent_service else "temporary"
        settings_manager.save_settings(st)

        return True, f"{APP_NAME} installed cleanly to {install_dir}."
    except Exception as e:
        return False, f"Installation failed: {e}"


def launch_unelevated(exe_path: str):
    """Launches the installed GUI via Explorer shell so it runs cleanly without elevated UAC token."""
    try:
        subprocess.Popen(
            ["explorer.exe", exe_path],
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
    except Exception:
        pass


def perform_uninstall(restore_rules: bool = True) -> Tuple[bool, str]:
    """
    Completely uninstalls AppNetBlocker from the system (requires Admin):
      1. Stops & deletes AppNetBlockerSvc.
      2. Optionally restores all managed firewall rules & hosts entries.
      3. Removes Start Menu & Desktop shortcuts.
      4. Deletes Registry Uninstall key.
      5. Removes install folder cleanly (with delayed self-delete if executing from inside it).
    """
    if not elevation.is_admin():
        return False, "Administrator privileges required for uninstallation."

    install_dir = get_installed_dir()
    try:
        service_client.stop_and_remove_service()

        if restore_rules:
            firewall.unblock_all_managed()

        # Remove Start Menu folder & Desktop shortcut
        start_menu_dir = os.path.join(
            os.environ.get("ProgramData", r"C:\ProgramData"),
            r"Microsoft\Windows\Start Menu\Programs\AppNetBlocker",
        )
        if os.path.exists(start_menu_dir):
            shutil.rmtree(start_menu_dir, ignore_errors=True)

        desktop_lnk = os.path.join(os.path.expanduser("~"), "Desktop", "AppNetBlocker.lnk")
        if os.path.exists(desktop_lnk):
            try:
                os.remove(desktop_lnk)
            except Exception:
                pass

        # Remove Uninstall Registry entry
        try:
            winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_REG_PATH)
        except Exception:
            pass

        # Clean install directory
        if install_dir and os.path.exists(install_dir):
            # Delete non-locked files immediately, schedule folder removal after process exits
            for root, _, files in os.walk(install_dir):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        os.remove(fp)
                    except Exception:
                        pass

            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0
            subprocess.Popen(
                ["cmd.exe", "/c", f'ping -n 3 127.0.0.1 >nul & rmdir /s /q "{install_dir}"'],
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )

        return True, f"{APP_NAME} has been uninstalled cleanly."
    except Exception as e:
        return False, f"Uninstallation encountered an issue: {e}"
