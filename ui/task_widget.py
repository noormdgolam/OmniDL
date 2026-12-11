import os
import sys
import subprocess
import urllib.parse

from PyQt6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QMenu, QApplication, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices, QFontMetrics

from ui import styles
from ui.widgets import SmoothProgressBar, CategoryTile


# --- Status helpers (shared with the main window) -------------------------------------------

def status_kind(status):
    """Map any status text the worker sends to one of: active, done, paused, failed, queued."""
    s = (status or "").lower()
    if "completed" in s or s == "done":
        return "done"
    if "failed" in s or "cancelled" in s or "error" in s:
        return "failed"
    if "paused" in s:
        return "paused"
    if "queued" in s:
        return "queued"
    return "active"  # starting, connecting, downloading, retrying, merging


def status_label(status):
    s = (status or "").lower()
    if "completed" in s:
        return "Completed"
    if "merging" in s or "processing" in s:
        return "Merging"
    if "retrying" in s:
        return status.rstrip(".")
    if "connecting" in s or "starting" in s:
        return "Connecting"
    if "downloading" in s:
        return "Downloading"
    if "queued" in s:
        return "Queued"
    if "paused" in s:
        return "Paused"
    if "cancelled" in s:
        return "Cancelled"
    if "failed" in s:
        return "Failed"
    return status or "Waiting"


QUALITY_LABELS = {
    "best": "Best quality", "mp3": "MP3 320k", "flac": "FLAC", "direct": "Direct file",
    "2160p": "4K", "1440p": "1440p", "1080p": "1080p", "720p": "720p", "480p": "480p",
}

CATEGORY_GLYPHS = {
    "Video": "▶", "Audio": "♪", "Documents": "≡", "Archives": "▣",
    "Programs": "◆", "Images": "◩", "Other": "⤓",
}


def open_path(path):
    if path and os.path.exists(path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        return True
    return False


def reveal_in_folder(path):
    """Open the folder and, on Windows, select the file in it."""
    if path and os.path.exists(path) and sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        return True
    folder = os.path.dirname(path) if path else ""
    return open_path(folder)


class ElidedLabel(QLabel):
    """One-line label that shows '…' instead of pushing the layout wider."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = text
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
        self.setText(text)

    def setText(self, text):
        self._full = text or ""
        self.setToolTip(self._full if len(self._full) > 40 else "")
        self._elide()

    def fullText(self):
        return self._full

    def _elide(self):
        fm = QFontMetrics(self.font())
        super().setText(fm.elidedText(self._full, Qt.TextElideMode.ElideRight, max(10, self.width())))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()


class TaskWidget(QFrame):
    pause_requested = pyqtSignal(str)   # task_id
    resume_requested = pyqtSignal(str)  # task_id
    cancel_requested = pyqtSignal(str)  # task_id
    delete_requested = pyqtSignal(str)  # task_id

    def __init__(self, task_data, parent=None):
        super().__init__(parent)
        self.setObjectName("taskCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.task_id = task_data["id"]
        self.url = task_data["url"]
        self.title = task_data.get("title") or "Loading title..."
        self.output_path = task_data.get("output_path", "")
        self.status = task_data.get("status", "Queued")
        self.quality = task_data.get("quality", "best")
        self.category = task_data.get("category") or ""
        self._percent = 0.0
        self._kind = None

        self._init_ui()
        self._apply_state(self.status)

    # ---------------------------------------------------------------- layout
    def _init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 12, 14)
        root.setSpacing(14)

        self.tile = CategoryTile()
        root.addWidget(self.tile, 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setSpacing(6)
        root.addLayout(body, 1)

        # Row 1: title + status chip + buttons
        top = QHBoxLayout()
        top.setSpacing(8)
        self.title_lbl = ElidedLabel(self.title)
        self.title_lbl.setObjectName("cardTitle")
        top.addWidget(self.title_lbl, 1)

        self.badge = QLabel()
        self.badge.setObjectName("chip")
        self.badge.setFixedHeight(22)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)

        top.addSpacing(4)
        self.btn_open = self._icon_btn("▶", "Open file", self._open_file)
        self.btn_folder = self._icon_btn("📂", "Show in folder", self._open_folder)
        self.btn_action = self._icon_btn("⏸", "Pause", self._toggle_pause)
        self.btn_cancel = self._icon_btn("✕", "Cancel", self._on_cancel)
        self.btn_cancel.setProperty("danger", "true")
        self.btn_more = self._icon_btn("⋯", "More", self._show_menu)
        for b in (self.btn_open, self.btn_folder, self.btn_action, self.btn_cancel, self.btn_more):
            top.addWidget(b)
        body.addLayout(top)

        # Row 2: site · quality
        self.meta_lbl = ElidedLabel(self._meta_text())
        self.meta_lbl.setObjectName("cardMeta")
        body.addWidget(self.meta_lbl)

        body.addSpacing(2)
        self.progress_bar = SmoothProgressBar()
        body.addWidget(self.progress_bar)

        # Row 3: sizes left, speed · eta and percent right
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.size_lbl = QLabel("Waiting…")
        self.size_lbl.setObjectName("cardStats")
        bottom.addWidget(self.size_lbl)
        bottom.addStretch()
        self.speed_lbl = QLabel("")
        self.speed_lbl.setObjectName("cardStats")
        bottom.addWidget(self.speed_lbl)
        self.eta_lbl = QLabel("")
        self.eta_lbl.setObjectName("cardStats")
        bottom.addWidget(self.eta_lbl)
        self.pct_lbl = QLabel("")
        self.pct_lbl.setObjectName("cardPercent")
        self.pct_lbl.setMinimumWidth(38)
        self.pct_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bottom.addWidget(self.pct_lbl)
        body.addLayout(bottom)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: self._show_menu(self.mapToGlobal(pos)))

    def _icon_btn(self, glyph, tip, slot):
        b = QPushButton(glyph)
        b.setObjectName("iconBtn")
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(slot)
        return b

    def _meta_text(self):
        host = urllib.parse.urlparse(self.url).netloc.replace("www.", "") or "Link"
        quality = QUALITY_LABELS.get(self.quality, self.quality)
        parts = [host, quality]
        if self.category and self.category != "Other":
            parts.append(self.category)
        return "  ·  ".join(parts)

    def _tile_look(self):
        cat = self.category or "Video"
        if self.quality in ("mp3", "flac"):
            cat = "Audio"
        return CATEGORY_GLYPHS.get(cat, "⤓"), styles.CATEGORY_COLORS.get(cat, styles.ACCENT)

    # ---------------------------------------------------------------- state
    def _apply_state(self, status):
        kind = status_kind(status)
        self.badge.setText(status_label(status))
        if self.badge.property("state") != kind:
            self.badge.setProperty("state", kind)
            self.badge.style().unpolish(self.badge)
            self.badge.style().polish(self.badge)

        glyph, color = self._tile_look()
        if kind == "failed":
            glyph, color = "!", styles.DANGER
        elif kind == "done":
            color = styles.SUCCESS if self.quality not in ("mp3", "flac") else color
        self.tile.set_glyph(glyph, color)

        self.progress_bar.setState(kind)
        low = (status or "").lower()
        busy = kind == "active" and (
            any(k in low for k in ("connecting", "starting", "merging", "processing", "retrying"))
            or self._percent <= 0
        )
        self.progress_bar.setBusy(busy)

        if kind == self._kind:
            return
        self._kind = kind

        self.btn_open.setVisible(kind == "done")
        self.btn_folder.setVisible(kind == "done")
        self.btn_action.setVisible(kind != "done")
        if kind == "active":
            self.btn_action.setText("⏸")
            self.btn_action.setToolTip("Pause")
            self.btn_cancel.setToolTip("Cancel and remove")
        elif kind == "failed":
            self.btn_action.setText("↻")
            self.btn_action.setToolTip("Retry")
            self.btn_cancel.setToolTip("Remove")
        else:
            self.btn_action.setText("▶")
            self.btn_action.setToolTip("Resume" if kind == "paused" else "Start now")
            self.btn_cancel.setToolTip("Remove")
        if kind == "done":
            self.btn_cancel.setToolTip("Remove from list (keeps the file)")

        if kind == "active" and self._percent <= 0:
            self.size_lbl.setText("Getting ready…")
        if kind == "queued":
            self.size_lbl.setText("Waiting for a free slot")
            self._clear_speed()
        elif kind == "paused":
            self._clear_speed()
            if not self.size_lbl.text() or self.size_lbl.text().startswith("Waiting"):
                self.size_lbl.setText("Paused")
        elif kind == "failed":
            self._clear_speed()
            self.size_lbl.setText("Something went wrong. Retry, or open the link to check it.")

    def _clear_speed(self):
        self.speed_lbl.setText("")
        self.eta_lbl.setText("")

    # ---------------------------------------------------------------- public API
    def update_progress(self, percent, speed_str, eta_str, downloaded_str, total_str):
        self._percent = float(percent)
        self.progress_bar.setValue(int(percent))
        if status_kind(self.status) == "active":
            self.progress_bar.setBusy(self._percent <= 0 or "merging" in self.status.lower())
        self.pct_lbl.setText(f"{int(percent)}%" if percent > 0 else "")
        if total_str and total_str != "Unknown":
            self.size_lbl.setText(f"{downloaded_str} of {total_str}")
        else:
            self.size_lbl.setText(downloaded_str)
        show_speed = speed_str and speed_str not in ("Done",)
        self.speed_lbl.setText(f"↓ {speed_str}" if show_speed else "")
        self.eta_lbl.setText(f"{eta_str} left" if eta_str and eta_str not in ("--:--", "00:00") else "")

    def update_status(self, status):
        self.status = status
        self._apply_state(status)

    def set_title(self, title):
        self.title = title
        self.title_lbl.setText(title)

    def set_category(self, category):
        self.category = category or ""
        self.meta_lbl.setText(self._meta_text())
        self._kind = None
        self._apply_state(self.status)

    def set_finished(self, output_path):
        self.output_path = output_path
        self.status = "Completed"
        self._percent = 100.0
        self._apply_state("Completed")
        self.progress_bar.setValue(100)
        self.progress_bar.setBusy(False)
        self.pct_lbl.setText("")
        size = ""
        try:
            if output_path and os.path.exists(output_path):
                from core.downloader import format_bytes
                size = format_bytes(os.path.getsize(output_path))
        except Exception:
            pass
        folder = os.path.basename(os.path.dirname(output_path)) if output_path else ""
        bits = [b for b in (size, f"in {folder}" if folder else "") if b]
        self.size_lbl.setText("  ·  ".join(bits) if bits else "Saved")
        self._clear_speed()

    def matches(self, needle):
        n = needle.lower()
        return n in (self.title or "").lower() or n in (self.url or "").lower()

    # ---------------------------------------------------------------- actions
    def _toggle_pause(self):
        if status_kind(self.status) == "active":
            self.pause_requested.emit(self.task_id)
        else:
            self.resume_requested.emit(self.task_id)

    def _on_cancel(self):
        if self.status == "Completed":
            self.delete_requested.emit(self.task_id)
        else:
            self.cancel_requested.emit(self.task_id)

    def _open_file(self):
        if not open_path(self.output_path):
            open_path(os.path.dirname(self.output_path) if self.output_path else "")

    def _open_folder(self):
        reveal_in_folder(self.output_path)

    def _show_menu(self, global_pos=None):
        if global_pos is None or isinstance(global_pos, bool):
            global_pos = self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft())
        kind = status_kind(self.status)
        m = QMenu(self)
        if kind == "done":
            m.addAction("Open file", self._open_file)
            m.addAction("Show in folder", self._open_folder)
            m.addSeparator()
        elif kind == "active":
            m.addAction("Pause", lambda: self.pause_requested.emit(self.task_id))
        else:
            m.addAction("Retry" if kind == "failed" else "Resume",
                        lambda: self.resume_requested.emit(self.task_id))
        m.addAction("Copy link", lambda: QApplication.clipboard().setText(self.url))
        m.addAction("Open link in browser", lambda: QDesktopServices.openUrl(QUrl(self.url)))
        if kind == "done":
            m.addAction("Download again", lambda: self.resume_requested.emit(self.task_id))
        m.addSeparator()
        m.addAction("Remove from list", self._on_cancel)
        m.exec(global_pos)

    def mouseDoubleClickEvent(self, e):
        if status_kind(self.status) == "done":
            self._open_file()
        super().mouseDoubleClickEvent(e)
