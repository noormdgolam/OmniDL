import os
import urllib.parse

import requests
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox,
    QFileDialog, QFrame, QCheckBox, QScrollArea, QWidget, QSizePolicy, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QTimer, QRectF
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath

from core.downloader import (
    MediaInspector, ffmpeg_available, ffmpeg_feature, ffmpeg_missing_message, quality_needs_ffmpeg
)
from core.config import get_config
from ui.styles import ACCENT_2, MODERN_DARK_THEME
from ui.widgets import SmoothProgressBar
from ui.task_widget import ElidedLabel

# Threads still running when their dialog closes are parked here until they end:
# a QThread that is garbage-collected while running takes the whole app down.
_LIVE_THREADS = set()


def _keep_alive(thread):
    _LIVE_THREADS.add(thread)
    thread.finished.connect(lambda t=thread: _LIVE_THREADS.discard(t))


class ThumbnailLoader(QThread):
    """Downloads the preview image off the UI thread (it used to freeze the dialog for up to 4 s)."""
    loaded = pyqtSignal(bytes)

    def __init__(self, url, headers=None):
        super().__init__()
        self.url = url
        self.headers = headers or {}

    def run(self):
        try:
            h = {"User-Agent": self.headers.get("User-Agent", "Mozilla/5.0")}
            resp = requests.get(self.url, timeout=6, headers=h)
            if resp.status_code == 200 and resp.content:
                self.loaded.emit(resp.content)
        except Exception:
            pass


def rounded_pixmap(pix, w, h, radius=10):
    scaled = pix.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation)
    x = (scaled.width() - w) // 2
    y = (scaled.height() - h) // 2
    scaled = scaled.copy(x, y, w, h)
    out = QPixmap(w, h)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, w, h), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, scaled)
    p.end()
    return out


class AddDownloadDialog(QDialog):
    """Add a download: paste a link, see what it is, pick quality and folder."""
    download_requested = pyqtSignal(dict)  # {url, title, quality, destination, auto_start, headers}
    batch_requested = pyqtSignal(list, str, str)  # (items_list, quality, destination)

    THUMB_W, THUMB_H = 176, 99

    def __init__(self, parent=None, initial_url="", initial_title="", initial_headers=None):
        super().__init__(parent)
        self.setWindowTitle("New download - OmniDL")
        self.setMinimumWidth(640)
        self.setModal(True)
        self.setStyleSheet(MODERN_DARK_THEME)
        self.inspector = None
        self.thumb_loader = None
        self.media_info = None
        self.headers = initial_headers or {}
        self.initial_title = initial_title
        self._analyzed_url = ""

        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.setInterval(600)
        self._auto_timer.timeout.connect(self._auto_analyze)

        self._init_ui(initial_url)

        if initial_title:
            self.title_label.setText(initial_title)

        if initial_url.strip():
            self._analyze_url()
        else:
            QTimer.singleShot(0, self.url_input.setFocus)

    # ------------------------------------------------------------------ layout
    def _init_ui(self, initial_url):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(26, 24, 26, 22)

        hdr = QLabel("New download")
        hdr.setObjectName("dlgTitle")
        sub = QLabel("Paste a link from any of 1800+ sites, or a direct file link.")
        sub.setObjectName("dlgSubtitle")
        layout.addWidget(hdr)
        layout.addWidget(sub)
        layout.addSpacing(2)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_input = QLineEdit(initial_url)
        self.url_input.setPlaceholderText("https://…")
        self.url_input.setMinimumHeight(40)
        self.url_input.setClearButtonEnabled(True)
        self.url_input.textChanged.connect(self._on_url_changed)
        url_row.addWidget(self.url_input, 1)

        self.btn_analyze = QPushButton("Analyze")
        self.btn_analyze.setProperty("class", "btn-blue")
        self.btn_analyze.setMinimumHeight(40)
        self.btn_analyze.setAutoDefault(False)
        self.btn_analyze.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_analyze.clicked.connect(self._analyze_url)
        url_row.addWidget(self.btn_analyze)
        layout.addLayout(url_row)

        # Preview
        self.preview_card = QFrame()
        self.preview_card.setObjectName("previewCard")
        self.preview_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        pv = QHBoxLayout(self.preview_card)
        pv.setContentsMargins(12, 12, 14, 12)
        pv.setSpacing(14)

        self.thumb_label = QLabel("▶")
        self.thumb_label.setObjectName("thumb")
        self.thumb_label.setFixedSize(self.THUMB_W, self.THUMB_H)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pv.addWidget(self.thumb_label)

        meta = QVBoxLayout()
        meta.setSpacing(6)
        self.title_label = QLabel("Waiting for a link")
        self.title_label.setObjectName("previewTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setTextFormat(Qt.TextFormat.PlainText)
        self.title_label.setMaximumHeight(44)
        self.title_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        meta.addWidget(self.title_label)

        self.chips_row = QHBoxLayout()
        self.chips_row.setSpacing(6)
        self.chips_row.addStretch()
        meta.addLayout(self.chips_row)
        # Kept for code that reads the old one-line details text
        self.details_label = QLabel("")
        self.details_label.hide()

        meta.addStretch()
        self.status_lbl = QLabel("YouTube, Facebook, Instagram, TikTok, X, Vimeo, .mp4, .m3u8 …")
        self.status_lbl.setObjectName("statusText")
        meta.addWidget(self.status_lbl)
        self.busy_bar = SmoothProgressBar()
        self.busy_bar.setFixedHeight(4)
        self.busy_bar.setVisible(False)
        meta.addWidget(self.busy_bar)
        pv.addLayout(meta, 1)
        layout.addWidget(self.preview_card)

        # Playlist
        self.playlist_frame = QFrame()
        self.playlist_frame.setObjectName("playlistFrame")
        self.playlist_frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.playlist_frame.setVisible(False)
        pl = QVBoxLayout(self.playlist_frame)
        pl.setContentsMargins(12, 10, 12, 10)
        plh = QHBoxLayout()
        self.playlist_title = QLabel("Playlist")
        self.playlist_title.setObjectName("fieldLabel")
        plh.addWidget(self.playlist_title)
        plh.addStretch()
        self.btn_select_all = QPushButton("Select all")
        self.btn_select_all.setProperty("class", "btn-ghost")
        self.btn_select_all.setAutoDefault(False)
        self.btn_select_all.clicked.connect(self._select_all_playlist)
        plh.addWidget(self.btn_select_all)
        self.btn_deselect_all = QPushButton("Select none")
        self.btn_deselect_all.setProperty("class", "btn-ghost")
        self.btn_deselect_all.setAutoDefault(False)
        self.btn_deselect_all.clicked.connect(self._deselect_all_playlist)
        plh.addWidget(self.btn_deselect_all)
        pl.addLayout(plh)

        self.pl_scroll = QScrollArea()
        self.pl_scroll.setWidgetResizable(True)
        self.pl_scroll.setMaximumHeight(200)
        self.pl_scroll_widget = QWidget()
        self.pl_scroll_layout = QVBoxLayout(self.pl_scroll_widget)
        self.pl_scroll_layout.setSpacing(6)
        self.pl_scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.pl_scroll.setWidget(self.pl_scroll_widget)
        pl.addWidget(self.pl_scroll)
        layout.addWidget(self.playlist_frame)
        self.playlist_checkboxes = []

        # Options
        grid = QHBoxLayout()
        grid.setSpacing(12)
        qcol = QVBoxLayout()
        qcol.setSpacing(6)
        ql = QLabel("Quality")
        ql.setObjectName("fieldLabel")
        qcol.addWidget(ql)
        self.combo_quality = QComboBox()
        self.combo_quality.setMinimumHeight(38)
        self._fill_default_qualities()
        qcol.addWidget(self.combo_quality)
        grid.addLayout(qcol, 2)

        dcol = QVBoxLayout()
        dcol.setSpacing(6)
        dl = QLabel("Save to")
        dl.setObjectName("fieldLabel")
        dcol.addWidget(dl)
        drow = QHBoxLayout()
        drow.setSpacing(6)
        self.dest_input = QLineEdit(get_config("download_dir"))
        self.dest_input.setMinimumHeight(38)
        self.dest_input.setCursorPosition(0)
        drow.addWidget(self.dest_input, 1)
        self.btn_browse = QPushButton("Browse")
        self.btn_browse.setProperty("class", "btn-secondary")
        self.btn_browse.setMinimumHeight(38)
        self.btn_browse.setAutoDefault(False)
        self.btn_browse.clicked.connect(self._browse_dir)
        drow.addWidget(self.btn_browse)
        dcol.addLayout(drow)
        grid.addLayout(dcol, 3)
        layout.addLayout(grid)

        layout.addSpacing(6)
        btns = QHBoxLayout()
        btns.setSpacing(8)
        hint = QLabel("Enter to download")
        hint.setObjectName("kbdHint")
        btns.addWidget(hint)
        btns.addStretch()
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setProperty("class", "btn-ghost")
        self.btn_cancel.setAutoDefault(False)
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)

        self.btn_queue = QPushButton("Add to queue")
        self.btn_queue.setProperty("class", "btn-secondary")
        self.btn_queue.setAutoDefault(False)
        self.btn_queue.clicked.connect(lambda: self._start_download(auto_start=False))
        btns.addWidget(self.btn_queue)

        self.btn_download = QPushButton("Download now")
        self.btn_download.setProperty("class", "btn-primary")
        self.btn_download.setMinimumWidth(150)
        self.btn_download.setDefault(True)
        self.btn_download.clicked.connect(lambda: self._start_download(auto_start=True))
        btns.addWidget(self.btn_download)
        for b in (self.btn_cancel, self.btn_queue, self.btn_download):
            b.setMinimumHeight(38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addLayout(btns)

    def _fill_default_qualities(self):
        self.combo_quality.clear()
        default = get_config("default_quality", "best")
        for label, fid in (("Best available", "best"), ("1080p Full HD", "1080p"), ("720p HD", "720p"),
                           ("480p", "480p"), ("Audio only · MP3 320k", "mp3"), ("Audio only · FLAC", "flac")):
            self.combo_quality.addItem(label, fid)
        i = self.combo_quality.findData(default)
        if i >= 0:
            self.combo_quality.setCurrentIndex(i)

    def _set_status(self, text, tone=""):
        self.status_lbl.setText(text)
        self.status_lbl.setProperty("tone", tone)
        self.status_lbl.style().unpolish(self.status_lbl)
        self.status_lbl.style().polish(self.status_lbl)

    def _set_chips(self, items):
        while self.chips_row.count() > 1:
            it = self.chips_row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for text in items:
            if not text:
                continue
            c = QLabel(text)
            c.setObjectName("metaChip")
            self.chips_row.insertWidget(self.chips_row.count() - 1, c)

    # ------------------------------------------------------------------ analyze
    def _on_url_changed(self, text):
        t = text.strip()
        if t.startswith(("http://", "https://")) and t != self._analyzed_url:
            self._auto_timer.start()  # analyze by itself shortly after a paste
        else:
            self._auto_timer.stop()

    def _auto_analyze(self):
        if self.url_input.text().strip() != self._analyzed_url:
            self._analyze_url()

    def _detach_inspector(self):
        if self.inspector is not None:
            try:
                self.inspector.info_ready.disconnect()
                self.inspector.info_error.disconnect()
            except TypeError:
                pass
            if self.inspector.isRunning():
                _keep_alive(self.inspector)
            self.inspector = None

    def _analyze_url(self):
        url = self.url_input.text().strip()
        if not url:
            self._set_status("Paste a link first.", "warn")
            self.url_input.setFocus()
            return
        self._analyzed_url = url
        self._detach_inspector()
        self.media_info = None
        self._set_status("Looking at the link…", "busy")
        self.busy_bar.setVisible(True)
        self.busy_bar.setBusy(True)
        self.btn_analyze.setEnabled(False)

        self.inspector = MediaInspector(url, headers=self.headers)
        self.inspector.info_ready.connect(self._on_info_ready)
        self.inspector.info_error.connect(self._on_info_error)
        self.inspector.start()

    def _stop_busy(self):
        self.busy_bar.setBusy(False)
        self.busy_bar.setVisible(False)
        self.btn_analyze.setEnabled(True)

    def _on_info_ready(self, info):
        self.media_info = info
        self._stop_busy()

        if info.get("is_playlist"):
            count = info.get("playlist_count", 0)
            self._set_status(f"Playlist with {count} items. Choose which to download.", "ok")
            self.title_label.setText(info.get('title', 'Playlist'))
            self._set_chips([info.get('uploader', ''), f"{count} items"])
            self.details_label.setText(f"Channel: {info.get('uploader', 'Unknown')} | Items: {count}")

            self.playlist_frame.setVisible(True)
            self.playlist_title.setText(f"Playlist items ({count})")
            for cb in self.playlist_checkboxes:
                cb.setParent(None)
            self.playlist_checkboxes.clear()
            for i, entry in enumerate(info.get("entries", [])):
                cb = QCheckBox(f"{i + 1}.  {entry.get('title', 'Unknown')}")
                cb.setChecked(True)
                cb.setProperty("entry_data", entry)
                cb.toggled.connect(self._update_playlist_button)
                self.pl_scroll_layout.addWidget(cb)
                self.playlist_checkboxes.append(cb)
            self._update_playlist_button()
        else:
            self.playlist_frame.setVisible(False)
            self.btn_download.setText("Download now")
            self._set_status("Ready to download.", "ok")
            self.title_label.setText(info.get('title', 'Unknown'))

            duration = info.get('duration_str', '--:--')
            uploader = info.get('uploader', 'Web')
            size = info.get('filesize_str', '')
            self.details_label.setText(f"Channel: {uploader} | Duration: {duration} | Approx: {size}")
            chips = [uploader]
            if duration and duration != "--:--":
                chips.append(duration)
            if size and size not in ("0 B", ""):
                chips.append(size if size == "Direct Link" else f"≈ {size}")
            self._set_chips(chips)

            formats = info.get('formats', [])
            if formats:
                keep = self.combo_quality.currentData()
                self.combo_quality.clear()
                for f in formats:
                    self.combo_quality.addItem(self._clean_label(f['label']), f['format_id'])
                i = self.combo_quality.findData(keep)
                if i >= 0:
                    self.combo_quality.setCurrentIndex(i)

            thumb_url = info.get('thumbnail')
            if thumb_url:
                self._load_thumbnail(thumb_url)
            else:
                self._set_type_glyph(info)
        self.adjustSize()

    @staticmethod
    def _clean_label(label):
        # Drop the leading emoji of the inspector's labels: plain text reads better in the list
        parts = label.split(" ", 1)
        if len(parts) == 2 and not parts[0].isascii():
            return parts[1]
        return label

    def _set_type_glyph(self, info):
        ext = (info.get("ext") or "").lower()
        glyph = "♪" if ext in ("mp3", "m4a", "flac", "wav", "aac", "ogg", "opus") else "▶"
        if ext in ("zip", "rar", "7z", "exe", "msi", "iso", "pdf"):
            glyph = "⤓"
        self.thumb_label.setPixmap(QPixmap())
        self.thumb_label.setText(glyph)

    def _load_thumbnail(self, thumb_url):
        if self.thumb_loader is not None:
            try:
                self.thumb_loader.loaded.disconnect()
            except TypeError:
                pass
            if self.thumb_loader.isRunning():
                _keep_alive(self.thumb_loader)
        self.thumb_label.setText("…")
        self.thumb_loader = ThumbnailLoader(thumb_url, self.headers)
        self.thumb_loader.loaded.connect(self._on_thumb)
        self.thumb_loader.start()

    def _on_thumb(self, data):
        pix = QPixmap()
        if pix.loadFromData(data) and not pix.isNull():
            self.thumb_label.setPixmap(rounded_pixmap(pix, self.THUMB_W, self.THUMB_H))
        else:
            self.thumb_label.setText("▶")

    def _on_info_error(self, err_msg):
        self._stop_busy()
        self._set_status("Couldn't read details. You can still download: the best stream is used.", "warn")
        host = urllib.parse.urlparse(self.url_input.text().strip()).netloc
        if host:
            self._set_chips([host])

    # ------------------------------------------------------------------ misc
    def _browse_dir(self):
        chosen = QFileDialog.getExistingDirectory(self, "Choose a folder", self.dest_input.text())
        if chosen:
            self.dest_input.setText(chosen)

    def _select_all_playlist(self):
        for cb in self.playlist_checkboxes:
            cb.setChecked(True)

    def _deselect_all_playlist(self):
        for cb in self.playlist_checkboxes:
            cb.setChecked(False)

    def _update_playlist_button(self, *_):
        n = sum(1 for cb in self.playlist_checkboxes if cb.isChecked())
        self.btn_download.setText(f"Download {n} item{'s' if n != 1 else ''}")
        self.btn_download.setEnabled(n > 0)

    def done(self, result):
        self._auto_timer.stop()
        self._detach_inspector()
        if self.thumb_loader is not None and self.thumb_loader.isRunning():
            try:
                self.thumb_loader.loaded.disconnect()
            except TypeError:
                pass
            _keep_alive(self.thumb_loader)
        super().done(result)

    def _start_download(self, auto_start=True):
        url = self.url_input.text().strip()
        if not url:
            self._set_status("Paste a link first.", "warn")
            self.url_input.setFocus()
            return

        quality = self.combo_quality.currentData() or "best"
        dest = self.dest_input.text().strip() or get_config("download_dir")

        # Tell the user now, while another quality can still be chosen, not after the download was added
        if quality_needs_ffmpeg(quality) and not ffmpeg_available():
            show_ffmpeg_missing_dialog(self, ffmpeg_missing_message(ffmpeg_feature(quality)))
            return

        if self.media_info and self.media_info.get("is_playlist"):
            selected = [cb.property("entry_data") for cb in self.playlist_checkboxes if cb.isChecked()]
            selected = [e for e in selected if e]
            if not selected:
                self._set_status("Select at least one item.", "warn")
                return
            for item in selected:
                self.download_requested.emit({
                    "url": item["url"],
                    "title": item.get("title"),
                    "quality": quality,
                    "destination": dest,
                    "headers": self.headers,
                    "auto_start": auto_start
                })
            self.accept()
            return

        title = self.title_label.text() if self.media_info else (self.initial_title or None)
        self.download_requested.emit({
            "url": url,
            "title": title,
            "quality": quality,
            "destination": dest,
            "headers": self.headers,
            "auto_start": auto_start
        })
        self.accept()


def is_ffmpeg_missing_message(text: str) -> bool:
    """True when an error string is the friendly FFmpeg-missing message (not yt-dlp's raw error)."""
    return text.startswith("FFmpeg is required for")


def show_ffmpeg_missing_dialog(parent, message: str) -> None:
    """Tell the user FFmpeg is missing, with a link to download it. The URL is part of the message
    itself, so it stays correct even if the dialog is shown from anywhere."""
    from core.downloader import FFMPEG_DOWNLOAD_URL

    QMessageBox.information(
        parent,
        "FFmpeg is missing",
        f"{message}<br><br><a style=\"color: {ACCENT_2}\" href=\"{FFMPEG_DOWNLOAD_URL}\">Download FFmpeg</a>",
    )
