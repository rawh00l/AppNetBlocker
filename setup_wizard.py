"""
AppNetBlocker - Professional Windows Setup Wizard (AppNetBlocker-Setup.exe)
Ultra-minimal iOS/macOS dark-mode installer that:
 - Lets user choose Permanent Background Service (Zero UAC prompts) vs Temporary Access
 - Installs AppNetBlocker to C:\\Program Files\\AppNetBlocker
 - Registers cleanly in Windows Settings > Apps > Installed Apps (with Uninstall support)
 - Creates Start Menu & Desktop shortcuts and launches AppNetBlocker cleanly unelevated
"""

import os
import sys
import ctypes

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QProgressBar,
    QMessageBox,
)
from PyQt6.QtGui import QFont, QIcon

from app_info_meta import APP_NAME, APP_VERSION
import elevation
import installer_utils


def _resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, rel)
    if os.path.exists(p):
        return p
    alt = os.path.join(os.path.dirname(os.path.abspath(__file__)), rel)
    return alt


class InstallWorker(QThread):
    finished_install = pyqtSignal(bool, str)

    def __init__(self, desktop_shortcut: bool, permanent_service: bool):
        super().__init__()
        self.desktop_shortcut = desktop_shortcut
        self.permanent_service = permanent_service

    def run(self):
        src_app = _resource_path("AppNetBlocker.exe")
        if not os.path.exists(src_app):
            src_app = _resource_path(os.path.join("dist", "AppNetBlocker.exe"))
        src_svc = _resource_path("AppNetBlockerService.exe")
        src_ico = _resource_path("app.ico")

        ok, msg = installer_utils.perform_install(
            src_app_exe=src_app,
            src_service_exe=src_svc,
            src_icon=src_ico,
            install_dir=installer_utils.DEFAULT_INSTALL_DIR,
            create_desktop_shortcut=self.desktop_shortcut,
            install_permanent_service=self.permanent_service,
        )
        self.finished_install.emit(ok, msg)


class SetupWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} Setup")
        self.setFixedSize(468, 496)
        self.worker = None

        if sys.platform == "win32":
            try:
                hwnd = int(self.winId())
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 20, ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int(1))
                )
            except Exception:
                pass

        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #121214;
                color: #FFFFFF;
                font-family: "Segoe UI Variable Text", "Segoe UI", sans-serif;
            }
            QFrame#Card {
                background-color: #1A1A1E;
                border: 1px solid #26262D;
                border-radius: 12px;
            }
            QRadioButton {
                color: #FFFFFF;
                font-size: 13px;
                font-weight: 600;
                spacing: 8px;
                background: transparent;
            }
            QCheckBox {
                color: #D1D1D6;
                font-size: 12px;
                background: transparent;
            }
            QProgressBar {
                background-color: #26262D;
                border: none;
                border-radius: 4px;
            }
            QProgressBar::chunk {
                background-color: #0A84FF;
                border-radius: 4px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        # Header
        lbl_title = QLabel(f"Install {APP_NAME} v{APP_VERSION}", self)
        lbl_title.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        layout.addWidget(lbl_title)

        lbl_sub = QLabel(
            "Ultra-minimal per-app Windows Defender Firewall & DNS controller.\n"
            f"Destination: {installer_utils.DEFAULT_INSTALL_DIR}",
            self,
        )
        lbl_sub.setStyleSheet("font-size: 12px; color: #8E8E93;")
        lbl_sub.setWordWrap(True)
        layout.addWidget(lbl_sub)

        # Permission Mode Card
        lbl_mode = QLabel("CHOOSE FIREWALL ACCESS MODE", self)
        lbl_mode.setStyleSheet("font-size: 10.5px; font-weight: 700; color: #8E8E93; letter-spacing: 0.7px;")
        layout.addWidget(lbl_mode)

        mode_card = QFrame(self)
        mode_card.setObjectName("Card")
        mc_layout = QVBoxLayout(mode_card)
        mc_layout.setContentsMargins(14, 14, 14, 14)
        mc_layout.setSpacing(12)

        self.mode_group = QButtonGroup(self)

        self.rb_perm = QRadioButton("Permanent Access — Background Service (Recommended)", mode_card)
        self.rb_perm.setChecked(True)
        lbl_perm_desc = QLabel(
            "Installs a tiny native Windows Service (AppNetBlockerSvc). Launches with zero UAC prompts and zero PowerShell popups.",
            mode_card,
        )
        lbl_perm_desc.setWordWrap(True)
        lbl_perm_desc.setStyleSheet("font-size: 11.5px; color: #8E8E93; padding-left: 24px; background: transparent;")

        self.rb_temp = QRadioButton("Temporary Access — Session Only", mode_card)
        lbl_temp_desc = QLabel(
            "No background service installed. Requests temporary UAC elevation only during sessions when you edit firewall rules.",
            mode_card,
        )
        lbl_temp_desc.setWordWrap(True)
        lbl_temp_desc.setStyleSheet("font-size: 11.5px; color: #8E8E93; padding-left: 24px; background: transparent;")

        self.mode_group.addButton(self.rb_perm)
        self.mode_group.addButton(self.rb_temp)

        mc_layout.addWidget(self.rb_perm)
        mc_layout.addWidget(lbl_perm_desc)
        mc_layout.addWidget(self.rb_temp)
        mc_layout.addWidget(lbl_temp_desc)
        layout.addWidget(mode_card)

        self.chk_desktop = QCheckBox("Create Desktop shortcut (AppNetBlocker)", self)
        self.chk_desktop.setChecked(True)
        layout.addWidget(self.chk_desktop)

        self.progress = QProgressBar(self)
        self.progress.setFixedHeight(6)
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)

        self.lbl_status = QLabel("Ready to install. Includes Start Menu & Windows Installed Apps entry.", self)
        self.lbl_status.setStyleSheet("font-size: 11.5px; color: #8E8E93;")
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_cancel = QPushButton("Cancel", self)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #1A1A1E;
                color: #D1D1D6;
                border: 1px solid #2E2E36;
                border-radius: 9px;
                padding: 9px 18px;
                font-size: 12.5px;
                font-weight: 600;
            }
        """)
        self.btn_cancel.clicked.connect(self.close)
        btn_row.addWidget(self.btn_cancel)

        self.btn_install = QPushButton("Install", self)
        self.btn_install.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_install.setStyleSheet("""
            QPushButton {
                background-color: #0A84FF;
                color: #FFFFFF;
                border: none;
                border-radius: 9px;
                padding: 9px 24px;
                font-size: 13px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #2693FF;
            }
            QPushButton:disabled {
                background-color: #2E2E36;
                color: #8E8E93;
            }
        """)
        self.btn_install.clicked.connect(self._on_install_clicked)
        btn_row.addWidget(self.btn_install)
        layout.addLayout(btn_row)

    def _on_install_clicked(self):
        self.btn_install.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.progress.show()
        self.lbl_status.setText("Installing files, registering Windows app & configuring access...")

        self.worker = InstallWorker(
            desktop_shortcut=self.chk_desktop.isChecked(),
            permanent_service=self.rb_perm.isChecked(),
        )
        self.worker.finished_install.connect(self._on_install_finished)
        self.worker.start()

    def _on_install_finished(self, ok: bool, msg: str):
        self.progress.hide()
        if ok:
            self.lbl_status.setText("Installation complete! Launching AppNetBlocker...")
            dest_exe = os.path.join(installer_utils.DEFAULT_INSTALL_DIR, "AppNetBlocker.exe")
            installer_utils.launch_unelevated(dest_exe)
            QApplication.quit()
        else:
            self.btn_install.setEnabled(True)
            self.btn_cancel.setEnabled(True)
            self.lbl_status.setText(msg)
            QMessageBox.critical(self, "Installation Error", msg)


def main():
    if not elevation.is_admin():
        elevation.elevate_and_relaunch("")
        return

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(f"{APP_NAME} Setup")
    font = QFont("Segoe UI Variable Text")
    if not font.exactMatch():
        font = QFont("Segoe UI")
    app.setFont(font)

    ico = _resource_path("app.ico")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))

    win = SetupWindow()
    if os.path.exists(ico):
        win.setWindowIcon(QIcon(ico))
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
