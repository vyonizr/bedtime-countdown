#!/usr/bin/env python3

import os
import subprocess
import sys
import winreg
from datetime import datetime, timedelta
from datetime import time as dt_time

# =====================================================================
#  Windows startup helpers
# =====================================================================

_STARTUP_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_APP_NAME = "BedtimeCountdown"


def _pythonw() -> str:
    """Return path to pythonw.exe alongside the current interpreter."""
    return os.path.join(os.path.dirname(sys.executable), "pythonw.exe")


def _startup_command() -> str:
    pw = _pythonw()
    exe = pw if os.path.exists(pw) else sys.executable
    return f'"{exe}" "{os.path.abspath(__file__)}"'


def is_startup_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STARTUP_REG_KEY) as key:
            value, _ = winreg.QueryValueEx(key, _STARTUP_APP_NAME)
            return value == _startup_command()
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> None:
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, _STARTUP_REG_KEY, 0, winreg.KEY_SET_VALUE
    ) as key:
        if enabled:
            winreg.SetValueEx(
                key, _STARTUP_APP_NAME, 0, winreg.REG_SZ, _startup_command()
            )
        else:
            try:
                winreg.DeleteValue(key, _STARTUP_APP_NAME)
            except FileNotFoundError:
                pass


from PyQt5.QtCore import QRect, QSettings, Qt, QTime, QTimer
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMenu,
    QSystemTrayIcon,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

# =====================================================================
#  Countdown Widget
# =====================================================================


class BedtimeCountdownWidget(QWidget):
    """Frameless, always-on-top, semi-transparent countdown display."""

    # --- Layout -------------------------------------------------------
    WIDGET_WIDTH = 120
    WIDGET_WIDTH_SECONDS = 155
    WIDGET_HEIGHT = 62
    MARGIN = 20
    BORDER_RADIUS = 6

    # --- Colours ------------------------------------------------------
    NORMAL_COLOR = QColor("#000000")
    WARNING_COLOR = QColor("#FFB300")
    EXPIRED_COLOR = QColor("#FF0000")
    BG_COLOR = QColor(255, 255, 255, 180)  # white, alpha ≈ 180

    # --- Behaviour ----------------------------------------------------
    WARNING_THRESHOLD_MINUTES = 30
    TIMER_INTERVAL_MS = 1000

    # --- Font ---------------------------------------------------------
    FONT_FAMILY = "Segoe UI"
    FONT_SIZE = 16
    LABEL_FONT_SIZE = 8
    LABEL_TEXT = "Sleep in"
    LABEL_COLOR = QColor("#777777")

    # ------------------------------------------------------------------
    #  Construction
    # ------------------------------------------------------------------

    def __init__(self, settings: QSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.bedtime = self._load_bedtime()
        self.show_seconds = self._load_show_seconds()

        # Internal display state
        self._drag_offset = None
        self._display_text = "0:00"
        self._current_color = self.NORMAL_COLOR

        self._font = QFont(self.FONT_FAMILY, self.FONT_SIZE)
        self._font.setBold(True)
        self._label_font = QFont(self.FONT_FAMILY, self.LABEL_FONT_SIZE)

        self._setup_window()
        self._apply_size()
        self._position_widget()
        self._setup_timer()
        self._update_display()

    def _setup_window(self):
        """Frameless · always-on-top · no taskbar entry · translucent."""
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool  # keeps it out of the taskbar
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def _apply_size(self):
        """Resize the widget based on whether seconds are shown."""
        width = self.WIDGET_WIDTH_SECONDS if self.show_seconds else self.WIDGET_WIDTH
        self.setFixedSize(width, self.WIDGET_HEIGHT)

    def _position_widget(self):
        """Restore saved position, or default to bottom-right with 20 px margin."""
        saved_x = self.settings.value("pos_x", None, type=int)
        saved_y = self.settings.value("pos_y", None, type=int)

        if saved_x is not None and saved_y is not None:
            self.move(saved_x, saved_y)
            return

        screen = QApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        x = geo.right() - self.WIDGET_WIDTH - self.MARGIN
        y = geo.bottom() - self.WIDGET_HEIGHT - self.MARGIN
        self.move(x, y)

    def _setup_timer(self):
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_display)
        self._timer.start(self.TIMER_INTERVAL_MS)

    # ------------------------------------------------------------------
    #  Settings I/O
    # ------------------------------------------------------------------

    def _load_bedtime(self) -> dt_time:
        """Read bedtime from QSettings; default 23:00."""
        time_str = self.settings.value("bedtime", "23:00", type=str)
        try:
            h, m = map(int, time_str.split(":"))
            return dt_time(h, m)
        except (ValueError, AttributeError):
            return dt_time(23, 0)

    def _load_show_seconds(self) -> bool:
        """Read show_seconds from QSettings; default False."""
        return self.settings.value("show_seconds", False, type=bool)

    def set_bedtime(self, bedtime: dt_time):
        """Persist and apply a new bedtime."""
        self.bedtime = bedtime
        self.settings.setValue("bedtime", f"{bedtime.hour:02d}:{bedtime.minute:02d}")
        self._update_display()

    def set_show_seconds(self, value: bool):
        """Persist and apply the show_seconds preference."""
        self.show_seconds = value
        self.settings.setValue("show_seconds", value)
        self._apply_size()
        self._position_widget()
        self._update_display()

    # ------------------------------------------------------------------
    #  Countdown logic
    # ------------------------------------------------------------------

    def _get_remaining(self):
        """
        Returns (timedelta, is_expired).

        At / past bedtime → (0, True)
        Before bedtime    → (bedtime_today − now, False)

        Midnight reset works naturally: once the calendar day rolls over,
        ``bedtime_today`` is recalculated for the *new* day, so the
        countdown restarts automatically.
        """
        now = datetime.now()
        bedtime_today = datetime.combine(now.date(), self.bedtime)

        if now < bedtime_today:
            return bedtime_today - now, False
        return timedelta(0), True

    def _update_display(self):
        """Recompute remaining time, choose colour, trigger repaint."""
        remaining, expired = self._get_remaining()

        total_seconds = int(remaining.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        if expired:
            self._display_text = "0:00:00" if self.show_seconds else "0:00"
            self._current_color = self.EXPIRED_COLOR
        else:
            if self.show_seconds:
                self._display_text = f"{hours}:{minutes:02d}:{seconds:02d}"
            else:
                self._display_text = f"{hours}:{minutes:02d}"
            if total_seconds < self.WARNING_THRESHOLD_MINUTES * 60:
                self._current_color = self.WARNING_COLOR  # amber
            else:
                self._current_color = self.NORMAL_COLOR  # black

        self.update()  # schedule paintEvent

    # ------------------------------------------------------------------
    #  Painting
    # ------------------------------------------------------------------

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        # Translucent rounded-rect background
        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(
            0, 0, rect.width(), rect.height(), self.BORDER_RADIUS, self.BORDER_RADIUS
        )
        painter.fillPath(path, self.BG_COLOR)

        # "Sleep in" label — upper quarter
        label_rect = rect.adjusted(0, 6, 0, -rect.height() // 2)
        painter.setFont(self._label_font)
        painter.setPen(QPen(self.LABEL_COLOR))
        painter.drawText(label_rect, Qt.AlignHCenter | Qt.AlignVCenter, self.LABEL_TEXT)

        # Countdown — lower portion
        time_rect = rect.adjusted(0, rect.height() // 3, 0, 0)
        painter.setFont(self._font)
        painter.setPen(QPen(self._current_color))
        painter.drawText(
            time_rect, Qt.AlignHCenter | Qt.AlignVCenter, self._display_text
        )

        painter.end()

    # ------------------------------------------------------------------
    #  Optional drag (F2.5)
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self._drag_offset is not None:
            pos = self.frameGeometry().topLeft()
            self.settings.setValue("pos_x", pos.x())
            self.settings.setValue("pos_y", pos.y())
        self._drag_offset = None
        event.accept()


# =====================================================================
#  Settings Dialog
# =====================================================================


class SettingsDialog(QDialog):
    """Modal dialog with a time picker, show-seconds toggle, and startup toggle."""

    def __init__(
        self,
        current_bedtime: dt_time,
        show_seconds: bool,
        run_on_startup: bool,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Bedtime Settings")
        self.setFixedSize(300, 220)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Set your target bedtime:"))

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setTime(QTime(current_bedtime.hour, current_bedtime.minute))

        self.seconds_checkbox = QCheckBox("Show seconds (h:mm:ss)")
        self.seconds_checkbox.setChecked(show_seconds)

        self.startup_checkbox = QCheckBox("Run on startup")
        self.startup_checkbox.setChecked(run_on_startup)

        form = QFormLayout()
        form.addRow("Bedtime:", self.time_edit)
        form.addRow("Format:", self.seconds_checkbox)
        form.addRow("System:", self.startup_checkbox)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_bedtime(self) -> dt_time:
        t = self.time_edit.time()
        return dt_time(t.hour(), t.minute())

    def get_show_seconds(self) -> bool:
        return self.seconds_checkbox.isChecked()

    def get_run_on_startup(self) -> bool:
        return self.startup_checkbox.isChecked()


# =====================================================================
#  Application (tray + widget orchestration)
# =====================================================================


class BedtimeApp:
    """Wires together the system-tray icon and the countdown widget."""

    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setApplicationName("BedtimeCountdown")
        self.app.setOrganizationName("BedtimeCountdown")
        self.app.setQuitOnLastWindowClosed(False)  # survive in tray

        self.settings = QSettings("BedtimeCountdown", "BedtimeCountdown")

        self._setup_tray()
        self._setup_widget()

    # ------------------------------------------------------------------
    #  Tray icon
    # ------------------------------------------------------------------

    def _create_clock_icon(self) -> QIcon:
        """Draw a simple clock-face icon at runtime (fallback)."""
        size = 64
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)

        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)

        # Face
        p.setBrush(QBrush(QColor(245, 245, 245)))
        p.setPen(QPen(QColor(60, 60, 60), 2))
        p.drawEllipse(6, 6, size - 12, size - 12)

        # Hour markers (12 · 3 · 6 · 9)
        cx = cy = size // 2
        p.setPen(QPen(QColor(60, 60, 60), 2))
        p.drawLine(cx, 10, cx, 14)
        p.drawLine(size - 10, cy, size - 14, cy)
        p.drawLine(cx, size - 10, cx, size - 14)
        p.drawLine(10, cy, 14, cy)

        # Hands — classic 10:10
        p.setPen(QPen(QColor(60, 60, 60), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(cx, cy, cx - 9, cy - 9)  # hour hand
        p.drawLine(cx, cy, cx + 9, cy - 9)  # minute hand

        # Centre dot
        p.setBrush(QBrush(QColor(60, 60, 60)))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - 3, cy - 3, 6, 6)

        p.end()
        return QIcon(pm)

    def _load_icon(self) -> QIcon:
        """Try sleep_icon.png / .ico, else generate a clock icon."""
        app_dir = os.path.dirname(os.path.abspath(__file__))
        for fname in ("sleep_icon.png", "sleep_icon.ico"):
            path = os.path.join(app_dir, fname)
            if os.path.exists(path):
                icon = QIcon(path)
                if not icon.isNull():
                    return icon
        return self._create_clock_icon()

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self.app)
        self.tray.setIcon(self._load_icon())
        self.tray.setToolTip("Bedtime Countdown — double-click to toggle")

        menu = QMenu()

        act_settings = QAction("Settings…", menu)
        act_settings.triggered.connect(self._open_settings)
        menu.addAction(act_settings)

        menu.addSeparator()

        act_exit = QAction("Exit", menu)
        act_exit.triggered.connect(self._quit)
        menu.addAction(act_exit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    # ------------------------------------------------------------------
    #  Tray callbacks
    # ------------------------------------------------------------------

    def _on_tray_activated(self, reason):
        """Double-click toggles widget visibility (F3.2)."""
        if reason == QSystemTrayIcon.DoubleClick:
            self.widget.hide() if self.widget.isVisible() else self.widget.show()

    # ------------------------------------------------------------------
    #  Widget
    # ------------------------------------------------------------------

    def _setup_widget(self):
        self.widget = BedtimeCountdownWidget(self.settings)
        self.widget.show()  # F5.3 — start visible

    # ------------------------------------------------------------------
    #  Settings dialog
    # ------------------------------------------------------------------

    def _open_settings(self):
        dialog = SettingsDialog(
            self.widget.bedtime,
            self.widget.show_seconds,
            is_startup_enabled(),
        )

        # Centre on screen
        screen = QApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            dialog.move(
                g.center().x() - dialog.width() // 2,
                g.center().y() - dialog.height() // 2,
            )

        if dialog.exec_() == QDialog.Accepted:
            self.widget.set_bedtime(dialog.get_bedtime())
            self.widget.set_show_seconds(dialog.get_show_seconds())
            set_startup_enabled(dialog.get_run_on_startup())

    # ------------------------------------------------------------------
    #  Lifecycle
    # ------------------------------------------------------------------

    def _quit(self):
        self.tray.hide()
        self.app.quit()

    def run(self) -> int:
        return self.app.exec_()


# =====================================================================
#  Entry point
# =====================================================================


def main():
    # If launched from a console (python.exe), re-spawn under pythonw.exe so the
    # widget keeps running after the terminal is closed.
    if os.path.basename(sys.executable).lower() == "python.exe":
        pw = _pythonw()
        if os.path.exists(pw):
            subprocess.Popen(
                [pw, os.path.abspath(__file__)] + sys.argv[1:],
                creationflags=subprocess.DETACHED_PROCESS
                | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
            )
            sys.exit(0)

    app = BedtimeApp()
    sys.exit(app.run())


if __name__ == "__main__":
    main()
