"""
AppNetBlocker - Complete Size-Optimized Windows Build Pipeline
Builds:
  1. AppNetBlockerService.exe (~21 KB native .NET 4.x Windows Service)
  2. dist/AppNetBlocker.exe & dist/AppNetBlocker-Portable-v{APP_VERSION}.exe (stripped of unused Qt/MFC bloat)
  3. dist/AppNetBlocker-Setup-v{APP_VERSION}.exe (~22-25 MB native C# Setup Wrapper with embedded payload)
  4. dist/SHA256SUMS.txt
"""

import os
import sys
import shutil
import hashlib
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
    return shutil.which("csc.exe") or ""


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
    print("\n[2/4] Compiling size-optimized AppNetBlocker.exe (Non-UAC GUI)...")

    spec_content = f'''# -*- mode: python ; coding: utf-8 -*-
import os

base_dir = {repr(base_dir)}
icon_path = {repr(icon_path)}
svc_exe = {repr(svc_exe)}

excludes = [
    'tkinter', 'unittest', 'pydoc', 'doctest', 'pdb', 'sqlite3',
    'xmlrpc', 'ftplib', 'imaplib', 'poplib', 'smtplib', 'telnetlib',
    'Pythonwin', 'win32ui', 'win32uiole',
    'PyQt6.QtNetwork', 'PyQt6.QtSvg', 'PyQt6.QtSvgWidgets',
    'PyQt6.QtQml', 'PyQt6.QtQuick', 'PyQt6.QtQuickWidgets',
    'PyQt6.QtPdf', 'PyQt6.QtPdfWidgets', 'PyQt6.QtOpenGL',
    'PyQt6.QtOpenGLWidgets', 'PyQt6.QtPrintSupport',
    'PyQt6.QtSql', 'PyQt6.QtTest', 'PyQt6.QtXml', 'PyQt6.QtDBus',
]

a = Analysis(
    [os.path.join(base_dir, 'main.py')],
    pathex=[base_dir],
    binaries=[],
    datas=[
        (icon_path, '.'),
        (svc_exe, '.'),
    ],
    hiddenimports=[
        'PyQt6', 'PyQt6.QtCore', 'PyQt6.QtGui', 'PyQt6.QtWidgets',
        'win32com', 'win32com.client', 'win32pipe', 'win32file',
        'win32service', 'win32serviceutil',
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

# Strip unused multi-MB Qt/MFC/translation binaries cleanly
DROP_PREFIXES = (
    'opengl32sw.dll',
    'qt6pdf',
    'qt6network',
    'qt6svg',
    'qt6qml',
    'qt6quick',
    'qt6virtualkeyboard',
    'qt6opengl',
    'mfc140u.dll',
    'mfcm140u.dll',
    'win32ui',
    'qwebp.dll',
    'qtiff.dll',
    'qgif.dll',
    'qicns.dll',
    'qtga.dll',
    'qwbmp.dll',
    'qsvg.dll',
    'qpdf.dll',
)

def keep_entry(entry):
    name = entry[0].replace('\\\\', '/').lower()
    base = name.rsplit('/', 1)[-1]
    if base.startswith(DROP_PREFIXES):
        return False
    if '/translations/' in name or name.endswith('.qm'):
        return False
    return True

a.binaries = [b for b in a.binaries if keep_entry(b)]
a.datas = [d for d in a.datas if keep_entry(d)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AppNetBlocker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon=icon_path,
)
'''
    spec_path = os.path.join(base_dir, "AppNetBlocker.spec")
    with open(spec_path, "w", encoding="utf-8") as f:
        f.write(spec_content)

    ret = subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", spec_path])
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
    print(f"\n[3/4] Compiling lightweight native Windows Setup Installer ({setup_name}.exe)...")
    csc = _find_csc()
    setup_cs = os.path.join(base_dir, "setup", "SetupWizard.cs")
    manifest = os.path.join(base_dir, "setup", "setup.manifest")
    with open(manifest, "w", encoding="utf-8") as mf:
        mf.write("""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level="requireAdministrator" uiAccess="false"/>
      </requestedPrivileges>
    </security>
  </trustInfo>
</assembly>
""")

    setup_out = os.path.join(base_dir, "dist", f"{setup_name}.exe")
    cmd = [
        csc,
        "/nologo",
        "/optimize+",
        "/platform:anycpu",
        "/target:winexe",
        f"/win32icon:{icon_path}",
        f"/win32manifest:{manifest}",
        f"/out:{setup_out}",
        f"/resource:{app_exe},AppNetBlocker.exe",
        f"/resource:{svc_exe},AppNetBlockerService.exe",
        f"/resource:{icon_path},app.ico",
        "/r:System.dll",
        "/r:System.Drawing.dll",
        "/r:System.Windows.Forms.dll",
        "/r:System.ServiceProcess.dll",
        setup_cs,
    ]
    ret = subprocess.run(cmd)
    if os.path.exists(manifest):
        os.remove(manifest)
    if ret.returncode != 0 or not os.path.exists(setup_out):
        print(f"[ERROR] Native setup compilation failed with code {ret.returncode}")
        sys.exit(ret.returncode or 1)

    print(f"Setup installer ready: {setup_out} ({os.path.getsize(setup_out) / (1024 * 1024):.2f} MB)")
    return setup_out


def write_checksums(dist_dir: str):
    lines = []
    for fname in sorted(os.listdir(dist_dir)):
        if fname.endswith((".exe", ".apk")):
            fpath = os.path.join(dist_dir, fname)
            h = hashlib.sha256()
            with open(fpath, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            lines.append(f"{h.hexdigest()}  {fname}")
    sums_path = os.path.join(dist_dir, "SHA256SUMS.txt")
    with open(sums_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"SHA256 checksums written: {sums_path}")


def run():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("===================================================")
    print(f"   AppNetBlocker v{APP_VERSION} Size-Optimized Build Suite")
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
    write_checksums(os.path.join(base_dir, "dist"))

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
