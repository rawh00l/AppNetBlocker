"""
AppNetBlocker - One-Click Build Script
Compiles the application into a standalone Windows .exe using PyInstaller.
"""

import os
import sys
import shutil
import subprocess

def run():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("===================================================")
    print("      AppNetBlocker Standalone Executable Builder   ")
    print("===================================================\n")

    # 1. Verify requirements
    print("[1/4] Checking dependencies...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=False)

    # 2. Clean previous artifacts
    print("\n[2/4] Cleaning previous builds...")
    for folder in ["build", "dist"]:
        p = os.path.join(base_dir, folder)
        if os.path.exists(p):
            shutil.rmtree(p, ignore_errors=True)

    spec_file = os.path.join(base_dir, "AppNetBlocker.spec")
    if os.path.exists(spec_file):
        os.remove(spec_file)

    # 3. PyInstaller Arguments
    print("\n[3/4] Compiling standalone .exe with PyInstaller...")
    icon_path = os.path.join(base_dir, "app.ico")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name=AppNetBlocker",
        "--onefile",
        "--windowed",
        "--uac-admin",
        f"--icon={icon_path}",
        f"--add-data={icon_path};.",
        "--hidden-import=PyQt6",
        "--hidden-import=PyQt6.QtCore",
        "--hidden-import=PyQt6.QtGui",
        "--hidden-import=PyQt6.QtWidgets",
        "--hidden-import=win32com",
        "--hidden-import=win32com.client",
        "--clean",
        os.path.join(base_dir, "main.py")
    ]

    ret = subprocess.run(cmd)
    if ret.returncode != 0:
        print("\n[ERROR] PyInstaller compilation failed with code:", ret.returncode)
        sys.exit(ret.returncode)

    # 4. Check output
    exe_output = os.path.join(base_dir, "dist", "AppNetBlocker.exe")
    if os.path.exists(exe_output):
        size_mb = os.path.getsize(exe_output) / (1024 * 1024)
        print("\n===================================================")
        print("[SUCCESS] AppNetBlocker.exe created successfully!")
        print(f"Path: {exe_output}")
        print(f"Size: {size_mb:.2f} MB")
        print("===================================================\n")

        # Also copy to root directory
        root_exe = os.path.join(base_dir, "AppNetBlocker.exe")
        try:
            shutil.copy2(exe_output, root_exe)
            print(f"Copied to root: {root_exe}")
        except Exception:
            pass

        # Also update Desktop copy if present
        desktop_exe = os.path.expandvars(r"%USERPROFILE%\Desktop\AppNetBlocker.exe")
        try:
            shutil.copy2(exe_output, desktop_exe)
            print(f"Copied to Desktop: {desktop_exe}")
        except Exception:
            pass
    else:
        sys.exit(1)

if __name__ == "__main__":
    run()
