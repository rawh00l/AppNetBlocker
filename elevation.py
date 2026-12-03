"""
AppNetBlocker - Elevation Module
Handles seamless Windows UAC elevation if not launched as Administrator.
"""

import sys
import os
import ctypes
import subprocess


def is_admin() -> bool:
    """Check if the current process has administrative privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def elevate_and_relaunch() -> bool:
    """
    Relaunches the current application with administrative privileges via UAC prompt.
    Returns True if elevation was initiated (and exits the parent process),
    or False if the user rejected the UAC prompt or an error occurred.
    """
    if is_admin():
        return True

    try:
        if getattr(sys, "frozen", False):
            # Running as compiled PyInstaller executable
            executable = sys.executable
            arguments = " ".join([f'"{arg}"' for arg in sys.argv[1:]])
        else:
            # Running as Python script
            executable = sys.executable
            # Ensure script path is quoted
            script_args = [f'"{arg}"' for arg in sys.argv]
            arguments = " ".join(script_args)

        cwd = os.getcwd()

        # ShellExecuteW: 1 = SW_SHOWNORMAL
        result = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            executable,
            arguments,
            cwd,
            1,
        )

        # ShellExecute returns an HINSTANCE > 32 on success
        if result > 32:
            sys.exit(0)
        else:
            return False
    except Exception as e:
        return False


def ensure_admin(prompt_user: bool = True) -> bool:
    """
    Ensures the process is running as administrator.
    If prompt_user is True, attempts to elevate and relaunch.
    """
    if is_admin():
        return True
    if prompt_user:
        return elevate_and_relaunch()
    return False


if __name__ == "__main__":
    print(f"Is Admin: {is_admin()}")
    if not is_admin():
        print("Requesting elevation...")
        elevate_and_relaunch()
