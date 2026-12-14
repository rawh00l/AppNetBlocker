"""
AppNetBlocker - User Interface (v2.0.0)
Ultra-minimal iOS / macOS System Settings style built with PyQt6.
Features:
 - Smooth animated pill switches & custom vector header icons (zero emojis)
 - Live multi-theme engine (Obsidian, AMOLED, Midnight, Light)
 - GitHub Releases auto-update checker & direct installer/binary downloader
 - System Tray support, right-click app inspector, and 1-click Restore All safety reset
 - Built-in About, Terms of Service, and Privacy Policy viewer
 - Asynchronous background QThread workers for 60 FPS stutter-free operation
"""

import os
import sys
import json
import ctypes
import subprocess
from typing import List, Optional, Dict

from PyQt6.QtCore import (
    Qt,
    QThread,
    pyqtSignal,
    pyqtProperty,
    QPropertyAnimation,
    QEasingCurve,
    QRectF,
    QTimer,
    QUrl,
)
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QFrame,
    QFileDialog,
    QStackedWidget,
    QDialog,
    QPlainTextEdit,
    QProgressBar,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
    QSizePolicy,
    QCheckBox,
)
from PyQt6.QtGui import (
    QIcon,
    QPainter,
    QColor,
    QPen,
    QBrush,
    QDesktopServices,
    QAction,
    QFontMetrics,
    QShortcut,
    QKeySequence,
)

import firewall
import scanner
import network_monitor
from scanner import AppInfo
import elevation
import service_client
import installer_utils
import settings_manager
import themes
from themes import ThemePalette
import updater
from updater import UpdateInfo
import legal_content
from app_info_meta import (
    APP_NAME,
    APP_VERSION,
    GITHUB_REPO_URL,
    GITHUB_RELEASES_URL,
    GITHUB_DOWNLOADS_URL,
    WHATS_NEW_TEXT,
)


# ==============================================================================
# Windows Titlebar Theme Integration
# ==============================================================================
def set_windows_titlebar_theme(window: QWidget, is_dark: bool):
    """Configures Windows 10/11 immersive dark/light mode on the native window frame."""
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            value = ctypes.c_int(1 if is_dark else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                DWMWA_USE_IMMERSIVE_DARK_MODE,
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
        except Exception:
            pass


# ==============================================================================
# Asynchronous Background Workers
# ==============================================================================
class ScanWorker(QThread):
    """Background worker that discovers installed apps and synchronizes firewall rules."""
    scan_complete = pyqtSignal(list, dict)
    scan_failed = pyqtSignal(str)

    def run(self):
        try:
            fw_state = firewall.sync_firewall_state()
            apps = scanner.discover_installed_apps(sync_firewall_data=fw_state)
            self.scan_complete.emit(apps, fw_state)
        except Exception as e:
            self.scan_failed.emit(str(e))


class ToggleWorker(QThread):
    """Background worker that executes firewall/hosts modifications."""
    toggle_finished = pyqtSignal(str, bool, bool, str)

    def __init__(self, app_info: AppInfo, target_block: bool):
        super().__init__()
        self.app_info = app_info
        self.target_block = target_block
        self.app_id = app_info.id

    def run(self):
        try:
            fn = firewall.block_app if self.target_block else firewall.unblock_app
            success, msg = fn(
                exe_path=self.app_info.exe_path,
                package_family=self.app_info.package_family,
                app_name=self.app_info.name,
                domains=getattr(self.app_info, "domains", []),
                companion_exes=getattr(self.app_info, "companion_exes", []),
                pwa_app_id=getattr(self.app_info, "pwa_app_id", ""),
            )
            self.toggle_finished.emit(self.app_id, self.target_block, success, msg)
        except Exception as e:
            self.toggle_finished.emit(self.app_id, self.target_block, False, str(e))


class RestoreAllWorker(QThread):
    """Background worker that clears all managed rules and hosts entries."""
    finished_restore = pyqtSignal(bool, str)

    def run(self):
        ok, msg = firewall.unblock_all_managed()
        self.finished_restore.emit(ok, msg)


class UpdateCheckWorker(QThread):
    """Background worker that checks GitHub Releases for newer versions."""
    check_complete = pyqtSignal(object)  # UpdateInfo

    def run(self):
        info = updater.check_for_updates(APP_VERSION)
        self.check_complete.emit(info)


class UpdateDownloadWorker(QThread):
    """Background worker that downloads the latest Windows executable."""
    progress = pyqtSignal(int)
    download_complete = pyqtSignal(bool, str)

    def __init__(self, url: str, dest_path: str):
        super().__init__()
        self.url = url
        self.dest_path = dest_path

    def run(self):
        ok, res = updater.download_release_asset(
            self.url,
            self.dest_path,
            progress_cb=lambda pct: self.progress.emit(pct),
        )
        self.download_complete.emit(ok, res)


# ==============================================================================
# Custom Vector Header Icon Button (Zero Emojis)
# ==============================================================================
class VectorIconButton(QPushButton):
    """Crisp custom-painted 28x28 circular icon button supporting 'plus', 'refresh', 'settings', 'back'."""

    def __init__(self, icon_kind: str, palette: ThemePalette, parent=None):
        super().__init__("", parent)
        self.icon_kind = icon_kind
        self.palette = palette
        self._hovered = False
        self.setFixedSize(28, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_palette(self, palette: ThemePalette):
        self.palette = palette
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg = QColor(self.palette.bg_surface_hover if self._hovered else self.palette.bg_surface)
        border = QColor(self.palette.border_hover if self._hovered else "transparent")
        fg = QColor(self.palette.text_primary if self.isEnabled() else self.palette.text_muted)

        p.setPen(QPen(border, 1) if self._hovered else Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14)

        pen = QPen(fg, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        cx = self.width() / 2.0
        cy = self.height() / 2.0

        if self.icon_kind == "plus":
            p.drawLine(int(cx - 4.5), int(cy), int(cx + 4.5), int(cy))
            p.drawLine(int(cx), int(cy - 4.5), int(cx), int(cy + 4.5))
        elif self.icon_kind == "refresh":
            rect = QRectF(cx - 5.2, cy - 5.2, 10.4, 10.4)
            p.drawArc(rect, 35 * 16, 275 * 16)
            # Arrowhead at top-right
            p.drawLine(int(cx + 3.5), int(cy - 5.2), int(cx + 5.2), int(cy - 2.0))
            p.drawLine(int(cx + 5.2), int(cy - 2.0), int(cx + 1.8), int(cy - 2.2))
        elif self.icon_kind == "settings":
            # Minimalist sliders / gear representation (3 horizontal slider lines)
            for idx, offset_y in enumerate([-3.8, 0.0, 3.8]):
                y = cy + offset_y
                p.drawLine(int(cx - 5), int(y), int(cx + 5), int(y))
                knob_x = cx + (2.2 if idx != 1 else -2.2)
                p.setBrush(QBrush(bg))
                p.drawEllipse(QRectF(knob_x - 1.6, y - 1.6, 3.2, 3.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
        elif self.icon_kind == "back":
            p.drawLine(int(cx + 2), int(cy - 4.5), int(cx - 2.5), int(cy))
            p.drawLine(int(cx - 2.5), int(cy), int(cx + 2), int(cy + 4.5))

        p.end()


# ==============================================================================
# Animated iOS-Style Pill Switch
# ==============================================================================
class IOSSwitch(QWidget):
    """
    Precision engineered iOS-style pill toggle switch with smooth cubic easing animation.
    """
    toggled = pyqtSignal(bool)

    def __init__(self, parent=None, checked: bool = True, palette: Optional[ThemePalette] = None):
        super().__init__(parent)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.palette = palette or themes.get_theme("obsidian")

        self._checked: bool = checked
        self._thumb_progress: float = 1.0 if checked else 0.0

        self._anim = QPropertyAnimation(self, b"thumbProgress", self)
        self._anim.setDuration(190)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def set_palette(self, palette: ThemePalette):
        self.palette = palette
        self.update()

    @pyqtProperty(float)
    def thumbProgress(self) -> float:
        return self._thumb_progress

    @thumbProgress.setter
    def thumbProgress(self, val: float):
        self._thumb_progress = val
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, animated: bool = True):
        if self._checked == checked and self._anim.state() != QPropertyAnimation.State.Running:
            return

        self._checked = checked
        target = 1.0 if checked else 0.0

        if animated:
            self._anim.stop()
            self._anim.setStartValue(self._thumb_progress)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._thumb_progress = target
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self._checked, animated=True)
            self.toggled.emit(self._checked)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        radius = h / 2.0
        margin = 2.0
        knob_size = h - 2 * margin

        r_off, g_off, b_off = self.palette.switch_off_rgb
        r_on, g_on, b_on = self.palette.switch_on_rgb

        t = self._thumb_progress
        r = int(r_off + t * (r_on - r_off))
        g = int(g_off + t * (g_on - g_off))
        b = int(b_off + t * (b_on - b_off))

        track_color = QColor(r, g, b)
        border_color = QColor(
            max(0, min(255, int(r * 0.92 + t * 10))),
            max(0, min(255, int(g * 0.92 + t * 10))),
            max(0, min(255, int(b * 0.92 + t * 10))),
        )

        p.setPen(QPen(border_color, 1))
        p.setBrush(QBrush(track_color))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), radius, radius)

        travel_dist = w - 2 * margin - knob_size
        knob_x = margin + t * travel_dist
        knob_y = margin

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawEllipse(QRectF(knob_x, knob_y + 1.2, knob_size, knob_size))

        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QRectF(knob_x, knob_y, knob_size, knob_size))

        p.end()


# ==============================================================================
# Minimalist Status Badge Pill
# ==============================================================================
class StatusPill(QLabel):
    """Displays crisp non-color-dependent status badge ('✕ Blocked' or '● Active')."""

    def __init__(self, is_blocked: bool = False, palette: Optional[ThemePalette] = None, parent=None):
        super().__init__(parent)
        self.palette = palette or themes.get_theme("obsidian")
        self._is_blocked = is_blocked
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(22)
        self.setUpdateState(is_blocked)

    def set_palette(self, palette: ThemePalette):
        self.palette = palette
        self.setUpdateState(self._is_blocked)

    def setUpdateState(self, is_blocked: bool):
        self._is_blocked = is_blocked
        p = self.palette
        if is_blocked:
            self.setText("✕ Blocked")
            fg, bg = p.red, p.red_bg
        else:
            self.setText("● Active")
            fg, bg = p.green, p.green_bg

        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg};
                color: {fg};
                border: none;
                border-radius: 11px;
                padding: 0px 8px;
                font-size: 10.5px;
                font-weight: 700;
                letter-spacing: 0.2px;
            }}
        """)


# ==============================================================================
# Auto-Eliding Single-Line Label (Synced Explicitly with Theme Color)
# ==============================================================================
class ElidedLabel(QLabel):
    """Single-line label that smoothly elides long text and honors theme colors reliably in Light & Dark modes."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._full_text = text
        self._color: Optional[QColor] = None
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)

    def set_color(self, hex_color: str):
        self._color = QColor(hex_color)
        self.update()

    def setText(self, text: str):
        self._full_text = text or ""
        super().setText(self._full_text)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, max(0, self.width()))
        pen_color = self._color if (self._color and self._color.isValid()) else self.palette().color(self.foregroundRole())
        painter.setPen(pen_color)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)
        painter.end()


# ==============================================================================
# Application List Row Card
# ==============================================================================
class AppCard(QFrame):
    """
    Card representing a single application row in System Settings style.
    Supports right-click inspector & location quick actions.
    """
    toggle_requested = pyqtSignal(AppInfo, bool)
    inspect_requested = pyqtSignal(AppInfo)

    def __init__(self, app_info: AppInfo, palette: ThemePalette, parent=None):
        super().__init__(parent)
        self.app_info = app_info
        self.palette = palette
        self.setObjectName("AppCard")
        self.setFixedHeight(62)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)

        self.icon_label = QLabel(self)
        self.icon_label.setFixedSize(36, 36)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._load_icon()
        layout.addWidget(self.icon_label)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)
        text_layout.setContentsMargins(0, 2, 0, 2)

        self.name_label = ElidedLabel(self.app_info.name, self)
        self.name_label.setObjectName("AppName")
        self.name_label.setToolTip(self.app_info.name)

        if self.app_info.exe_path:
            path_display = self.app_info.exe_path
            tooltip_txt = self.app_info.exe_path
        elif self.app_info.package_family:
            dom_count = len(self.app_info.domains)
            path_display = f"Store / Web App ({dom_count} endpoints)" if dom_count else "Windows Store Application"
            tooltip_txt = f"Package: {self.app_info.package_family}"
        else:
            path_display = "Application"
            tooltip_txt = self.app_info.name

        self.path_label = ElidedLabel(path_display, self)
        self.path_label.setObjectName("AppPath")
        self.path_label.setToolTip(tooltip_txt)

        text_layout.addWidget(self.name_label)
        text_layout.addWidget(self.path_label)
        layout.addLayout(text_layout, stretch=1)

        self.status_pill = StatusPill(is_blocked=self.app_info.is_blocked, palette=self.palette, parent=self)
        self.status_pill.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.status_pill)

        self.switch = IOSSwitch(parent=self, checked=not self.app_info.is_blocked, palette=self.palette)
        self.switch.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.switch.toggled.connect(self._on_switch_toggled)
        layout.addWidget(self.switch)

        self.apply_palette(self.palette)

    def _load_icon(self):
        try:
            qicon = scanner.extract_app_icon(self.app_info.exe_path, self.app_info.icon_source)
            if qicon and not qicon.isNull():
                self.icon_label.setPixmap(qicon.pixmap(32, 32))
            else:
                self.icon_label.setPixmap(scanner.get_fallback_icon().pixmap(32, 32))
        except Exception:
            self.icon_label.setPixmap(scanner.get_fallback_icon().pixmap(32, 32))

    def apply_palette(self, palette: ThemePalette):
        self.palette = palette
        self.setStyleSheet(f"""
            QFrame#AppCard {{
                background-color: {palette.bg_surface};
                border: none;
                border-radius: 12px;
            }}
            QFrame#AppCard:hover {{
                background-color: {palette.bg_surface_hover};
            }}
            QLabel#AppName {{
                color: {palette.text_primary};
                background: transparent;
                font-size: 13.5px;
                font-weight: 600;
            }}
            QLabel#AppPath {{
                color: {palette.text_secondary};
                background: transparent;
                font-size: 10.5px;
                font-weight: 400;
            }}
        """)
        self.name_label.set_color(palette.text_primary)
        self.path_label.set_color(palette.text_secondary)
        self.status_pill.set_palette(palette)
        self.switch.set_palette(palette)

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {self.palette.bg_surface};
                color: {self.palette.text_primary};
                border: 1px solid {self.palette.border_hover};
                border-radius: 8px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 14px;
                border-radius: 5px;
                font-size: 12px;
            }}
            QMenu::item:selected {{
                background-color: {self.palette.accent};
                color: #FFFFFF;
            }}
        """)

        toggle_label = "Allow Network Access" if self.app_info.is_blocked else "Block Network Access"
        act_toggle = menu.addAction(toggle_label)
        act_details = menu.addAction("Inspect Rule & Endpoints")
        act_locate = None
        if self.app_info.exe_path and os.path.exists(self.app_info.exe_path):
            act_locate = menu.addAction("Open File Location")

        chosen = menu.exec(self.mapToGlobal(pos))
        if chosen == act_toggle:
            new_allowed = self.app_info.is_blocked
            self.switch.setChecked(new_allowed, animated=True)
            self._on_switch_toggled(new_allowed)
        elif chosen == act_details:
            self.inspect_requested.emit(self.app_info)
        elif act_locate and chosen == act_locate:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.app_info.exe_path)])

    def _on_switch_toggled(self, is_allowed: bool):
        should_block = not is_allowed
        self.app_info.is_blocked = should_block
        self.status_pill.setUpdateState(should_block)
        self.toggle_requested.emit(self.app_info, should_block)

    def revert_toggle(self, is_blocked: bool):
        self.app_info.is_blocked = is_blocked
        self.switch.setChecked(not is_blocked, animated=True)
        self.status_pill.setUpdateState(is_blocked)


# ==============================================================================
# Filter Segmented Pill Button
# ==============================================================================
class SegmentButton(QPushButton):
    """Clean minimal segmented tab button."""

    def __init__(self, text: str, palette: ThemePalette, parent=None):
        super().__init__(text, parent)
        self.palette = palette
        self._active = False
        self.setCheckable(True)
        self.setFixedHeight(28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_appearance(False, palette)

    def update_appearance(self, is_active: bool, palette: Optional[ThemePalette] = None):
        if palette:
            self.palette = palette
        self._active = is_active
        self.setChecked(is_active)
        p = self.palette
        if is_active:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: {p.segment_active_bg};
                    color: {p.text_primary};
                    border: none;
                    border-radius: 7px;
                    padding: 0px 10px;
                    font-size: 11px;
                    font-weight: 700;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {p.text_secondary};
                    border: none;
                    border-radius: 7px;
                    padding: 0px 10px;
                    font-size: 11px;
                    font-weight: 500;
                }}
                QPushButton:hover {{
                    color: {p.text_primary};
                    background-color: {p.accent_bg};
                }}
            """)


# ==============================================================================
# Sleek Legal / About / App Inspector Modal Dialog
# ==============================================================================
class DocumentDialog(QDialog):
    """Clean themed modal dialog for displaying About, Privacy Policy, Terms, or App Rule details."""

    def __init__(self, title: str, content: str, palette: ThemePalette, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(420, 480)
        self.setModal(True)
        set_windows_titlebar_theme(self, palette.is_dark)

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {palette.bg_window};
            }}
            QLabel#DocTitle {{
                color: {palette.text_primary};
                font-size: 16px;
                font-weight: 700;
            }}
            QPlainTextEdit {{
                background-color: {palette.bg_surface};
                color: {palette.text_primary};
                border: 1px solid {palette.border};
                border-radius: 12px;
                padding: 12px;
                font-size: 12px;
                line-height: 1.45;
            }}
            QPushButton#CloseBtn {{
                background-color: {palette.accent};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 7px 18px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#CloseBtn:hover {{
                background-color: {palette.accent_hover};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        lbl = QLabel(title, self)
        lbl.setObjectName("DocTitle")
        layout.addWidget(lbl)

        editor = QPlainTextEdit(self)
        editor.setReadOnly(True)
        editor.setPlainText(content)
        layout.addWidget(editor, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Done", self)
        btn_close.setObjectName("CloseBtn")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)


class AccessSetupDialog(QDialog):
    """
    First-run / permission setup modal using segmented mode selector pills
    for Permanent Background Service (Zero UAC) vs Temporary Session Access.
    """

    def __init__(self, palette: ThemePalette, show_install_option: bool, parent=None):
        super().__init__(parent)
        self.palette = palette
        self._selected_mode = "service"
        self.setWindowTitle("Firewall Access Setup")
        self.setModal(True)
        self.setMinimumWidth(408)
        self.setMaximumWidth(440)
        set_windows_titlebar_theme(self, palette.is_dark)

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {palette.bg_window};
                color: {palette.text_primary};
            }}
            QLabel {{
                color: {palette.text_primary};
                background: transparent;
            }}
            QFrame#ModeTrack {{
                background-color: {palette.segment_track_bg};
                border: none;
                border-radius: 10px;
            }}
            QFrame#ModeDetail {{
                background-color: {palette.bg_surface};
                border: none;
                border-radius: 12px;
            }}
            QCheckBox {{
                color: {palette.text_primary};
                font-size: 12px;
                spacing: 8px;
            }}
            QPushButton#PrimaryBtn {{
                background-color: {palette.accent};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-weight: 700;
                font-size: 12px;
            }}
            QPushButton#PrimaryBtn:hover {{
                background-color: {palette.accent_hover};
            }}
            QPushButton#GhostBtn {{
                background-color: transparent;
                color: {palette.text_secondary};
                border: none;
                border-radius: 8px;
                padding: 8px 12px;
                font-weight: 600;
                font-size: 12px;
            }}
            QPushButton#GhostBtn:hover {{
                color: {palette.text_primary};
                background-color: {palette.bg_surface};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 18)
        layout.setSpacing(14)

        lbl_title = QLabel("Choose Firewall Access Mode", self)
        lbl_title.setStyleSheet(f"color: {palette.text_primary}; font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_title)

        lbl_sub = QLabel(
            "AppNetBlocker avoids asking for Administrator permission on every launch. "
            "Select how you want it to manage Windows Defender Firewall:",
            self,
        )
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet(f"color: {palette.text_secondary}; font-size: 11.5px;")
        layout.addWidget(lbl_sub)

        # Rule 3: Exclusive mode choice as clean Segmented Pills
        track = QFrame(self)
        track.setObjectName("ModeTrack")
        t_lay = QHBoxLayout(track)
        t_lay.setContentsMargins(4, 4, 4, 4)
        t_lay.setSpacing(4)

        self.pill_perm = SegmentButton("Permanent Service", palette, track)
        self.pill_temp = SegmentButton("Temporary Session", palette, track)
        self.pill_perm.clicked.connect(lambda: self._select_mode("service"))
        self.pill_temp.clicked.connect(lambda: self._select_mode("temporary"))
        t_lay.addWidget(self.pill_perm)
        t_lay.addWidget(self.pill_temp)
        layout.addWidget(track)

        # Single crisp explanation card updates dynamically for active mode
        detail = QFrame(self)
        detail.setObjectName("ModeDetail")
        d_lay = QVBoxLayout(detail)
        d_lay.setContentsMargins(14, 12, 14, 12)
        d_lay.setSpacing(4)
        self.lbl_mode_head = QLabel("", detail)
        self.lbl_mode_head.setStyleSheet(f"color: {palette.text_primary}; font-size: 13px; font-weight: 700;")
        self.lbl_mode_desc = QLabel("", detail)
        self.lbl_mode_desc.setWordWrap(True)
        self.lbl_mode_desc.setStyleSheet(f"color: {palette.text_secondary}; font-size: 11.5px;")
        d_lay.addWidget(self.lbl_mode_head)
        d_lay.addWidget(self.lbl_mode_desc)
        layout.addWidget(detail)

        self.chk_install_system = QCheckBox(
            "Also install to Program Files & Windows Installed Apps",
            self,
        )
        self.chk_install_system.setChecked(show_install_option)
        self.chk_install_system.setVisible(show_install_option)
        layout.addWidget(self.chk_install_system)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_later = QPushButton("Later", self)
        btn_later.setObjectName("GhostBtn")
        btn_later.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_later.clicked.connect(self.reject)
        btn_row.addWidget(btn_later)

        btn_apply = QPushButton("Apply & Continue", self)
        btn_apply.setObjectName("PrimaryBtn")
        btn_apply.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_apply.clicked.connect(self.accept)
        btn_row.addWidget(btn_apply)
        layout.addLayout(btn_row)

        self._show_install_option = show_install_option
        self._select_mode("service")

    def _select_mode(self, mode: str):
        self._selected_mode = mode
        is_perm = mode == "service"
        self.pill_perm.update_appearance(is_perm, self.palette)
        self.pill_temp.update_appearance(not is_perm, self.palette)
        self.chk_install_system.setEnabled(is_perm and self._show_install_option)
        if is_perm:
            self.lbl_mode_head.setText("✓ Permanent Background Service (Recommended)")
            self.lbl_mode_desc.setText(
                "Grants permission once now to install a tiny silent Windows service. "
                "Future launches and firewall toggles run instantly with zero UAC popups."
            )
        else:
            self.lbl_mode_head.setText("⚡ Temporary Session Access")
            self.lbl_mode_desc.setText(
                "No background service is installed. Windows UAC will ask for permission "
                "only when you choose to elevate for that session."
            )

    @property
    def selected_mode(self) -> str:
        return self._selected_mode

    @property
    def should_install_app(self) -> bool:
        return (
            self.chk_install_system.isVisible()
            and self.chk_install_system.isChecked()
            and self._selected_mode == "service"
        )


# ==============================================================================
# Main Application Window
# ==============================================================================
class MainWindow(QMainWindow):
    """
    Main application interface conforming to ultra-minimal iOS/macOS design standards.
    Compact footprint (~456x700), live themes, GitHub auto-updates, tray support, and legal views.
    """

    def __init__(self):
        super().__init__()
        self.settings = settings_manager.load_settings()
        self.palette = themes.get_theme(self.settings.theme)

        self.setWindowTitle(f"{APP_NAME}")
        self.resize(456, 704)
        self.setMinimumSize(360, 520)

        self.apps: List[AppInfo] = []
        self.card_widgets: Dict[str, AppCard] = {}
        self.active_filter: str = "all"
        self.search_query: str = ""
        self.active_workers: List[QThread] = []
        self.latest_update_info: Optional[UpdateInfo] = None
        self._force_quit: bool = False

        self._init_ui()
        self._init_tray()
        self._apply_theme(self.palette)

        # Initial asynchronous app scan
        self.trigger_refresh()

        # Follow OS Dark/Light changes live when System theme is active
        try:
            QApplication.styleHints().colorSchemeChanged.connect(self._on_system_color_scheme_changed)
        except Exception:
            pass

        # Keyboard shortcuts for fast navigation
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self._focus_search)
        QShortcut(QKeySequence("F5"), self).activated.connect(self.trigger_refresh)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self._on_escape_pressed)

        # Startup prompts (1st-run access choice + post-update What's New)
        QTimer.singleShot(450, self._run_startup_prompts)

        # Silent update check on startup if enabled
        if self.settings.auto_check_updates:
            QTimer.singleShot(1600, lambda: self.check_for_updates(silent=True))

    def _on_system_color_scheme_changed(self, _scheme=None):
        if self.settings.theme == "system":
            self.palette = themes.get_theme("system")
            self._apply_theme(self.palette)

    def _run_startup_prompts(self):
        if (
            not self.settings.permission_mode_chosen
            and service_client.get_access_mode() == "standard"
        ):
            self._prompt_access_setup(is_first_run=True)
        self._show_whats_new_if_updated()

    def _show_whats_new_if_updated(self):
        if self.settings.last_seen_version != APP_VERSION:
            self.settings.last_seen_version = APP_VERSION
            settings_manager.save_settings(self.settings)
            self._open_doc(f"What's New in v{APP_VERSION}", WHATS_NEW_TEXT)

    def _init_tray(self):
        """Configures minimalist system tray icon for quick hide/restore access."""
        self.tray_icon = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
        tray_qicon = QIcon(icon_path) if os.path.exists(icon_path) else self.windowIcon()
        self.tray_icon = QSystemTrayIcon(tray_qicon, self)
        self.tray_icon.setToolTip(f"{APP_NAME} v{APP_VERSION}")

        self.tray_menu = QMenu()
        act_show = QAction(f"Open {APP_NAME}", self)
        act_show.triggered.connect(self._restore_from_tray)
        self.act_tray_pause = QAction("Pause All Blocking", self)
        self.act_tray_pause.triggered.connect(lambda: self._on_pause_toggled(not self.settings.firewall_paused))
        act_restore = QAction("Restore All Blocked Apps", self)
        act_restore.triggered.connect(self._on_restore_all_clicked)
        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(self._quit_completely)

        self.tray_menu.addAction(act_show)
        self.tray_menu.addAction(self.act_tray_pause)
        self.tray_menu.addAction(act_restore)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(act_quit)

        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        if self.settings.minimize_to_tray:
            self.tray_icon.show()

    def _focus_search(self):
        self.pages.setCurrentIndex(0)
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _on_escape_pressed(self):
        if self.pages.currentIndex() == 1:
            self.pages.setCurrentIndex(0)
        elif self.search_input.text():
            self.search_input.clear()

    def _themed_confirm(self, title: str, message: str) -> bool:
        p = self.palette
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(message)
        box.setIcon(QMessageBox.Icon.Question)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        set_windows_titlebar_theme(box, p.is_dark)
        box.setStyleSheet(f"""
            QMessageBox {{
                background-color: {p.bg_window};
                color: {p.text_primary};
            }}
            QLabel {{
                color: {p.text_primary};
                background: transparent;
                font-size: 12px;
            }}
            QPushButton {{
                background-color: {p.bg_surface};
                color: {p.text_primary};
                border: 1px solid {p.border};
                border-radius: 7px;
                padding: 5px 14px;
                font-size: 11.5px;
                font-weight: 600;
                min-width: 64px;
            }}
            QPushButton:hover {{
                border-color: {p.accent};
            }}
        """)
        return box.exec() == QMessageBox.StandardButton.Yes

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._restore_from_tray()

    def _restore_from_tray(self):
        self.showNormal()
        self.activateWindow()

    def _quit_completely(self):
        self._force_quit = True
        if self.tray_icon:
            self.tray_icon.hide()
        QApplication.quit()

    def closeEvent(self, event):
        if self.settings.minimize_to_tray and not self._force_quit and self.tray_icon:
            self.tray_icon.show()
            self.hide()
            self.tray_icon.showMessage(
                APP_NAME,
                "Running in background. Double-click tray icon to open.",
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            event.ignore()
        else:
            super().closeEvent(event)

    def _init_ui(self):
        central = QWidget(self)
        central.setObjectName("CentralWidget")
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(12)

        # ----------------------------------------------------------------------
        # Stacked Views: Page 0 (Apps List), Page 1 (Settings & Legal)
        # ----------------------------------------------------------------------
        self.pages = QStackedWidget(central)
        root_layout.addWidget(self.pages, stretch=1)

        self.page_main = QWidget()
        self._build_main_page(self.page_main)
        self.pages.addWidget(self.page_main)

        self.page_settings = QWidget()
        self._build_settings_page(self.page_settings)
        self.pages.addWidget(self.page_settings)

        # ----------------------------------------------------------------------
        # Bottom Toast Notification Pill
        # ----------------------------------------------------------------------
        self.toast_label = QLabel("", central)
        self.toast_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast_label.setFixedHeight(30)
        self.toast_label.hide()
        root_layout.addWidget(self.toast_label)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast_label.hide)

    def _build_main_page(self, container: QWidget):
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Header Bar
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        self.title_label = QLabel("Network Access", container)
        self.subtitle_label = QLabel("Scanning system...", container)

        title_col.addWidget(self.title_label)
        title_col.addWidget(self.subtitle_label)
        header_layout.addLayout(title_col, stretch=1)

        self.badge_admin = QLabel("○ Standard", container)
        header_layout.addWidget(self.badge_admin)

        self.btn_add = VectorIconButton("plus", self.palette, container)
        self.btn_add.setToolTip("Add standalone or portable executable")
        self.btn_add.clicked.connect(self._on_add_custom_exe)
        header_layout.addWidget(self.btn_add)

        self.btn_refresh = VectorIconButton("refresh", self.palette, container)
        self.btn_refresh.setToolTip("Rescan apps and firewall rules (F5)")
        self.btn_refresh.clicked.connect(self.trigger_refresh)
        header_layout.addWidget(self.btn_refresh)

        self.btn_settings = VectorIconButton("settings", self.palette, container)
        self.btn_settings.setToolTip("Settings, Backup, Themes & Legal")
        self.btn_settings.clicked.connect(lambda: self.pages.setCurrentIndex(1))
        header_layout.addWidget(self.btn_settings)

        layout.addLayout(header_layout)

        # 2a. Paused Firewall Contextual Banner
        self.banner_paused = QFrame(container)
        self.banner_paused.setVisible(self.settings.firewall_paused)
        pause_lay = QHBoxLayout(self.banner_paused)
        pause_lay.setContentsMargins(12, 8, 10, 8)
        pause_lay.setSpacing(8)

        self.lbl_paused_banner = QLabel(
            "Firewall paused — saved block list is preserved.",
            self.banner_paused,
        )
        pause_lay.addWidget(self.lbl_paused_banner, stretch=1)

        self.btn_resume_pause = QPushButton("Resume Blocks", self.banner_paused)
        self.btn_resume_pause.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_resume_pause.clicked.connect(lambda: self._on_pause_toggled(False))
        pause_lay.addWidget(self.btn_resume_pause)
        layout.addWidget(self.banner_paused)

        # 2b. Standard-mode access banner (One Primary CTA + One Secondary Tonal CTA)
        self.banner_admin = QFrame(container)
        banner_layout = QHBoxLayout(self.banner_admin)
        banner_layout.setContentsMargins(12, 8, 10, 8)
        banner_layout.setSpacing(8)

        self.lbl_banner = QLabel(
            "Enable background service (zero UAC) or elevate for this session.",
            self.banner_admin,
        )
        self.lbl_banner.setWordWrap(True)
        banner_layout.addWidget(self.lbl_banner, stretch=1)

        self.btn_elevate = QPushButton("Temp Admin", self.banner_admin)
        self.btn_elevate.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_elevate.clicked.connect(lambda: elevation.elevate_and_relaunch("--temporary-admin"))
        banner_layout.addWidget(self.btn_elevate)

        self.btn_setup_perm = QPushButton("Enable Service", self.banner_admin)
        self.btn_setup_perm.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_setup_perm.clicked.connect(self._enable_permanent_service)
        banner_layout.addWidget(self.btn_setup_perm)
        layout.addWidget(self.banner_admin)

        # 3. Update available banner (hidden by default)
        self.banner_update = QFrame(container)
        self.banner_update.hide()
        up_layout = QHBoxLayout(self.banner_update)
        up_layout.setContentsMargins(12, 8, 10, 8)

        self.lbl_update_banner = QLabel("Update available", self.banner_update)
        up_layout.addWidget(self.lbl_update_banner, stretch=1)

        self.btn_open_update = QPushButton("View Update", self.banner_update)
        self.btn_open_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_update.clicked.connect(lambda: self.pages.setCurrentIndex(1))
        up_layout.addWidget(self.btn_open_update)
        layout.addWidget(self.banner_update)

        # 4. Search Bar
        self.search_input = QLineEdit(container)
        self.search_input.setPlaceholderText("Search apps, executables, or domains (Ctrl+F)...")
        self.search_input.setFixedHeight(38)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search_changed)
        layout.addWidget(self.search_input)

        # 5. Segmented Filter Bar
        self.filter_container = QFrame(container)
        self.filter_container.setFixedHeight(36)
        filter_layout = QHBoxLayout(self.filter_container)
        filter_layout.setContentsMargins(4, 4, 4, 4)
        filter_layout.setSpacing(4)

        self.btn_filter_all = SegmentButton("All (0)", self.palette, self.filter_container)
        self.btn_filter_active = SegmentButton("Active (0)", self.palette, self.filter_container)
        self.btn_filter_blocked = SegmentButton("Blocked (0)", self.palette, self.filter_container)

        self.btn_filter_all.clicked.connect(lambda: self._set_filter("all"))
        self.btn_filter_active.clicked.connect(lambda: self._set_filter("active"))
        self.btn_filter_blocked.clicked.connect(lambda: self._set_filter("blocked"))

        filter_layout.addWidget(self.btn_filter_all)
        filter_layout.addWidget(self.btn_filter_active)
        filter_layout.addWidget(self.btn_filter_blocked)
        layout.addWidget(self.filter_container)

        # 6. App Cards Scroll Area (8px grid rhythm, surface contrast)
        self.scroll_area = QScrollArea(container)
        self.scroll_area.setObjectName("MainScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        self.list_container = QWidget()
        self.list_container.setObjectName("ScrollBody")
        self.list_container.setMinimumWidth(0)
        self.cards_layout = QVBoxLayout(self.list_container)
        self.cards_layout.setContentsMargins(0, 0, 2, 0)
        self.cards_layout.setSpacing(8)
        self.cards_layout.addStretch()

        self.scroll_area.setWidget(self.list_container)
        layout.addWidget(self.scroll_area, stretch=1)

        # Rule 4: Clean Contextual Empty State with Reset CTA
        self.empty_panel = QFrame(self.list_container)
        self.empty_panel.hide()
        ep_lay = QVBoxLayout(self.empty_panel)
        ep_lay.setContentsMargins(20, 32, 20, 32)
        ep_lay.setSpacing(8)
        ep_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_empty_title = QLabel("No applications found", self.empty_panel)
        self.lbl_empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_hint = QLabel("Try clearing your search or switching back to All.", self.empty_panel)
        self.lbl_empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_hint.setWordWrap(True)

        self.btn_clear_filter = QPushButton("Clear Search & Filters", self.empty_panel)
        self.btn_clear_filter.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_filter.clicked.connect(self._reset_filters)

        ep_lay.addWidget(self.lbl_empty_title)
        ep_lay.addWidget(self.lbl_empty_hint)
        ep_lay.addWidget(self.btn_clear_filter, alignment=Qt.AlignmentFlag.AlignCenter)
        self.cards_layout.addWidget(self.empty_panel)

    def _build_settings_page(self, container: QWidget):
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # Settings Header
        s_header = QHBoxLayout()
        s_header.setSpacing(10)

        self.btn_back = VectorIconButton("back", self.palette, container)
        self.btn_back.setToolTip("Back to Applications")
        self.btn_back.clicked.connect(lambda: self.pages.setCurrentIndex(0))
        s_header.addWidget(self.btn_back)

        self.lbl_settings_title = QLabel("Settings", container)
        s_header.addWidget(self.lbl_settings_title, stretch=1)

        self.lbl_version_tag = QLabel(f"v{APP_VERSION}", container)
        s_header.addWidget(self.lbl_version_tag)
        layout.addLayout(s_header)

        # Scrollable settings body
        scroll = QScrollArea(container)
        scroll.setObjectName("SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        body = QWidget()
        body.setObjectName("ScrollBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 2, 0)
        body_layout.setSpacing(16)

        # --- Section 1: Theme ---
        self.lbl_sec_theme = QLabel("APPEARANCE & THEME", body)
        body_layout.addWidget(self.lbl_sec_theme)

        self.theme_card = QFrame(body)
        self.theme_card.setObjectName("SegmentTrack")
        t_layout = QHBoxLayout(self.theme_card)
        t_layout.setContentsMargins(4, 4, 4, 4)
        t_layout.setSpacing(4)

        self.theme_buttons: Dict[str, SegmentButton] = {}
        for tkey, tlabel in themes.THEME_OPTIONS:
            btn = SegmentButton(tlabel, self.palette, self.theme_card)
            btn.clicked.connect(lambda _, k=tkey: self._select_theme(k))
            self.theme_buttons[tkey] = btn
            t_layout.addWidget(btn)
        body_layout.addWidget(self.theme_card)

        # --- Section 2: Core Preferences (80% daily settings) ---
        self.lbl_sec_prefs = QLabel("PREFERENCES & PROTECTION", body)
        body_layout.addWidget(self.lbl_sec_prefs)

        self.prefs_card = QFrame(body)
        self.prefs_card.setObjectName("SettingsGroup")
        p_layout = QVBoxLayout(self.prefs_card)
        p_layout.setContentsMargins(16, 14, 16, 14)
        p_layout.setSpacing(14)

        # Row: Pause All Blocking (Non-destructive profile pause)
        r_pause = QHBoxLayout()
        rp_text = QVBoxLayout()
        rp_text.setSpacing(2)
        self.lbl_pause = QLabel("Pause all blocking temporarily", self.prefs_card)
        self.lbl_pause_sub = QLabel("Allow traffic without losing your saved block list", self.prefs_card)
        rp_text.addWidget(self.lbl_pause)
        rp_text.addWidget(self.lbl_pause_sub)
        r_pause.addLayout(rp_text, stretch=1)

        self.sw_pause = IOSSwitch(self.prefs_card, checked=self.settings.firewall_paused, palette=self.palette)
        self.sw_pause.toggled.connect(self._on_pause_toggled)
        r_pause.addWidget(self.sw_pause)
        p_layout.addLayout(r_pause)

        # Row: Auto check updates
        r1 = QHBoxLayout()
        r1_text = QVBoxLayout()
        r1_text.setSpacing(2)
        self.lbl_auto_up = QLabel("Auto-check for updates", self.prefs_card)
        self.lbl_auto_up_sub = QLabel("Check GitHub Releases quietly on startup", self.prefs_card)
        r1_text.addWidget(self.lbl_auto_up)
        r1_text.addWidget(self.lbl_auto_up_sub)
        r1.addLayout(r1_text, stretch=1)

        self.sw_auto_update = IOSSwitch(self.prefs_card, checked=self.settings.auto_check_updates, palette=self.palette)
        self.sw_auto_update.toggled.connect(self._on_auto_update_toggled)
        r1.addWidget(self.sw_auto_update)
        p_layout.addLayout(r1)

        # Row: Minimize to tray
        r2 = QHBoxLayout()
        r2_text = QVBoxLayout()
        r2_text.setSpacing(2)
        self.lbl_tray = QLabel("Minimize to system tray", self.prefs_card)
        self.lbl_tray_sub = QLabel("Keep firewall controls handy in tray on close", self.prefs_card)
        r2_text.addWidget(self.lbl_tray)
        r2_text.addWidget(self.lbl_tray_sub)
        r2.addLayout(r2_text, stretch=1)

        self.sw_tray = IOSSwitch(self.prefs_card, checked=self.settings.minimize_to_tray, palette=self.palette)
        self.sw_tray.toggled.connect(self._on_tray_toggled)
        r2.addWidget(self.sw_tray)
        p_layout.addLayout(r2)

        body_layout.addWidget(self.prefs_card)

        # --- Section 3: Access Mode & System Installation ---
        self.lbl_sec_access = QLabel("ACCESS MODE & SYSTEM", body)
        body_layout.addWidget(self.lbl_sec_access)

        self.access_card = QFrame(body)
        self.access_card.setObjectName("SettingsGroup")
        ac_layout = QVBoxLayout(self.access_card)
        ac_layout.setContentsMargins(16, 14, 16, 14)
        ac_layout.setSpacing(10)

        self.lbl_access_status = QLabel("Checking access mode...", self.access_card)
        self.lbl_access_sub = QLabel("", self.access_card)
        self.lbl_access_sub.setWordWrap(True)
        ac_layout.addWidget(self.lbl_access_status)
        ac_layout.addWidget(self.lbl_access_sub)

        # One Primary CTA + One Secondary CTA
        self.btn_toggle_service = QPushButton("Enable Permanent Service (No UAC)", self.access_card)
        self.btn_toggle_service.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_service.clicked.connect(self._on_toggle_service_clicked)
        ac_layout.addWidget(self.btn_toggle_service)

        ac_sub_row = QHBoxLayout()
        ac_sub_row.setSpacing(8)
        self.btn_temp_admin_settings = QPushButton("Temp Session Admin", self.access_card)
        self.btn_temp_admin_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_temp_admin_settings.clicked.connect(lambda: elevation.elevate_and_relaunch("--temporary-admin"))
        ac_sub_row.addWidget(self.btn_temp_admin_settings)

        self.btn_install_system = QPushButton("Install App", self.access_card)
        self.btn_install_system.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_install_system.clicked.connect(self._on_install_or_uninstall_clicked)
        ac_sub_row.addWidget(self.btn_install_system)
        ac_layout.addLayout(ac_sub_row)

        body_layout.addWidget(self.access_card)

        # --- Rule 1: Collapsible "More Options & Tools" (Progressive Disclosure) ---
        self._more_expanded = False
        self.btn_more_options = QPushButton("More Options, Backups & Legal   ▸", body)
        self.btn_more_options.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_more_options.clicked.connect(self._toggle_more_options)
        body_layout.addWidget(self.btn_more_options)

        self.more_container = QWidget(body)
        self.more_container.setStyleSheet("background: transparent;")
        self.more_container.hide()
        more_lay = QVBoxLayout(self.more_container)
        more_lay.setContentsMargins(0, 4, 0, 0)
        more_lay.setSpacing(14)

        # Profile Backup & Updates Card
        self.backup_card = QFrame(self.more_container)
        self.backup_card.setObjectName("SettingsGroup")
        bk_lay = QVBoxLayout(self.backup_card)
        bk_lay.setContentsMargins(16, 14, 16, 14)
        bk_lay.setSpacing(10)

        self.lbl_backup_title = QLabel("Profile Backup & Updates", self.backup_card)
        bk_lay.addWidget(self.lbl_backup_title)

        bk_btns = QHBoxLayout()
        bk_btns.setSpacing(8)
        self.btn_export_rules = QPushButton("Export Rules (.json)", self.backup_card)
        self.btn_export_rules.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_rules.clicked.connect(self._on_export_rules)
        self.btn_import_rules = QPushButton("Import Rules (.json)", self.backup_card)
        self.btn_import_rules.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import_rules.clicked.connect(self._on_import_rules)
        bk_btns.addWidget(self.btn_export_rules)
        bk_btns.addWidget(self.btn_import_rules)
        bk_lay.addLayout(bk_btns)

        r3 = QHBoxLayout()
        r3_text = QVBoxLayout()
        r3_text.setSpacing(1)
        self.lbl_up_status_title = QLabel(f"Installed Version: v{APP_VERSION}", self.backup_card)
        self.lbl_up_status_sub = QLabel("Ready to check GitHub Releases", self.backup_card)
        r3_text.addWidget(self.lbl_up_status_title)
        r3_text.addWidget(self.lbl_up_status_sub)
        r3.addLayout(r3_text, stretch=1)

        self.btn_check_update = QPushButton("Check Now", self.backup_card)
        self.btn_check_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_check_update.clicked.connect(lambda: self.check_for_updates(silent=False))
        r3.addWidget(self.btn_check_update)
        bk_lay.addLayout(r3)

        self.update_action_row = QWidget(self.backup_card)
        self.update_action_row.hide()
        uar_layout = QHBoxLayout(self.update_action_row)
        uar_layout.setContentsMargins(0, 2, 0, 0)
        uar_layout.setSpacing(8)

        self.btn_download_update = QPushButton("Download Update (.exe)", self.update_action_row)
        self.btn_download_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_download_update.clicked.connect(self._on_download_update)
        uar_layout.addWidget(self.btn_download_update, stretch=1)

        self.btn_view_release = QPushButton("Release Notes", self.update_action_row)
        self.btn_view_release.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_view_release.clicked.connect(self._on_view_release_notes)
        uar_layout.addWidget(self.btn_view_release)
        bk_lay.addWidget(self.update_action_row)

        self.update_progress = QProgressBar(self.backup_card)
        self.update_progress.setFixedHeight(6)
        self.update_progress.setTextVisible(False)
        self.update_progress.hide()
        bk_lay.addWidget(self.update_progress)
        more_lay.addWidget(self.backup_card)

        # Firewall Safety & Diagnostics Card
        self.safety_card = QFrame(self.more_container)
        self.safety_card.setObjectName("SettingsGroup")
        sf_layout = QVBoxLayout(self.safety_card)
        sf_layout.setContentsMargins(16, 14, 16, 14)
        sf_layout.setSpacing(8)

        self.btn_open_wf = QPushButton("Open Windows Defender Firewall Console", self.safety_card)
        self.btn_open_wf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_wf.clicked.connect(lambda: subprocess.Popen(["mmc", "wf.msc"]))
        sf_layout.addWidget(self.btn_open_wf)

        self.btn_restore_all = QPushButton("Restore All Blocked Apps (Clear Rules)", self.safety_card)
        self.btn_restore_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore_all.clicked.connect(self._on_restore_all_clicked)
        sf_layout.addWidget(self.btn_restore_all)
        more_lay.addWidget(self.safety_card)

        # About & Legal Card
        self.legal_card = QFrame(self.more_container)
        self.legal_card.setObjectName("SettingsGroup")
        lg_layout = QVBoxLayout(self.legal_card)
        lg_layout.setContentsMargins(10, 8, 10, 8)
        lg_layout.setSpacing(2)

        self.btn_whats_new = QPushButton(f"What's New in v{APP_VERSION}", self.legal_card)
        self.btn_downloads = QPushButton("Downloads & Release History", self.legal_card)
        self.btn_about = QPushButton("About AppNetBlocker", self.legal_card)
        self.btn_terms = QPushButton("Terms of Service", self.legal_card)
        self.btn_privacy = QPushButton("Privacy Policy", self.legal_card)
        self.btn_github = QPushButton("GitHub Repository (rawh00l/AppNetBlocker)", self.legal_card)

        self.btn_whats_new.clicked.connect(lambda: self._open_doc(f"What's New in v{APP_VERSION}", WHATS_NEW_TEXT))
        self.btn_downloads.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GITHUB_DOWNLOADS_URL)))
        self.btn_about.clicked.connect(lambda: self._open_doc("About AppNetBlocker", legal_content.ABOUT_TEXT))
        self.btn_terms.clicked.connect(lambda: self._open_doc("Terms of Service", legal_content.TERMS_OF_SERVICE_TEXT))
        self.btn_privacy.clicked.connect(lambda: self._open_doc("Privacy Policy", legal_content.PRIVACY_POLICY_TEXT))
        self.btn_github.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GITHUB_REPO_URL)))

        for b in [self.btn_whats_new, self.btn_downloads, self.btn_about, self.btn_terms, self.btn_privacy, self.btn_github]:
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            lg_layout.addWidget(b)

        more_lay.addWidget(self.legal_card)
        body_layout.addWidget(self.more_container)
        body_layout.addStretch()

        scroll.setWidget(body)
        layout.addWidget(scroll, stretch=1)

    def _toggle_more_options(self):
        self._more_expanded = not self._more_expanded
        self.more_container.setVisible(self._more_expanded)
        arrow = "▾" if self._more_expanded else "▸"
        self.btn_more_options.setText(f"More Options, Backups & Legal   {arrow}")

    # --------------------------------------------------------------------------
    # Theme Engine Application
    # --------------------------------------------------------------------------
    def _select_theme(self, theme_key: str):
        self.settings.theme = theme_key
        settings_manager.save_settings(self.settings)
        self.palette = themes.get_theme(theme_key)
        self._apply_theme(self.palette)
        self.show_toast(f"Theme switched to {themes.get_theme_label(theme_key)}", kind="info")

    def _apply_theme(self, p: ThemePalette):
        set_windows_titlebar_theme(self, p.is_dark)

        self.setStyleSheet(f"""
            QMainWindow, QWidget#CentralWidget {{
                background-color: {p.bg_window};
                color: {p.text_primary};
            }}
            QStackedWidget, QScrollArea, QWidget#ScrollBody {{
                background-color: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                border: none;
                background: transparent;
                width: 6px;
                margin: 4px 1px 4px 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {p.scrollbar};
                min-height: 24px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {p.scrollbar_hover};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QFrame#SettingsGroup {{
                background-color: {p.bg_surface};
                border: none;
                border-radius: 12px;
            }}
            QFrame#SegmentTrack {{
                background-color: {p.segment_track_bg};
                border: none;
                border-radius: 10px;
            }}
        """)

        if hasattr(self, "tray_menu"):
            self.tray_menu.setStyleSheet(f"""
                QMenu {{
                    background-color: {p.bg_surface};
                    color: {p.text_primary};
                    border: 1px solid {p.border};
                    border-radius: 8px;
                    padding: 4px;
                }}
                QMenu::item {{
                    padding: 6px 14px;
                    border-radius: 5px;
                }}
                QMenu::item:selected {{
                    background-color: {p.accent};
                    color: #FFFFFF;
                }}
            """)

        # Reusable button styles (Rule 2: Clear 3-tier hierarchy)
        primary_btn = f"""
            QPushButton {{
                background-color: {p.accent};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 7px 14px;
                font-size: 11.5px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {p.accent_hover};
            }}
        """
        primary_compact_btn = f"""
            QPushButton {{
                background-color: {p.accent};
                color: #FFFFFF;
                border: none;
                border-radius: 7px;
                padding: 5px 11px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {p.accent_hover};
            }}
        """
        secondary_btn = f"""
            QPushButton {{
                background-color: {p.bg_window};
                color: {p.text_primary};
                border: 1px solid {p.border};
                border-radius: 8px;
                padding: 6px 12px;
                font-size: 11.5px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                border-color: {p.accent};
                background-color: {p.bg_surface_hover};
            }}
        """
        secondary_compact_btn = f"""
            QPushButton {{
                background-color: transparent;
                color: {p.text_primary};
                border: 1px solid {p.border};
                border-radius: 7px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                border-color: {p.accent};
            }}
        """
        ghost_destructive_btn = f"""
            QPushButton {{
                background-color: transparent;
                color: {p.red};
                border: none;
                border-radius: 8px;
                padding: 7px 12px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {p.red_bg};
            }}
        """
        self._btn_primary_style = primary_btn
        self._btn_secondary_style = secondary_btn
        self._btn_ghost_destructive_style = ghost_destructive_btn

        # Header & Main labels
        self.title_label.setStyleSheet(
            f"color: {p.text_primary}; background: transparent; font-size: 17px; font-weight: 700; letter-spacing: -0.3px;"
        )
        self.subtitle_label.setStyleSheet(f"color: {p.text_secondary}; background: transparent; font-size: 11.5px;")
        self.lbl_settings_title.setStyleSheet(
            f"color: {p.text_primary}; background: transparent; font-size: 17px; font-weight: 700; letter-spacing: -0.3px;"
        )
        self.lbl_version_tag.setStyleSheet(f"""
            QLabel {{
                color: {p.accent};
                background: {p.accent_bg};
                border: none;
                border-radius: 8px;
                padding: 2px 8px;
                font-size: 10.5px;
                font-weight: 700;
            }}
        """)

        self._refresh_access_ui(p)

        for btn in [self.btn_add, self.btn_refresh, self.btn_settings, self.btn_back]:
            btn.set_palette(p)

        self.banner_paused.setStyleSheet(f"""
            QFrame {{
                background-color: {p.amber_bg};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.lbl_paused_banner.setStyleSheet(f"color: {p.amber}; background: transparent; font-size: 11.5px; font-weight: 600;")
        self.btn_resume_pause.setStyleSheet(primary_compact_btn)

        self.banner_admin.setStyleSheet(f"""
            QFrame {{
                background-color: {p.bg_surface};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.lbl_banner.setStyleSheet(f"color: {p.text_secondary}; background: transparent; font-size: 11px; font-weight: 500;")
        self.btn_setup_perm.setStyleSheet(primary_compact_btn)
        self.btn_elevate.setStyleSheet(secondary_compact_btn)

        self.banner_update.setStyleSheet(f"""
            QFrame {{
                background-color: {p.accent_bg};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.lbl_update_banner.setStyleSheet(f"color: {p.accent}; background: transparent; font-size: 11.5px; font-weight: 600;")
        self.btn_open_update.setStyleSheet(primary_compact_btn)

        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {p.bg_input};
                color: {p.text_primary};
                border: 1px solid transparent;
                border-radius: 10px;
                padding: 0px 12px;
                font-size: 12.5px;
            }}
            QLineEdit:focus {{
                border: 1px solid {p.accent};
                background-color: {p.bg_input_focus};
            }}
            QLineEdit::placeholder {{
                color: {p.text_muted};
            }}
        """)

        self.filter_container.setStyleSheet(f"""
            QFrame {{
                background-color: {p.segment_track_bg};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.btn_filter_all.update_appearance(self.active_filter == "all", p)
        self.btn_filter_active.update_appearance(self.active_filter == "active", p)
        self.btn_filter_blocked.update_appearance(self.active_filter == "blocked", p)

        # Empty State Panel
        self.empty_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {p.bg_surface};
                border: none;
                border-radius: 12px;
            }}
        """)
        self.lbl_empty_title.setStyleSheet(f"color: {p.text_primary}; background: transparent; font-size: 14px; font-weight: 700;")
        self.lbl_empty_hint.setStyleSheet(f"color: {p.text_secondary}; background: transparent; font-size: 11.5px;")
        self.btn_clear_filter.setStyleSheet(primary_compact_btn)

        # Cards
        for card in self.card_widgets.values():
            card.apply_palette(p)

        # Settings Section labels
        sec_style = f"color: {p.text_secondary}; background: transparent; font-size: 10.5px; font-weight: 700; letter-spacing: 0.7px; padding-left: 2px;"
        for sl in [self.lbl_sec_theme, self.lbl_sec_prefs, self.lbl_sec_access]:
            sl.setStyleSheet(sec_style)

        for k, tb in self.theme_buttons.items():
            tb.update_appearance(k == self.settings.theme, p)

        row_title_style = f"color: {p.text_primary}; background: transparent; font-size: 13px; font-weight: 600;"
        row_sub_style = f"color: {p.text_secondary}; background: transparent; font-size: 11px;"
        for lt in [self.lbl_pause, self.lbl_auto_up, self.lbl_tray, self.lbl_up_status_title, self.lbl_access_status, self.lbl_backup_title]:
            lt.setStyleSheet(row_title_style)
        for ls in [self.lbl_pause_sub, self.lbl_auto_up_sub, self.lbl_tray_sub, self.lbl_up_status_sub, self.lbl_access_sub]:
            ls.setStyleSheet(row_sub_style)

        self.sw_pause.set_palette(p)
        self.sw_auto_update.set_palette(p)
        self.sw_tray.set_palette(p)

        self.btn_more_options.setStyleSheet(f"""
            QPushButton {{
                background-color: {p.bg_surface};
                color: {p.text_primary};
                border: none;
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 12.5px;
                font-weight: 600;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {p.bg_surface_hover};
            }}
        """)

        self.btn_export_rules.setStyleSheet(secondary_btn)
        self.btn_import_rules.setStyleSheet(secondary_btn)
        self.btn_check_update.setStyleSheet(secondary_btn)
        self.btn_view_release.setStyleSheet(secondary_btn)
        self.btn_open_wf.setStyleSheet(secondary_btn)
        self.btn_temp_admin_settings.setStyleSheet(secondary_btn)
        self.btn_download_update.setStyleSheet(primary_btn)
        self.btn_restore_all.setStyleSheet(ghost_destructive_btn)

        link_row_style = f"""
            QPushButton {{
                background-color: transparent;
                color: {p.text_primary};
                border: none;
                border-radius: 7px;
                padding: 8px 10px;
                font-size: 12.5px;
                font-weight: 500;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {p.bg_surface_hover};
                color: {p.accent};
            }}
        """
        for lb in [self.btn_whats_new, self.btn_downloads, self.btn_about, self.btn_terms, self.btn_privacy, self.btn_github]:
            lb.setStyleSheet(link_row_style)

        self.update_progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: {p.border};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {p.accent};
                border-radius: 3px;
            }}
        """)

    # --------------------------------------------------------------------------
    # Toast Notifications
    # --------------------------------------------------------------------------
    def show_toast(self, message: str, kind: str = "info", duration_ms: int = 2600):
        p = self.palette
        if kind == "success":
            fg, bg = p.green, p.green_bg
        elif kind == "error":
            fg, bg = p.red, p.red_bg
        else:
            fg, bg = p.text_primary, p.bg_surface

        self.toast_label.setText(message)
        self.toast_label.setStyleSheet(f"""
            QLabel {{
                background-color: {bg};
                color: {fg};
                border: none;
                border-radius: 10px;
                font-size: 11.5px;
                font-weight: 600;
                padding: 0px 14px;
            }}
        """)
        self.toast_label.show()
        self._toast_timer.start(duration_ms)

    # --------------------------------------------------------------------------
    # Access Mode & System Installation Handlers
    # --------------------------------------------------------------------------
    def _refresh_access_ui(self, p: Optional[ThemePalette] = None):
        p = p or self.palette
        mode = service_client.get_access_mode()
        is_installed = installer_utils.is_app_installed_in_system()
        is_frozen = getattr(sys, "frozen", False)

        prim_s = getattr(self, "_btn_primary_style", "")
        sec_s = getattr(self, "_btn_secondary_style", "")
        ghost_s = getattr(self, "_btn_ghost_destructive_style", "")

        if mode == "service":
            badge_text = "✓ Service"
            badge_tip = "Permanent Windows background service active (zero UAC prompts)"
            b_col, b_bg = p.green, p.green_bg
            self.banner_admin.hide()
            self.lbl_access_status.setText("✓ Permanent Service Active (No UAC)")
            self.btn_toggle_service.setText("Remove Background Service")
            if ghost_s:
                self.btn_toggle_service.setStyleSheet(ghost_s)
            self.btn_temp_admin_settings.hide()
        elif mode == "admin":
            badge_text = "⚡ Admin"
            badge_tip = "Temporary Administrator session active. Enable Background Service for zero-UAC launches."
            b_col, b_bg = p.amber, p.amber_bg
            self.banner_admin.hide()
            self.lbl_access_status.setText("⚡ Temporary Session Admin Active")
            self.btn_toggle_service.setText("Switch to Permanent Service (No UAC)")
            if prim_s:
                self.btn_toggle_service.setStyleSheet(prim_s)
            self.btn_temp_admin_settings.hide()
        else:
            badge_text = "○ Standard"
            badge_tip = "Standard mode. Enable Permanent Service or Temp Admin to modify rules."
            b_col, b_bg = p.amber, p.amber_bg
            self.banner_admin.show()
            self.lbl_access_status.setText("○ Standard Mode (No Privileges)")
            self.btn_toggle_service.setText("Enable Permanent Service (No UAC)")
            if prim_s:
                self.btn_toggle_service.setStyleSheet(prim_s)
            self.btn_temp_admin_settings.show()

        install_state = (
            "Installed in Program Files & Windows Settings."
            if is_installed
            else "Running in portable mode (not registered in Windows Installed Apps)."
        )
        self.lbl_access_sub.setText(install_state)

        if is_installed:
            self.btn_install_system.setText("Uninstall AppNetBlocker")
            if ghost_s:
                self.btn_install_system.setStyleSheet(ghost_s)
            self.btn_install_system.show()
        elif is_frozen:
            self.btn_install_system.setText("Install to Program Files")
            if sec_s:
                self.btn_install_system.setStyleSheet(sec_s)
            self.btn_install_system.show()
        else:
            self.btn_install_system.hide()

        self.badge_admin.setText(badge_text)
        self.badge_admin.setToolTip(badge_tip)
        self.badge_admin.setStyleSheet(f"""
            QLabel {{
                color: {b_col};
                background: {b_bg};
                border: none;
                border-radius: 9px;
                padding: 2px 8px;
                font-size: 10px;
                font-weight: 700;
            }}
        """)

    def _enable_permanent_service(self):
        if elevation.is_admin():
            ok, msg = service_client.install_and_start_service()
        else:
            ok = elevation.run_elevated_action("--install-service", wait=True)
            msg = (
                "Permanent background service enabled. No more UAC prompts!"
                if ok
                else "Service setup was cancelled or failed."
            )
        self.settings.permission_mode_chosen = True
        if ok:
            self.settings.preferred_access_mode = "service"
        settings_manager.save_settings(self.settings)
        self._refresh_access_ui()
        self.show_toast(msg, kind="success" if ok else "error")

    def _remove_permanent_service(self):
        if elevation.is_admin():
            ok, msg = service_client.stop_and_remove_service()
        else:
            ok = elevation.run_elevated_action("--remove-service", wait=True)
            msg = "Background service removed." if ok else "Service removal was cancelled."
        if ok:
            self.settings.preferred_access_mode = "temporary"
            settings_manager.save_settings(self.settings)
        self._refresh_access_ui()
        self.show_toast(msg, kind="success" if ok else "error")

    def _on_toggle_service_clicked(self):
        if service_client.is_service_available() or service_client.is_service_installed():
            self._remove_permanent_service()
        else:
            self._enable_permanent_service()

    def _on_install_or_uninstall_clicked(self):
        if installer_utils.is_app_installed_in_system():
            ok = elevation.run_elevated_action("--uninstall", wait=False)
            if ok:
                QApplication.quit()
        else:
            ok = elevation.run_elevated_action("--install-app-perm", wait=True)
            self._refresh_access_ui()
            if ok:
                self.show_toast("Installed cleanly to Program Files & Windows Settings.", kind="success")
            else:
                self.show_toast("Installation was cancelled or failed.", kind="error")

    def _prompt_access_setup(self, is_first_run: bool = False):
        can_offer_install = getattr(sys, "frozen", False) and not installer_utils.is_app_installed_in_system()
        dlg = AccessSetupDialog(self.palette, show_install_option=can_offer_install, parent=self)
        res = dlg.exec()

        self.settings.permission_mode_chosen = True
        if res != QDialog.DialogCode.Accepted:
            settings_manager.save_settings(self.settings)
            return

        if dlg.selected_mode == "service":
            if dlg.should_install_app:
                self.settings.preferred_access_mode = "service"
                settings_manager.save_settings(self.settings)
                ok = elevation.run_elevated_action("--install-app-perm", wait=True)
                self._refresh_access_ui()
                if ok:
                    self.show_toast("Installed permanently with zero-UAC service.", kind="success")
                elif not is_first_run:
                    self.show_toast("Permanent setup cancelled.", kind="error")
            else:
                self._enable_permanent_service()
        else:
            self.settings.preferred_access_mode = "temporary"
            settings_manager.save_settings(self.settings)
            elevation.elevate_and_relaunch("--temporary-admin")

    # --------------------------------------------------------------------------
    # Preferences, Updates & Legal Handlers
    # --------------------------------------------------------------------------
    def _on_auto_update_toggled(self, checked: bool):
        self.settings.auto_check_updates = checked
        settings_manager.save_settings(self.settings)

    def _on_tray_toggled(self, checked: bool):
        self.settings.minimize_to_tray = checked
        settings_manager.save_settings(self.settings)
        if self.tray_icon:
            if checked:
                self.tray_icon.show()
            else:
                self.tray_icon.hide()

    def _open_doc(self, title: str, content: str):
        dlg = DocumentDialog(title, content, self.palette, self)
        dlg.exec()

    def _inspect_app_details(self, app: AppInfo):
        live_conns = network_monitor.get_app_live_connections(
            exe_path=app.exe_path,
            package_family=app.package_family,
            companion_exes=getattr(app, "companion_exes", []),
            pwa_app_id=getattr(app, "pwa_app_id", ""),
        )
        lines = [
            f"Application: {app.name}",
            f"Status: {'Blocked' if app.is_blocked else 'Active (Allowed)'}",
            f"Discovery Source: {app.source}",
            f"Executable: {app.exe_path or 'None (Windows Store / Hosted PWA)'}",
            f"Package Family: {app.package_family or 'N/A'}",
            f"PWA App ID: {app.pwa_app_id or 'N/A'}",
            f"\nLive Network Sockets ({len(live_conns)}):",
        ]
        if live_conns:
            for c in live_conns:
                lines.append(f"  - [{c.protocol}] {c.local_addr} -> {c.remote_addr} ({c.state}, PID {c.pid})")
        else:
            lines.append("  - No active TCP/UDP sockets detected right now.")

        lines.append(f"\nCompanion Binaries ({len(app.companion_exes)}):")
        for ce in app.companion_exes:
            lines.append(f"  - {ce}")
        lines.append(f"\nAssociated Endpoints / Domains ({len(app.domains)}):")
        for dom in app.domains:
            lines.append(f"  - {dom}")
        dlg = DocumentDialog(f"Rule & Connection Inspector — {app.name}", "\n".join(lines), self.palette, self)
        dlg.exec()

    def _on_pause_toggled(self, should_pause: bool):
        if should_pause == self.settings.firewall_paused and len(self.settings.paused_snapshot) > 0:
            return
        if should_pause:
            blocked_apps = [a for a in self.apps if a.is_blocked]
            if not blocked_apps:
                self.sw_pause.setChecked(False, animated=True)
                self.show_toast("No blocked apps to pause.", kind="info")
                return
            snapshot = [
                {
                    "id": a.id,
                    "name": a.name,
                    "exe_path": a.exe_path,
                    "package_family": a.package_family,
                    "domains": list(getattr(a, "domains", []) or []),
                    "companion_exes": list(getattr(a, "companion_exes", []) or []),
                    "pwa_app_id": getattr(a, "pwa_app_id", ""),
                }
                for a in blocked_apps
            ]
            ok, msg = firewall.unblock_all_managed()
            if not ok:
                self.sw_pause.setChecked(False, animated=True)
                self.show_toast(msg, kind="error")
                return
            self.settings.firewall_paused = True
            self.settings.paused_snapshot = snapshot
            settings_manager.save_settings(self.settings)
            self.banner_paused.show()
            self.sw_pause.setChecked(True, animated=True)
            if hasattr(self, "act_tray_pause"):
                self.act_tray_pause.setText("Resume All Blocking")
            self.show_toast(f"Paused {len(snapshot)} blocked app rules.", kind="info")
            self.trigger_refresh()
        else:
            snapshot = list(self.settings.paused_snapshot or [])
            reblocked = 0
            for item in snapshot:
                ok, _ = firewall.block_app(
                    exe_path=item.get("exe_path", ""),
                    package_family=item.get("package_family", ""),
                    app_name=item.get("name", ""),
                    domains=item.get("domains", []),
                    companion_exes=item.get("companion_exes", []),
                    pwa_app_id=item.get("pwa_app_id", ""),
                )
                if ok:
                    reblocked += 1
            self.settings.firewall_paused = False
            self.settings.paused_snapshot = []
            settings_manager.save_settings(self.settings)
            self.banner_paused.hide()
            self.sw_pause.setChecked(False, animated=True)
            if hasattr(self, "act_tray_pause"):
                self.act_tray_pause.setText("Pause All Blocking")
            self.show_toast(f"Resumed firewall blocks ({reblocked} apps).", kind="success")
            self.trigger_refresh()

    def _on_export_rules(self):
        blocked_items = [
            {
                "name": a.name,
                "exe_path": a.exe_path,
                "package_family": a.package_family,
                "domains": list(getattr(a, "domains", []) or []),
                "companion_exes": list(getattr(a, "companion_exes", []) or []),
                "pwa_app_id": getattr(a, "pwa_app_id", ""),
            }
            for a in self.apps
            if a.is_blocked
        ]
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Export Firewall Rules Profile",
            os.path.join(os.path.expanduser("~"), "Desktop", f"AppNetBlocker-Profile-v{APP_VERSION}.json"),
            "JSON Profile (*.json)",
        )
        if not dest:
            return
        try:
            payload = {"app": APP_NAME, "version": APP_VERSION, "blocked_apps": blocked_items}
            with open(dest, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            self.show_toast(f"Exported {len(blocked_items)} rules cleanly.", kind="success")
        except Exception as e:
            self.show_toast(f"Export failed: {e}", kind="error")

    def _on_import_rules(self):
        src, _ = QFileDialog.getOpenFileName(
            self,
            "Import Firewall Rules Profile",
            os.path.expanduser("~"),
            "JSON Profile (*.json)",
        )
        if not src or not os.path.exists(src):
            return
        try:
            with open(src, "r", encoding="utf-8") as f:
                raw = json.load(f)
            entries = raw.get("blocked_apps", []) if isinstance(raw, dict) else []
            applied = 0
            for item in entries:
                if not isinstance(item, dict):
                    continue
                ok, _ = firewall.block_app(
                    exe_path=item.get("exe_path", ""),
                    package_family=item.get("package_family", ""),
                    app_name=item.get("name", ""),
                    domains=item.get("domains", []),
                    companion_exes=item.get("companion_exes", []),
                    pwa_app_id=item.get("pwa_app_id", ""),
                )
                if ok:
                    applied += 1
            self.show_toast(f"Imported & applied {applied}/{len(entries)} rules.", kind="success")
            self.trigger_refresh()
        except Exception as e:
            self.show_toast(f"Import failed: {e}", kind="error")

    def check_for_updates(self, silent: bool = False):
        if not silent:
            self.btn_check_update.setEnabled(False)
            self.lbl_up_status_sub.setText("Checking GitHub Releases...")
        worker = UpdateCheckWorker()
        worker.check_complete.connect(lambda info: self._on_update_checked(info, silent))
        self.active_workers.append(worker)
        worker.start()

    def _on_update_checked(self, info: UpdateInfo, silent: bool):
        self.btn_check_update.setEnabled(True)
        self.latest_update_info = info

        if info.error:
            self.lbl_up_status_sub.setText(info.error)
            if not silent:
                self.show_toast(info.error, kind="error")
            return

        if info.has_update:
            self.lbl_up_status_sub.setText(f"New release available: v{info.latest_version}")
            self.update_action_row.show()
            self.lbl_update_banner.setText(f"AppNetBlocker v{info.latest_version} is available.")
            self.banner_update.show()
            if not silent:
                self.show_toast(f"Update v{info.latest_version} found!", kind="success")
        else:
            self.lbl_up_status_sub.setText(f"Up to date (latest: v{info.latest_version})")
            self.update_action_row.hide()
            self.banner_update.hide()
            if not silent:
                self.show_toast(f"You are on the latest version (v{APP_VERSION}).", kind="success")

    def _on_view_release_notes(self):
        info = self.latest_update_info
        if info and info.release_notes:
            self._open_doc(f"Release Notes — v{info.latest_version}", info.release_notes)
        else:
            QDesktopServices.openUrl(QUrl(info.release_url if info else GITHUB_RELEASES_URL))

    def _on_download_update(self):
        if not self.latest_update_info or not self.latest_update_info.download_url:
            QDesktopServices.openUrl(QUrl(GITHUB_RELEASES_URL))
            return

        downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        asset_name = self.latest_update_info.asset_name or f"AppNetBlocker-v{self.latest_update_info.latest_version}.exe"
        dest = os.path.join(downloads_dir, asset_name)

        self.btn_download_update.setEnabled(False)
        self.update_progress.setValue(0)
        self.update_progress.show()

        worker = UpdateDownloadWorker(self.latest_update_info.download_url, dest)
        worker.progress.connect(self.update_progress.setValue)
        worker.download_complete.connect(self._on_download_complete)
        self.active_workers.append(worker)
        worker.start()

    def _on_download_complete(self, success: bool, result: str):
        self.btn_download_update.setEnabled(True)
        if success:
            self.lbl_up_status_sub.setText(f"Downloaded to {result}")
            self.show_toast("Update downloaded to Downloads folder.", kind="success", duration_ms=3500)
            subprocess.Popen(["explorer", "/select,", os.path.normpath(result)])
        else:
            self.update_progress.hide()
            self.show_toast(f"Download failed: {result}", kind="error")

    def _on_restore_all_clicked(self):
        if self.settings.confirm_restore_all:
            if not self._themed_confirm(
                "Restore All Network Access",
                "This removes all AppNetBlocker firewall rules and managed host blocks, restoring internet access to all apps. Continue?",
            ):
                return

        self.btn_restore_all.setEnabled(False)
        worker = RestoreAllWorker()
        worker.finished_restore.connect(self._on_restore_all_finished)
        self.active_workers.append(worker)
        worker.start()

    def _on_restore_all_finished(self, ok: bool, msg: str):
        self.btn_restore_all.setEnabled(True)
        if ok:
            self.show_toast(msg, kind="success")
            self.trigger_refresh()
        else:
            self.show_toast(msg, kind="error")

    # --------------------------------------------------------------------------
    # Application Scanning & Synchronization
    # --------------------------------------------------------------------------
    def trigger_refresh(self):
        self.subtitle_label.setText("Synchronizing firewall rules...")
        self.btn_refresh.setEnabled(False)

        worker = ScanWorker()
        worker.scan_complete.connect(self._on_scan_complete)
        worker.scan_failed.connect(self._on_scan_failed)
        self.active_workers.append(worker)
        worker.start()

    def _on_scan_complete(self, apps: List[AppInfo], sync_data: dict):
        self.apps = apps
        self.btn_refresh.setEnabled(True)
        self._rebuild_cards()
        self._update_counts()

    def _on_scan_failed(self, error: str):
        self.subtitle_label.setText("Scan failed")
        self.btn_refresh.setEnabled(True)
        self.show_toast(f"Scan error: {error}", kind="error")

    def _rebuild_cards(self):
        for card in self.card_widgets.values():
            card.setParent(None)
            card.deleteLater()
        self.card_widgets.clear()

        for app in self.apps:
            card = AppCard(app, self.palette, parent=self.list_container)
            card.toggle_requested.connect(self._on_card_toggle_requested)
            card.inspect_requested.connect(self._inspect_app_details)
            self.card_widgets[app.id] = card
            self.cards_layout.insertWidget(self.cards_layout.count() - 2, card)

        self._apply_filters()

    def _update_counts(self):
        total = len(self.apps)
        blocked = sum(1 for a in self.apps if a.is_blocked)
        active = total - blocked

        self.btn_filter_all.setText(f"All ({total})")
        self.btn_filter_active.setText(f"Active ({active})")
        self.btn_filter_blocked.setText(f"Blocked ({blocked})")
        self.subtitle_label.setText(f"{total} apps  |  {blocked} blocked")

    # --------------------------------------------------------------------------
    # Filtering & Real-time Search
    # --------------------------------------------------------------------------
    def _set_filter(self, filter_mode: str):
        self.active_filter = filter_mode
        self.btn_filter_all.update_appearance(filter_mode == "all", self.palette)
        self.btn_filter_active.update_appearance(filter_mode == "active", self.palette)
        self.btn_filter_blocked.update_appearance(filter_mode == "blocked", self.palette)
        self._apply_filters()

    def _on_search_changed(self, text: str):
        self.search_query = text.strip().lower()
        self._apply_filters()

    def _reset_filters(self):
        self.search_input.clear()
        self._set_filter("all")

    def _apply_filters(self):
        query = self.search_query
        f_mode = self.active_filter
        visible_count = 0

        for app in self.apps:
            card = self.card_widgets.get(app.id)
            if not card:
                continue

            matches_state = True
            if f_mode == "active" and app.is_blocked:
                matches_state = False
            elif f_mode == "blocked" and not app.is_blocked:
                matches_state = False

            matches_search = True
            if query:
                matches_search = (
                    query in app.name.lower()
                    or query in app.exe_path.lower()
                    or query in app.package_family.lower()
                    or query in app.publisher.lower()
                    or any(query in d.lower() for d in app.domains)
                )

            is_visible = matches_state and matches_search
            card.setVisible(is_visible)
            if is_visible:
                visible_count += 1

        show_empty = visible_count == 0 and len(self.apps) > 0
        self.empty_panel.setVisible(show_empty)
        if show_empty:
            if query:
                self.lbl_empty_title.setText(f'No apps match "{self.search_input.text().strip()}"')
                self.lbl_empty_hint.setText("Try another name or clear your search filter.")
            elif f_mode == "blocked":
                self.lbl_empty_title.setText("No blocked applications yet")
                self.lbl_empty_hint.setText("Toggle any app switch off on the All tab to isolate its internet access.")
            else:
                self.lbl_empty_title.setText("No active applications shown")
                self.lbl_empty_hint.setText("Switch to All to see every installed application.")

    # --------------------------------------------------------------------------
    # Firewall Action Handling
    # --------------------------------------------------------------------------
    def _on_card_toggle_requested(self, app_info: AppInfo, should_block: bool):
        self._update_counts()

        worker = ToggleWorker(app_info, should_block)
        worker.toggle_finished.connect(self._on_toggle_finished)
        self.active_workers.append(worker)
        worker.start()

    def _on_toggle_finished(self, app_id: str, target_blocked: bool, success: bool, msg: str):
        card = self.card_widgets.get(app_id)
        if not success and card:
            card.revert_toggle(is_blocked=not target_blocked)
            self._update_counts()
            self.show_toast(msg, kind="error")
            err_l = msg.lower()
            if any(tok in err_l for tok in ("elevation", "administrator", "service", "denied")):
                self._prompt_access_setup(is_first_run=False)
        elif success and card:
            state_txt = "blocked" if target_blocked else "restored"
            self.show_toast(f"{card.app_info.name} internet {state_txt}.", kind="success")

    # --------------------------------------------------------------------------
    # Custom Executable Addition
    # --------------------------------------------------------------------------
    def _on_add_custom_exe(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Executable to Manage",
            "C:\\",
            "Executable Files (*.exe)",
        )
        if not file_path or not os.path.exists(file_path):
            return

        norm_path = os.path.normcase(os.path.abspath(file_path))
        existing = [a for a in self.apps if a.id == norm_path]
        if existing:
            self.search_input.setText(existing[0].name)
            return

        base_name = os.path.splitext(os.path.basename(file_path))[0]
        new_app = AppInfo(
            id=norm_path,
            name=base_name.capitalize(),
            exe_path=file_path,
            icon_source=file_path,
            is_blocked=firewall.is_app_blocked(file_path),
            source="Manual",
        )

        self.apps.insert(0, new_app)
        card = AppCard(new_app, self.palette, parent=self.list_container)
        card.toggle_requested.connect(self._on_card_toggle_requested)
        card.inspect_requested.connect(self._inspect_app_details)
        self.card_widgets[new_app.id] = card
        self.cards_layout.insertWidget(0, card)

        self._update_counts()
        self._apply_filters()
        self.show_toast(f"Added {new_app.name}", kind="info")
