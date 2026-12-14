"""
AppNetBlocker - Windows Background Service Client & Manager
Handles zero-UAC IPC over Named Pipe (\\\\.\\pipe\\AppNetBlockerService) and
clean Win32 SCM installation/removal for Permanent Access mode.
"""

import os
import sys
import json
import winreg
import ctypes
from typing import Optional, Dict, Any, Tuple

try:
    import win32file
    import win32pipe
    import win32service
    import win32serviceutil
    HAS_WIN32_IPC = True
except ImportError:
    HAS_WIN32_IPC = False

import elevation

SERVICE_NAME = "AppNetBlockerSvc"
SERVICE_DISPLAY_NAME = "AppNetBlocker Firewall Service"
SERVICE_DESC = "Manages AppNetBlocker per-application firewall rules and local DNS isolation without repeated UAC prompts."
PIPE_PATH = r"\\.\pipe\AppNetBlockerService"


def is_service_installed() -> bool:
    """Checks Registry cleanly (no subprocess) to see if AppNetBlockerSvc is registered."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            rf"SYSTEM\CurrentControlSet\Services\{SERVICE_NAME}",
        ):
            return True
    except FileNotFoundError:
        return False
    except Exception:
        return False


def send_command(payload: Dict[str, Any], timeout_ms: int = 4000) -> Optional[Dict[str, Any]]:
    """Sends a JSON command synchronously over the AppNetBlocker Named Pipe."""
    if not HAS_WIN32_IPC or sys.platform != "win32":
        return None

    import time
    for attempt in range(3):
        try:
            win32pipe.WaitNamedPipe(PIPE_PATH, min(timeout_ms, 500))
            handle = win32file.CreateFile(
                PIPE_PATH,
                win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                0,
                None,
                win32file.OPEN_EXISTING,
                0,
                None,
            )
            try:
                data_bytes = (json.dumps(payload) + "\n").encode("utf-8")
                win32file.WriteFile(handle, data_bytes)

                chunks = []
                while True:
                    hr, chunk = win32file.ReadFile(handle, 65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    if b"\n" in chunk:
                        break

                raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
                if not raw:
                    return None
                return json.loads(raw.splitlines()[0])
            finally:
                win32file.CloseHandle(handle)
        except Exception:
            if attempt < 2:
                time.sleep(0.03)
                continue
            return None
    return None


def is_service_available() -> bool:
    """Returns True if AppNetBlockerSvc is running and responsive on Named Pipe."""
    resp = send_command({"cmd": "ping"}, timeout_ms=500)
    return bool(resp and resp.get("ok"))


def get_access_mode() -> str:
    """
    Returns current privilege mode:
      - 'service': Permanent background service active (zero UAC)
      - 'admin': Temporary elevated administrator session
      - 'standard': Unprivileged session (requires service or temporary elevation)
    """
    if is_service_available():
        return "service"
    if elevation.is_admin():
        return "admin"
    return "standard"


def find_service_binary() -> str:
    """Locates AppNetBlockerService.exe next to the running binary or source tree."""
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, "AppNetBlockerService.exe"))
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, "AppNetBlockerService.exe"))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, "AppNetBlockerService.exe"))
    candidates.append(r"C:\Program Files\AppNetBlocker\AppNetBlockerService.exe")

    for c in candidates:
        if c and os.path.exists(c):
            return c
    return ""


def install_and_start_service(service_exe_path: str = "") -> Tuple[bool, str]:
    """
    Registers and starts AppNetBlockerSvc via Win32 SCM API (must be Admin).
    Zero sc.exe/powershell subprocesses.
    """
    if not HAS_WIN32_IPC:
        return False, "pywin32 service APIs unavailable."
    if not elevation.is_admin():
        return False, "Administrator privileges required to install background service."

    bin_path = service_exe_path or find_service_binary()
    if not bin_path or not os.path.exists(bin_path):
        return False, "AppNetBlockerService.exe binary was not found."

    # Never register a transient PyInstaller _MEIPASS Temp path as a Windows Service binary
    norm_bin = os.path.normcase(os.path.abspath(bin_path))
    temp_dir = os.path.normcase(os.path.abspath(os.environ.get("TEMP", "")))
    meipass = os.path.normcase(os.path.abspath(getattr(sys, "_MEIPASS", "") or "")) if getattr(sys, "_MEIPASS", "") else ""
    if (temp_dir and norm_bin.startswith(temp_dir)) or (meipass and norm_bin.startswith(meipass)):
        import shutil
        persist_dir = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "AppNetBlocker")
        os.makedirs(persist_dir, exist_ok=True)
        persist_bin = os.path.join(persist_dir, "AppNetBlockerService.exe")
        try:
            # Stop running service before overwriting if present
            if is_service_installed():
                stop_and_remove_service()
            shutil.copy2(bin_path, persist_bin)
            bin_path = persist_bin
        except Exception:
            pass

    quoted_bin = f'"{os.path.abspath(bin_path)}"'
    try:
        scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_ALL_ACCESS)
        try:
            svc_handle = None
            try:
                svc_handle = win32service.OpenService(scm, SERVICE_NAME, win32service.SERVICE_ALL_ACCESS)
                # Update binary path & start type in case it moved
                win32service.ChangeServiceConfig(
                    svc_handle,
                    win32service.SERVICE_NO_CHANGE,
                    win32service.SERVICE_AUTO_START,
                    win32service.SERVICE_NO_CHANGE,
                    quoted_bin,
                    None,
                    0,
                    None,
                    None,
                    None,
                    SERVICE_DISPLAY_NAME,
                )
            except Exception:
                svc_handle = win32service.CreateService(
                    scm,
                    SERVICE_NAME,
                    SERVICE_DISPLAY_NAME,
                    win32service.SERVICE_ALL_ACCESS,
                    win32service.SERVICE_WIN32_OWN_PROCESS,
                    win32service.SERVICE_AUTO_START,
                    win32service.SERVICE_ERROR_NORMAL,
                    quoted_bin,
                    None,
                    0,
                    None,
                    None,
                    None,
                )

            try:
                win32service.ChangeServiceConfig2(svc_handle, win32service.SERVICE_CONFIG_DESCRIPTION, SERVICE_DESC)
            except Exception:
                pass

            status = win32service.QueryServiceStatus(svc_handle)[1]
            if status != win32service.SERVICE_RUNNING:
                win32service.StartService(svc_handle, None)

            win32service.CloseServiceHandle(svc_handle)
        finally:
            win32service.CloseServiceHandle(scm)

        # Wait briefly for pipe readiness
        for _ in range(25):
            if is_service_available():
                return True, "Permanent firewall service installed and running."
            ctypes.windll.kernel32.Sleep(120)

        return True, "Service installed. Waiting for pipe initialization."
    except Exception as e:
        return False, f"Failed to install service: {e}"


def stop_and_remove_service() -> Tuple[bool, str]:
    """Stops and deletes AppNetBlockerSvc cleanly via Win32 SCM API (must be Admin)."""
    if not HAS_WIN32_IPC:
        return False, "pywin32 service APIs unavailable."
    if not elevation.is_admin():
        return False, "Administrator privileges required to remove background service."

    try:
        scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_ALL_ACCESS)
        try:
            try:
                svc = win32service.OpenService(scm, SERVICE_NAME, win32service.SERVICE_ALL_ACCESS)
            except Exception:
                return True, "Service already removed."

            try:
                status = win32service.QueryServiceStatus(svc)[1]
                if status != win32service.SERVICE_STOPPED:
                    win32service.ControlService(svc, win32service.SERVICE_CONTROL_STOP)
                    for _ in range(25):
                        if win32service.QueryServiceStatus(svc)[1] == win32service.SERVICE_STOPPED:
                            break
                        ctypes.windll.kernel32.Sleep(120)
                win32service.DeleteService(svc)
            finally:
                win32service.CloseServiceHandle(svc)
        finally:
            win32service.CloseServiceHandle(scm)

        return True, "Permanent service removed."
    except Exception as e:
        return False, f"Failed to remove service: {e}"
