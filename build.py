"""
AppNetBlocker - Complete Windows Build Pipeline
Builds:
  1. AppNetBlockerService.exe (Native .NET 4.x Windows Service via csc.exe)
  2. dist/AppNetBlocker.exe (Standard non-UAC desktop app + portable edition)
  3. dist/AppNetBlocker-Portable-v{APP_VERSION}.exe
  4. dist/AppNetBlocker-Setup-v{APP_VERSION}.exe (Installer registering Program Files, Service & Installed Apps)
"""

import os
import sys
import shutil
import subprocess

from app_info_meta import APP_VERSION


def _find_csc() -> str:
    candidates = [
        r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
        r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    found = shutil.which("csc.exe")
    return found or ""


def compile_service(base_dir: str) -> str:
    print("\n[1/4] Compiling native Windows Background Service (AppNetBlockerService.exe)...")
    csc = _find_csc()
    if not csc:
        print("[ERROR] C# compiler (csc.exe) from .NET Framework 4.x not found.")
        sys.exit(1)

    cs_src = os.path.join(base_dir, "service", "AppNetBlockerService.cs")
    svc_out = os.path.join(base_dir, "AppNetBlockerService.exe")
    cmd = [
        csc,
        "/nologo",
        "/optimize+",
        "/platform:anycpu",
        "/target:winexe",
        f"/out:{svc_out}",
        "/r:System.dll",
        "/r:System.Core.dll",
        "/r:System.ServiceProcess.dll",
        "/r:System.Management.dll",
        cs_src,
    ]
    ret = subprocess.run(cmd)
    if ret.returncode != 0 or not os.path.exists(svc_out):
        print(f"[ERROR] Service compilation failed with code {ret.returncode}")
        sys.exit(ret.returncode or 1)
    print(f"Service compiled: {svc_out} ({os.path.getsize(svc_out) // 1024} KB)")
    return svc_out


def compile_app(base_dir: str, svc_exe: str, icon_path: str) -> str:
    print("\n[2/4] Compiling AppNetBlocker.exe (Non-UAC / Service-Ready GUI)...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name=AppNetBlocker",
        "--onefile",
        "--windowed",
        f"--icon={icon_path}",
        f"--add-data={icon_path};.",
        f"--add-data={svc_exe};.",
        "--hidden-import=PyQt6",
        "--hidden-import=PyQt6.QtCore",
        "--hidden-import=PyQt6.QtGui",
        "--hidden-import=PyQt6.QtWidgets",
        "--hidden-import=win32com",
        "--hidden-import=win32com.client",
        "--hidden-import=win32pipe",
        "--hidden-import=win32file",
        "--hidden-import=win32service",
        "--hidden-import=win32serviceutil",
        "--clean",
        os.path.join(base_dir, "main.py"),
    ]
    ret = subprocess.run(cmd)
    app_exe = os.path.join(base_dir, "dist", "AppNetBlocker.exe")
    if ret.returncode != 0 or not os.path.exists(app_exe):
        print(f"[ERROR] AppNetBlocker compilation failed with code {ret.returncode}")
        sys.exit(ret.returncode or 1)

    portable_exe = os.path.join(base_dir, "dist", f"AppNetBlocker-Portable-v{APP_VERSION}.exe")
    shutil.copy2(app_exe, portable_exe)
    print(f"Portable binary ready: {portable_exe} ({os.path.getsize(portable_exe) / (1024 * 1024):.2f} MB)")
    return app_exe


def compile_setup(base_dir: str, app_exe: str, svc_exe: str, icon_path: str) -> str:
    setup_name = f"AppNetBlocker-Setup-v{APP_VERSION}"
    print(f"\n[3/4] Compiling Windows Setup Installer ({setup_name}.exe)...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        f"--name={setup_name}",
        "--onefile",
        "--windowed",
        "--uac-admin",
        f"--icon={icon_path}",
        f"--add-data={icon_path};.",
        f"--add-data={svc_exe};.",
        f"--add-data={app_exe};.",
        "--hidden-import=PyQt6",
        "--hidden-import=PyQt6.QtCore",
        "--hidden-import=PyQt6.QtGui",
        "--hidden-import=PyQt6.QtWidgets",
        "--hidden-import=win32com",
        "--hidden-import=win32com.client",
        "--hidden-import=win32pipe",
        "--hidden-import=win32file",
        "--hidden-import=win32service",
        "--clean",
        os.path.join(base_dir, "setup_wizard.py"),
    ]
    ret = subprocess.run(cmd)
    setup_exe = os.path.join(base_dir, "dist", f"{setup_name}.exe")
    if ret.returncode != 0 or not os.path.exists(setup_exe):
        print(f"[ERROR] Setup compilation failed with code {ret.returncode}")
        sys.exit(ret.returncode or 1)

    print(f"Setup installer ready: {setup_exe} ({os.path.getsize(setup_exe) / (1024 * 1024):.2f} MB)")
    return setup_exe


def run():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("===================================================")
    print(f"    AppNetBlocker v{APP_VERSION} Windows Build Suite")
    print("===================================================\n")

    if "--skip-pip" not in sys.argv:
        print("[0/4] Verifying dependencies...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=False)

    for folder in ["build", "dist"]:
        p = os.path.join(base_dir, folder)
        if os.path.exists(p):
            shutil.rmtree(p, ignore_errors=True)

    for fname in os.listdir(base_dir):
        if fname.endswith(".spec"):
            os.remove(os.path.join(base_dir, fname))

    icon_path = os.path.join(base_dir, "app.ico")
    svc_exe = compile_service(base_dir)
    app_exe = compile_app(base_dir, svc_exe, icon_path)
    setup_exe = compile_setup(base_dir, app_exe, svc_exe, icon_path)

    print("\n[4/4] Cleaning temporary spec files...")
    for fname in os.listdir(base_dir):
        if fname.endswith(".spec"):
            os.remove(os.path.join(base_dir, fname))

    print("\n===================================================")
    print("[SUCCESS] All Windows v" + APP_VERSION + " deliverables built!")
    print(f"  1. Installer : {setup_exe}")
    print(f"  2. Portable  : {os.path.join(base_dir, 'dist', f'AppNetBlocker-Portable-v{APP_VERSION}.exe')}")
    print(f"  3. Service   : {svc_exe}")
    print("===================================================\n")


if __name__ == "__main__":
    run()
