"""
AppNetBlocker - Instant Per-App Internet Access Controller (v3.0.0)
Entry point handling service/installer CLI actions, optional temporary elevation,
DPI configuration, and GUI initialization without forced UAC on every launch.
"""

import sys
import os
import ctypes

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtCore import Qt

import elevation
import service_client
import installer_utils
from app_info_meta import APP_NAME, APP_VERSION
from ui import MainWindow


def configure_windows_app_id():
    """Sets Windows AppUserModelId for clean taskbar grouping and native behavior."""
    if sys.platform == "win32":
        try:
            myappid = f"rawh00l.appnetblocker.firewall.v{APP_VERSION}"
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except Exception:
            pass


def _resolve_resource(filename: str) -> str:
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), filename))
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, filename))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), filename))
    for c in candidates:
        if os.path.exists(c):
            return c
    return ""


def _create_app() -> QApplication:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("rawh00l")

    font = QFont("Segoe UI Variable Text")
    if not font.exactMatch():
        font = QFont("Segoe UI")
    font.setPointSize(10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    icon_path = _resolve_resource("app.ico")
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))
    return app


def _handle_privileged_cli() -> int | None:
    """
    Executes elevated one-shot setup/maintenance flags cleanly and exits without
    opening the main window. Returns exit code or None to launch GUI normally.
    """
    args = sys.argv[1:]

    if "--install-service" in args:
        if not elevation.is_admin():
            return 0 if elevation.run_elevated_action("--install-service", wait=True) else 1
        ok, msg = service_client.install_and_start_service()
        if "--silent" not in args and not ok:
            app = _create_app()
            QMessageBox.warning(None, f"{APP_NAME} Service", msg)
        return 0 if ok else 1

    if "--remove-service" in args:
        if not elevation.is_admin():
            return 0 if elevation.run_elevated_action("--remove-service", wait=True) else 1
        ok, msg = service_client.stop_and_remove_service()
        if "--silent" not in args and not ok:
            app = _create_app()
            QMessageBox.warning(None, f"{APP_NAME} Service", msg)
        return 0 if ok else 1

    if "--finalize-install" in args:
        if not elevation.is_admin():
            return 1
        app_exe = sys.executable if getattr(sys, "frozen", False) else ""
        svc_exe = service_client.find_service_binary() or _resolve_resource("AppNetBlockerService.exe")
        ico = _resolve_resource("app.ico")
        perm = "--temp" not in args
        desk = "--no-desktop" not in args
        ok, _ = installer_utils.perform_install(
            src_app_exe=app_exe,
            src_service_exe=svc_exe,
            src_icon=ico,
            create_desktop_shortcut=desk,
            install_permanent_service=perm,
        )
        return 0 if ok else 1

    if "--install-app-perm" in args:
        if not elevation.is_admin():
            return 0 if elevation.run_elevated_action("--install-app-perm", wait=True) else 1
        app_exe = sys.executable if getattr(sys, "frozen", False) else ""
        svc_exe = service_client.find_service_binary() or _resolve_resource("AppNetBlockerService.exe")
        ico = _resolve_resource("app.ico")
        ok, msg = installer_utils.perform_install(
            src_app_exe=app_exe,
            src_service_exe=svc_exe,
            src_icon=ico,
            create_desktop_shortcut=True,
            install_permanent_service=True,
        )
        if "--silent" not in args:
            app = _create_app()
            if ok:
                QMessageBox.information(None, f"{APP_NAME} Setup", msg)
            else:
                QMessageBox.warning(None, f"{APP_NAME} Setup", msg)
        return 0 if ok else 1

    if "--uninstall" in args:
        if not elevation.is_admin():
            return 0 if elevation.run_elevated_action("--uninstall", wait=True) else 1
        silent = "--silent" in args
        app = _create_app()
        if not silent:
            reply = QMessageBox.question(
                None,
                f"Uninstall {APP_NAME}",
                (
                    f"Remove {APP_NAME}, stop its background service, remove firewall rules, "
                    "and delete shortcuts from this PC?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return 0
        ok, msg = installer_utils.perform_uninstall(restore_rules=True)
        if not silent:
            if ok:
                QMessageBox.information(None, f"Uninstall {APP_NAME}", msg)
            else:
                QMessageBox.warning(None, f"Uninstall {APP_NAME}", msg)
        return 0 if ok else 1

    return None


def main():
    cli_code = _handle_privileged_cli()
    if cli_code is not None:
        sys.exit(cli_code)

    # Elevate ONLY when explicitly requested for temporary session mode
    if "--temporary-admin" in sys.argv and not elevation.is_admin():
        if not service_client.is_service_available():
            elevation.elevate_and_relaunch("--temporary-admin")

    configure_windows_app_id()
    app = _create_app()

    window = MainWindow()
    icon_path = _resolve_resource("app.ico")
    if icon_path:
        window.setWindowIcon(QIcon(icon_path))
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
