"""
AppNetBlocker - Elevation & Privileged Task Helper
Handles temporary UAC relaunch as well as one-time UAC prompts for installing/removing
the background service or running the uninstaller without forcing UAC on every launch.
"""

import sys
import os
import ctypes
from ctypes import wintypes


def is_admin() -> bool:
    """Check if the current process has administrative privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def _build_launch_target(extra_args: str = ""):
    if getattr(sys, "frozen", False):
        executable = sys.executable
        args = extra_args
    else:
        executable = sys.executable
        script_path = os.path.abspath(sys.argv[0])
        args = f'"{script_path}" {extra_args}'.strip()
    return executable, args


def elevate_and_relaunch(extra_args: str = "--temporary-admin") -> bool:
    """
    Relaunches the current application with temporary administrative privileges via UAC prompt.
    Returns True if elevation succeeded and parent process exited.
    """
    if is_admin():
        return True

    try:
        executable, arguments = _build_launch_target(extra_args)
        cwd = os.getcwd()
        result = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            executable,
            arguments,
            cwd,
            1,
        )
        if result > 32:
            sys.exit(0)
        return False
    except Exception:
        return False


class _SHELLEXECUTEINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", wintypes.ULONG),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def run_elevated_action(flag_args: str, wait: bool = True) -> bool:
    """
    Runs a silent one-time privileged helper action (e.g. '--install-service' or '--remove-service')
    with a single UAC prompt and waits for its exit code without closing the main GUI window.
    """
    try:
        executable, arguments = _build_launch_target(flag_args)
        SEE_MASK_NOCLOSEPROCESS = 0x00000040
        sei = _SHELLEXECUTEINFO()
        sei.cbSize = ctypes.sizeof(_SHELLEXECUTEINFO)
        sei.fMask = SEE_MASK_NOCLOSEPROCESS
        sei.hwnd = None
        sei.lpVerb = "runas"
        sei.lpFile = executable
        sei.lpParameters = arguments
        sei.lpDirectory = os.path.dirname(executable)
        sei.nShow = 0  # SW_HIDE

        ok = ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei))
        if not ok:
            return False

        if sei.hProcess:
            try:
                if wait:
                    ctypes.windll.kernel32.WaitForSingleObject(sei.hProcess, 30000)
                    exit_code = wintypes.DWORD()
                    ctypes.windll.kernel32.GetExitCodeProcess(sei.hProcess, ctypes.byref(exit_code))
                    return exit_code.value == 0
                return True
            finally:
                ctypes.windll.kernel32.CloseHandle(sei.hProcess)
        return True
    except Exception:
        return False


def ensure_admin(prompt_user: bool = True) -> bool:
    if is_admin():
        return True
    if prompt_user:
        return elevate_and_relaunch()
    return False
