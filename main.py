"""
AppNetBlocker - Instant Per-App Internet Access Controller (v2.0.0)
Entry point handling elevation, UI initialization, version metadata, and DPI configuration.
"""

import sys
import os
import ctypes

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtCore import Qt

import elevation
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


def main():
    # 1. Seamless UAC Elevation:
    if "--no-elevate" not in sys.argv:
        if not elevation.is_admin():
            elevation.elevate_and_relaunch()

    # 2. Windows Taskbar integration
    configure_windows_app_id()

    # 3. High DPI and Font Rendering
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("rawh00l")

    # Set crisp modern typography
    font = QFont("Segoe UI Variable Text")
    if not font.exactMatch():
        font = QFont("Segoe UI")
    font.setPointSize(10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    # 4. Set Application Icon
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    icon_path = os.path.join(base_dir, "app.ico")
    if not os.path.exists(icon_path):
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # 5. Launch Main Window
    window = MainWindow()
    if os.path.exists(icon_path):
        window.setWindowIcon(QIcon(icon_path))
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
