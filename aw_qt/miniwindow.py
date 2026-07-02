import logging
import json
import time
from typing import Optional

from PyQt6 import QtCore, QtGui
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
)
from PyQt6.QtCore import Qt, QTimer

from urllib.request import urlopen
from urllib.error import URLError

logger = logging.getLogger(__name__)


class MiniWindow(QWidget):
    def __init__(self, root_url: str, parent=None):
        super().__init__(parent)
        self.root_url = root_url
        self.setWindowTitle("ActivityWatch")
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setFixedSize(280, 160)
        self.setStyleSheet(
            "QWidget { background-color: #2c2c2c; color: #eee; border-radius: 8px; }"
            "QPushButton { background-color: #444; color: #eee; border: none; "
            "border-radius: 4px; padding: 6px 12px; font-size: 11px; }"
            "QPushButton:hover { background-color: #555; }"
            "QLabel { color: #eee; }"
        )
        self._drag_pos = None
        self._init_ui()
        self._start_status_timer()

    def _init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        self._status_label = QLabel("Tracking")
        self._status_label.setStyleSheet("font-size: 13px; font-weight: bold;")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status_label)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: #555; max-height: 1px;")
        layout.addWidget(line)

        self._app_label = QLabel("Current: --")
        self._app_label.setStyleSheet("font-size: 11px;")
        self._app_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._app_label)

        self._elapsed_label = QLabel("Elapsed: --")
        self._elapsed_label.setStyleSheet("font-size: 11px;")
        self._elapsed_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._elapsed_label)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)

        self._pause_btn = QPushButton("Pause")
        self._pause_btn.clicked.connect(self._toggle_pause)
        btn_layout.addWidget(self._pause_btn)

        self._tag_btn = QPushButton("Tag last")
        self._tag_btn.clicked.connect(self._tag_last_untagged)
        btn_layout.addWidget(self._tag_btn)

        close_btn = QPushButton("X")
        close_btn.setFixedWidth(28)
        close_btn.clicked.connect(self.hide)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def _start_status_timer(self):
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_status)
        self._timer.start(5000)
        self._update_status()

    def _update_status(self):
        try:
            resp = urlopen(f"{self.root_url}/api/0/buckets", timeout=3)
            buckets = json.loads(resp.read())
            window_buckets = [
                bid for bid in buckets if bid.startswith("aw-watcher-window_")
            ]
            if window_buckets:
                resp = urlopen(
                    f"{self.root_url}/api/0/buckets/{window_buckets[0]}/events?limit=1",
                    timeout=3,
                )
                events = json.loads(resp.read())
                if events:
                    app = events[0].get("data", {}).get("app", "Unknown")
                    title = events[0].get("data", {}).get("title", "")
                    self._app_label.setText(f"Current: {app}")
                    ts = events[0].get("timestamp", "")
                    dur = events[0].get("duration", 0)
                    if ts:
                        from datetime import datetime, timezone

                        try:
                            start = datetime.fromisoformat(
                                ts.replace("Z", "+00:00")
                            )
                            elapsed = (datetime.now(timezone.utc) - start).total_seconds()
                            if elapsed > 0:
                                h = int(elapsed // 3600)
                                m = int((elapsed % 3600) // 60)
                                s = int(elapsed % 60)
                                self._elapsed_label.setText(
                                    f"Elapsed: {h}h {m}m {s}s"
                                )
                        except Exception:
                            pass
        except URLError:
            self._status_label.setText("Offline")
            self._app_label.setText("Current: --")
        except Exception:
            logger.debug("Failed to update mini window status")

    def _toggle_pause(self):
        self._paused = not getattr(self, "_paused", False)
        if self._paused:
            self._status_label.setText("Paused")
            self._status_label.setStyleSheet(
                "font-size: 13px; font-weight: bold; color: #ff4444;"
            )
            self._pause_btn.setText("Resume")
        else:
            self._status_label.setText("Tracking")
            self._status_label.setStyleSheet(
                "font-size: 13px; font-weight: bold; color: #28a745;"
            )
            self._pause_btn.setText("Pause")

    def _tag_last_untagged(self):
        from .trayicon import open_url

        try:
            resp = urlopen(f"{self.root_url}/api/0/tags/last-untagged", timeout=3)
            data = json.loads(resp.read())
            if data.get("start") and data.get("end"):
                start = data["start"].replace("+00:00", "Z").replace(":", "%3A")
                end = data["end"].replace("+00:00", "Z").replace(":", "%3A")
                open_url(f"{self.root_url}/settings/tags?start={start}&end={end}")
            else:
                open_url(f"{self.root_url}/settings/tags")
        except URLError:
            open_url(f"{self.root_url}/settings/tags")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
