import os
import uuid

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QFrame, QLineEdit, QButtonGroup, QMenu, QApplication, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QKeySequence, QShortcut, QDesktopServices

from core.config import get_config, set_config, load_history, save_history, get_category_for_file
from core.downloader import DownloadWorker, format_bytes
from core.clipboard_sniffer import ClipboardSniffer
from core.bridge_server import BridgeServer
from core.scheduler import DownloadScheduler
from ui.dialogs import AddDownloadDialog, is_ffmpeg_missing_message, show_ffmpeg_missing_dialog
from ui.task_widget import TaskWidget, status_kind
from ui.settings_dialog import SettingsDialog
from ui.styles import MODERN_DARK_THEME
from ui import styles
from ui.widgets import BrandMark, ToggleSwitch, ToastHost

APP_VERSION = "1.1.0"

FILTERS = [
    # id, icon, label, page subtitle when empty
    ("all", "⬇", "All downloads", "Nothing here yet"),
    ("active", "⚡", "Downloading", "Nothing is downloading right now"),
    ("queued", "⏸", "Queued & paused", "No paused or queued downloads"),
    ("completed", "✓", "Completed", "Finished downloads show up here"),
    ("failed", "!", "Failed", "No failed downloads. Nice."),
]

KIND_TO_FILTER = {"active": "active", "queued": "queued", "paused": "queued", "done": "completed", "failed": "failed"}


class NavButton(QPushButton):
    """Sidebar entry: icon, label and a count bubble on the right."""

    def __init__(self, icon, text, parent=None):
        super().__init__(parent)
        self.setObjectName("navBtn")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(38)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 10, 0)
        lay.setSpacing(10)
        self.icon_lbl = QLabel(icon)
        self.icon_lbl.setObjectName("navIcon")
        self.icon_lbl.setFixedWidth(18)
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text_lbl = QLabel(text)
        self.text_lbl.setObjectName("navText")
        self.count_lbl = QLabel("0")
        self.count_lbl.setObjectName("navCount")
        self.count_lbl.setFixedHeight(20)
        self.count_lbl.setMinimumWidth(22)
        self.count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (self.icon_lbl, self.text_lbl, self.count_lbl):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(self.icon_lbl)
        lay.addWidget(self.text_lbl)
        lay.addStretch()
        lay.addWidget(self.count_lbl)
        self.toggled.connect(self._restyle)
        self._restyle(False)

    def _restyle(self, on):
        color = styles.TEXT if on else styles.TEXT_DIM
        self.icon_lbl.setStyleSheet(f"color: {styles.ACCENT if on else styles.TEXT_MUTED}; font-size: 14px;")
        self.text_lbl.setStyleSheet(f"color: {color}; font-weight: 600;")
        if on:
            self.count_lbl.setStyleSheet(f"color: #ffffff; background-color: {styles.ACCENT};")
        else:
            self.count_lbl.setStyleSheet("")

    def set_count(self, n):
        self.count_lbl.setText(str(n))
        self.count_lbl.setVisible(n > 0)


class EmptyState(QWidget):
    def __init__(self, on_add, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 70, 0, 40)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

        mark = BrandMark(64)
        lay.addWidget(mark, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(8)

        self.title = QLabel("Nothing here yet")
        self.title.setObjectName("emptyTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.title)

        self.text = QLabel(
            "Paste a link from YouTube, Facebook, Instagram, TikTok, X and 1800+ other sites,\n"
            "or copy one anywhere: OmniDL notices it and offers to download it."
        )
        self.text.setObjectName("emptyText")
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.text)
        lay.addSpacing(10)

        self.btn = QPushButton("＋  Add a download")
        self.btn.setProperty("class", "btn-primary")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.setMinimumWidth(200)
        self.btn.clicked.connect(on_add)
        lay.addWidget(self.btn, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(14)

        self.hints = QWidget()
        hl = QHBoxLayout(self.hints)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(6)
        hl.addStretch()
        for keys, what in (("Ctrl+V", "paste a link"), ("Ctrl+N", "new download"), ("Ctrl+F", "search")):
            k = QLabel(keys)
            k.setObjectName("kbd")
            d = QLabel(what)
            d.setObjectName("kbdHint")
            hl.addWidget(k)
            hl.addWidget(d)
            hl.addSpacing(10)
        hl.addStretch()
        lay.addWidget(self.hints)

    def set_mode(self, filter_id, searching):
        if searching:
            self.title.setText("No matches")
            self.text.setText("No download matches your search.")
            self.btn.hide()
            self.hints.hide()
            return
        title = dict((f[0], f[3]) for f in FILTERS).get(filter_id, "Nothing here yet")
        self.title.setText(title)
        first = filter_id == "all"
        self.text.setText(
            "Paste a link from YouTube, Facebook, Instagram, TikTok, X and 1800+ other sites,\n"
            "or copy one anywhere: OmniDL notices it and offers to download it."
            if first else "Downloads move here by themselves as their state changes."
        )
        self.btn.setVisible(first)
        self.hints.setVisible(first)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("⚡ OmniDL Pro - Universal Turbo Video Downloader")
        self.resize(1180, 760)
        self.setMinimumSize(880, 560)
        self.setAcceptDrops(True)

        self.tasks = {}       # task_id -> task_data dict
        self.widgets = {}     # task_id -> TaskWidget
        self.workers = {}     # task_id -> running DownloadWorker
        self._retired = set() # paused / cancelled workers still winding down (kept alive until their thread ends)
        self._kinds = {}      # task_id -> last status kind, to refilter only when it changes
        self.current_filter = "all"
        self._search = ""
        self._dialog = None

        # History is written at most every 600 ms, not on every status change
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(600)
        self._save_timer.timeout.connect(self._write_history)

        self._init_ui()
        self.toasts = ToastHost(self.centralWidget())
        self._load_saved_history()
        self._init_clipboard_sniffer()
        self._init_bridge_server()
        self._init_scheduler()
        self._init_shortcuts()

        self._stats_timer = QTimer(self)
        self._stats_timer.setInterval(1000)
        self._stats_timer.timeout.connect(self._update_stats)
        self._stats_timer.start()
        self._refresh_counts()

    # ================================================================== UI
    def _init_ui(self):
        self.setStyleSheet(MODERN_DARK_THEME)

        central = QWidget()
        central.setObjectName("appRoot")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())

        content = QWidget()
        content.setObjectName("content")
        col = QVBoxLayout(content)
        col.setContentsMargins(28, 22, 28, 0)
        col.setSpacing(16)
        col.addWidget(self._build_header())
        col.addWidget(self._build_grab_bar())

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_widget = QWidget()
        self.scroll_widget.setObjectName("listHost")
        self.list_layout = QVBoxLayout(self.scroll_widget)
        self.list_layout.setContentsMargins(0, 0, 8, 20)
        self.list_layout.setSpacing(10)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.empty_label = EmptyState(lambda: self._open_add_dialog(self._clipboard_url()))
        self.list_layout.addWidget(self.empty_label)

        self.scroll_area.setWidget(self.scroll_widget)
        col.addWidget(self.scroll_area, 1)
        root.addWidget(content, 1)

        # Footer
        self.status_bar = self.statusBar()
        self.status_bar.setSizeGripEnabled(False)
        self.engine_lbl = QLabel(self._engine_text())
        self.totals_lbl = QLabel("")
        self.status_bar.addWidget(self.engine_lbl, 1)
        self.status_bar.addPermanentWidget(self.totals_lbl)

    def _build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(248)
        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(0, 22, 0, 18)
        lay.setSpacing(4)

        brand = QHBoxLayout()
        brand.setContentsMargins(22, 0, 18, 0)
        brand.setSpacing(11)
        brand.addWidget(BrandMark(36))
        names = QVBoxLayout()
        names.setSpacing(0)
        row = QHBoxLayout()
        row.setSpacing(7)
        name = QLabel("OmniDL")
        name.setObjectName("brandName")
        pill = QLabel("PRO")
        pill.setObjectName("brandPill")
        row.addWidget(name)
        row.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        names.addLayout(row)
        tag = QLabel("Universal video downloader")
        tag.setObjectName("brandTag")
        names.addWidget(tag)
        brand.addLayout(names, 1)
        lay.addLayout(brand)
        lay.addSpacing(20)

        self.btn_add = QPushButton("＋   New download")
        self.btn_add.setProperty("class", "btn-primary")
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.setMinimumHeight(40)
        self.btn_add.setToolTip("New download (Ctrl+N)")
        self.btn_add.clicked.connect(lambda: self._open_add_dialog(self._clipboard_url()))
        wrap = QHBoxLayout()
        wrap.setContentsMargins(16, 0, 16, 0)
        wrap.addWidget(self.btn_add)
        lay.addLayout(wrap)
        lay.addSpacing(20)

        section = QLabel("LIBRARY")
        section.setObjectName("sectionLabel")
        lay.addWidget(section)
        lay.addSpacing(4)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = {}
        for fid, icon, label, _ in FILTERS:
            b = NavButton(icon, label)
            b.clicked.connect(lambda _=False, f=fid: self._set_filter(f))
            self.nav_group.addButton(b)
            self.nav_buttons[fid] = b
            lay.addWidget(b)
        self.btn_nav_all = self.nav_buttons["all"]
        self.btn_nav_active = self.nav_buttons["active"]
        self.btn_nav_completed = self.nav_buttons["completed"]
        self.btn_nav_queued = self.nav_buttons["queued"]
        self.btn_nav_all.setChecked(True)

        lay.addStretch()

        # Clipboard watch card
        lay.addWidget(self._side_card(
            "Clipboard watch",
            "Offers to download video links you copy.",
            self._make_sniff_toggle(),
        ))
        # Browser extension card
        self.bridge_dot = QLabel("●")
        self.bridge_dot.setStyleSheet(f"color: {styles.TEXT_MUTED}; font-size: 12px;")
        self.bridge_text_card = self._side_card("Browser grabber", "Starting…", self.bridge_dot)
        lay.addWidget(self.bridge_text_card)
        return sidebar

    def _side_card(self, title, text, right_widget):
        card = QFrame()
        card.setObjectName("sideCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer = QHBoxLayout()
        outer.setContentsMargins(14, 0, 14, 0)
        holder = QWidget()
        holder.setLayout(outer)
        outer.addWidget(card)
        lay = QHBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(10)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("sideCardTitle")
        d = QLabel(text)
        d.setObjectName("sideCardText")
        d.setWordWrap(True)
        txt.addWidget(t)
        txt.addWidget(d)
        lay.addLayout(txt, 1)
        lay.addWidget(right_widget, 0, Qt.AlignmentFlag.AlignVCenter)
        holder.desc = d
        holder.setContentsMargins(0, 4, 0, 4)
        return holder

    def _make_sniff_toggle(self):
        self.sniff_switch = ToggleSwitch(bool(get_config("clipboard_sniffing", True)))
        self.sniff_switch.setToolTip("Watch the clipboard for video links")
        self.sniff_switch.toggled.connect(self._set_sniffer)
        # Kept for older code paths: a button that flips the switch
        self.btn_toggle_sniff = self.sniff_switch
        return self.sniff_switch

    def _build_header(self):
        header = QWidget()
        header.setObjectName("header")
        lay = QHBoxLayout(header)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.page_title = QLabel("All downloads")
        self.page_title.setObjectName("pageTitle")
        self.page_subtitle = QLabel("")
        self.page_subtitle.setObjectName("pageSubtitle")
        titles.addWidget(self.page_title)
        titles.addWidget(self.page_subtitle)
        lay.addLayout(titles, 1)

        self.speed_pill = QLabel("↓ idle")
        self.speed_pill.setObjectName("speedPill")
        self.speed_pill.setToolTip("Total download speed")
        lay.addWidget(self.speed_pill, 0, Qt.AlignmentFlag.AlignVCenter)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("Search downloads   Ctrl+F")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(230)
        self.search_input.textChanged.connect(self._on_search)
        lay.addWidget(self.search_input, 0, Qt.AlignmentFlag.AlignVCenter)

        self.btn_bulk = QPushButton("⋯")
        self.btn_bulk.setObjectName("iconBtn")
        self.btn_bulk.setToolTip("Actions for all downloads")
        self.btn_bulk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_bulk.clicked.connect(self._show_bulk_menu)
        lay.addWidget(self.btn_bulk, 0, Qt.AlignmentFlag.AlignVCenter)

        btn_folder = QPushButton("📂")
        btn_folder.setObjectName("iconBtn")
        btn_folder.setToolTip("Open downloads folder")
        btn_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_folder.clicked.connect(self._open_downloads_folder)
        lay.addWidget(btn_folder, 0, Qt.AlignmentFlag.AlignVCenter)

        btn_settings = QPushButton("⚙")
        btn_settings.setObjectName("iconBtn")
        btn_settings.setToolTip("Settings (Ctrl+,)")
        btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_settings.clicked.connect(self._open_settings)
        lay.addWidget(btn_settings, 0, Qt.AlignmentFlag.AlignVCenter)
        return header

    def _build_grab_bar(self):
        self.grab_bar = QFrame()
        self.grab_bar.setObjectName("grabBar")
        self.grab_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self.grab_bar)
        lay.setContentsMargins(16, 6, 6, 6)
        lay.setSpacing(10)
        icon = QLabel("🔗")
        icon.setObjectName("grabIcon")
        lay.addWidget(icon)

        self.quick_input = QLineEdit()
        self.quick_input.setObjectName("grabInput")
        self.quick_input.setPlaceholderText("Paste a video or file link and press Enter")
        self.quick_input.returnPressed.connect(self._on_quick_paste_enter)
        self.quick_input.installEventFilter(self)
        lay.addWidget(self.quick_input, 1)

        btn_go = QPushButton("Download")
        btn_go.setProperty("class", "btn-primary")
        btn_go.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_go.setMinimumWidth(120)
        btn_go.clicked.connect(self._on_quick_paste_enter)
        lay.addWidget(btn_go)
        return self.grab_bar

    def eventFilter(self, obj, event):
        if obj is getattr(self, "quick_input", None):
            t = event.type()
            if t in (event.Type.FocusIn, event.Type.FocusOut):
                self.grab_bar.setProperty("focused", "true" if t == event.Type.FocusIn else "false")
                self.grab_bar.style().unpolish(self.grab_bar)
                self.grab_bar.style().polish(self.grab_bar)
        return super().eventFilter(obj, event)

    def _engine_text(self):
        try:
            import yt_dlp
            ver = yt_dlp.version.__version__
        except Exception:
            ver = "?"
        import shutil
        aria = "aria2c on" if get_config("use_aria2c", False) and shutil.which("aria2c") else "built-in engine"
        return (f"OmniDL {APP_VERSION}   ·   yt-dlp {ver}   ·   {aria}   ·   "
                f"{get_config('concurrent_fragments', 16)} parallel fragments   ·   "
                f"up to {get_config('max_concurrent_downloads', 3)} downloads at once")

    def _init_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+N"), self, activated=lambda: self._open_add_dialog(self._clipboard_url()))
        QShortcut(QKeySequence("Ctrl+L"), self, activated=lambda: (self.quick_input.setFocus(), self.quick_input.selectAll()))
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: (self.search_input.setFocus(), self.search_input.selectAll()))
        QShortcut(QKeySequence("Ctrl+,"), self, activated=self._open_settings)
        QShortcut(QKeySequence("Escape"), self.search_input, activated=lambda: (self.search_input.clear(), self.scroll_area.setFocus()))
        for i, (fid, *_rest) in enumerate(FILTERS, start=1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, activated=lambda f=fid: self._select_filter(f))

    def keyPressEvent(self, e):
        # Ctrl+V anywhere outside a text field: download the link on the clipboard
        if e.matches(QKeySequence.StandardKey.Paste) and not isinstance(QApplication.focusWidget(), QLineEdit):
            url = self._clipboard_url()
            if url:
                self._open_add_dialog(url)
                return
        super().keyPressEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "toasts"):
            self.toasts.reposition()

    # Drag a link from the browser onto the window
    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md.hasUrls() or md.hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        url = ""
        if md.hasUrls() and md.urls():
            u = md.urls()[0]
            url = u.toString() if not u.isLocalFile() else ""
        if not url and md.hasText():
            url = md.text().strip().splitlines()[0] if md.text().strip() else ""
        if url.startswith(("http://", "https://")):
            e.acceptProposedAction()
            self._open_add_dialog(url)

    @staticmethod
    def _clipboard_url():
        text = (QApplication.clipboard().text() or "").strip()
        return text if text.startswith(("http://", "https://")) and "\n" not in text and len(text) < 4096 else ""

    # ================================================================== services
    def _init_clipboard_sniffer(self):
        self.sniffer = ClipboardSniffer(self)
        self.sniffer.video_url_detected.connect(self._on_sniffer_detected)
        self.sniffer.start()

    def _set_sniffer(self, on):
        set_config("clipboard_sniffing", bool(on))
        self.sniffer.set_enabled(bool(on))
        self.toasts.show("Clipboard watch is on" if on else "Clipboard watch is off", "info", timeout=1800)

    def _toggle_sniffer(self):
        self.sniff_switch.setChecked(not self.sniff_switch.isChecked())

    def _init_bridge_server(self):
        self._ffmpeg_dialog_shown = False
        self.bridge = BridgeServer(parent=self)
        self.bridge.stream_captured.connect(self._on_stream_captured)
        self.bridge.start()
        self._refresh_bridge_card()

    def _refresh_bridge_card(self):
        ok = getattr(self.bridge, "httpd", None) is not None
        port = getattr(self.bridge, "port", "")
        self.bridge_dot.setStyleSheet(f"color: {styles.SUCCESS if ok else styles.WARNING}; font-size: 12px;")
        self.bridge_dot.setToolTip("Listening" if ok else "Not listening")
        self.bridge_text_card.desc.setText(
            f"Ready for the extension on port {port}." if ok else "Not running. Is another copy open?"
        )

    def _init_scheduler(self):
        self.scheduler = DownloadScheduler(parent=self)
        self.scheduler.trigger_download.connect(self._start_task_worker)
        self.scheduler.start()

    def _on_stream_captured(self, payload):
        url = payload.get("url", "").strip()
        title = payload.get("title", "").strip()
        headers = payload.get("headers", {})
        if not url:
            return
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self._open_add_dialog(initial_url=url, initial_title=title, initial_headers=headers)

    def _on_sniffer_detected(self, url):
        if get_config("auto_start_sniffed", False):
            self._create_task({"url": url, "quality": get_config("default_quality", "best"), "auto_start": True})
            self.toasts.show("Copied link added to downloads", "ok")
            return
        short = url if len(url) <= 64 else url[:61] + "…"
        self.toasts.show(f"Video link copied\n{short}", "link", "Download",
                         lambda u=url: self._open_add_dialog(u), timeout=9000)

    def _on_quick_paste_enter(self):
        url = self.quick_input.text().strip()
        if not url:
            self.quick_input.setFocus()
            return
        self.quick_input.clear()
        self._open_add_dialog(initial_url=url)

    def _open_add_dialog(self, initial_url="", initial_title="", initial_headers=None):
        if self._dialog is not None and self._dialog.isVisible():
            # One dialog at a time: offer the new link instead of stacking windows
            if initial_url:
                self.toasts.show("Finish the open download first, then add this one", "info", "Add next",
                                 lambda: self._open_add_dialog(initial_url, initial_title, initial_headers),
                                 timeout=9000)
            self._dialog.raise_()
            self._dialog.activateWindow()
            return
        dlg = AddDownloadDialog(self, initial_url=initial_url, initial_title=initial_title,
                                initial_headers=initial_headers)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dlg.download_requested.connect(self._create_task)
        dlg.finished.connect(self._on_dialog_closed)
        self._dialog = dlg
        dlg.open()  # window-modal without a nested event loop: the list keeps updating

    def _on_dialog_closed(self, *_):
        self._dialog = None

    def _open_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec()
        on = bool(get_config("clipboard_sniffing", True))
        self.sniff_switch.blockSignals(True)
        self.sniff_switch.setChecked(on)
        self.sniff_switch.knob = 1.0 if on else 0.0
        self.sniff_switch.blockSignals(False)
        self.sniffer.set_enabled(on)
        self.engine_lbl.setText(self._engine_text())
        self._start_queued_tasks()

    # ================================================================== tasks
    def _create_task(self, req):
        task_id = str(uuid.uuid4())[:8]
        url = req["url"]
        quality = req.get("quality", "best")

        category, cat_icon = "", ""
        if get_config("category_auto_assign", True):
            category, cat_icon = get_category_for_file(req.get("title") or url)
            if category == "Other" and quality != "direct":
                category = "Audio" if quality in ("mp3", "flac") else "Video"

        auto = req.get("auto_start", True)
        task_data = {
            "id": task_id,
            "url": url,
            "title": req.get("title") or "Resolving title…",
            "quality": quality,
            "destination": req.get("destination", get_config("download_dir")),
            "headers": req.get("headers", {}),
            "status": "Starting" if auto else "Queued",
            "output_path": "",
            "category": category,
            "category_icon": cat_icon,
        }
        self.tasks[task_id] = task_data
        self._add_task_widget(task_data)

        if auto:
            if self._active_count() < get_config("max_concurrent_downloads", 3):
                self._start_task_worker(task_id)
            else:
                self._set_status(task_id, "Queued (waiting)")
                self.toasts.show("Added to the queue: it starts when a slot frees up", "info", timeout=2500)
        self._save_state()

    def _make_widget(self, task_data):
        w = TaskWidget(task_data)
        w.pause_requested.connect(self._pause_task)
        w.resume_requested.connect(self._start_task_worker)
        w.cancel_requested.connect(self._cancel_task)
        w.delete_requested.connect(self._delete_task)
        self.widgets[task_data["id"]] = w
        self._kinds[task_data["id"]] = status_kind(task_data.get("status"))
        return w

    def _add_task_widget(self, task_data):
        w = self._make_widget(task_data)
        self.list_layout.insertWidget(0, w)
        self._apply_filter()

    def _active_count(self):
        return sum(1 for w in self.workers.values() if w.isRunning() or not w.isFinished())

    def _start_task_worker(self, task_id):
        if task_id not in self.tasks:
            return
        if task_id in self.workers:
            return  # already running: a double click must not start a second download
        if any(w.task_id == task_id and w.isRunning() for w in self._retired):
            # The paused worker is still letting go of the file: start once it has
            self._set_status(task_id, "Starting")
            QTimer.singleShot(150, lambda: self._resume_when_free(task_id))
            return
        task = self.tasks[task_id]

        worker = DownloadWorker(
            task_id=task_id,
            url=task["url"],
            quality=task.get("quality", "best"),
            destination=task.get("destination"),
            title=task.get("title"),
            headers=task.get("headers", {})
        )
        worker.progress_updated.connect(self._on_worker_progress)
        worker.status_changed.connect(self._on_worker_status)
        worker.download_finished.connect(self._on_worker_finished)
        worker.download_failed.connect(self._on_worker_failed)
        worker.finished.connect(self._on_thread_ended)

        self.workers[task_id] = worker
        self._set_status(task_id, "Starting")
        worker.start()

    def _resume_when_free(self, task_id):
        if task_id in self.tasks and task_id not in self.workers and \
                status_kind(self.tasks[task_id].get("status")) == "active":
            self._start_task_worker(task_id)

    def _is_current(self, task_id):
        """Signals from a worker that was paused or replaced are ignored."""
        w = self.sender()
        return w is None or self.workers.get(task_id) is w

    def _on_worker_progress(self, task_id, percent, speed_str, eta_str, down_str, tot_str):
        if not self._is_current(task_id):
            return
        status = self.tasks.get(task_id, {}).get("status", "").lower()
        if any(k in status for k in ("connecting", "starting", "retrying")):
            self._set_status(task_id, "Downloading")  # bytes are flowing: say so
        w = self.widgets.get(task_id)
        if w is not None:
            w.update_progress(percent, speed_str, eta_str, down_str, tot_str)

    def _on_worker_status(self, task_id, status):
        if not self._is_current(task_id):
            return
        self._set_status(task_id, status)

    def _set_status(self, task_id, status):
        if task_id in self.tasks:
            self.tasks[task_id]["status"] = status
        w = self.widgets.get(task_id)
        if w is not None:
            w.update_status(status)
        kind = status_kind(status)
        if self._kinds.get(task_id) != kind:
            self._kinds[task_id] = kind
            self._apply_filter()
            self._save_state()

    def _on_worker_finished(self, task_id, output_path):
        if not self._is_current(task_id):
            return
        self.workers.pop(task_id, None)
        filename = os.path.basename(output_path)
        if task_id in self.tasks:
            t = self.tasks[task_id]
            t["output_path"] = output_path
            t["title"] = filename
            if get_config("category_auto_assign", True):
                cat, cat_icon = get_category_for_file(filename)
                t["category"], t["category_icon"] = cat, cat_icon
            w = self.widgets.get(task_id)
            if w is not None:
                w.set_title(filename)
                w.set_category(t.get("category", ""))
                w.set_finished(output_path)
        self._set_status(task_id, "Completed")
        self._save_state()
        self._start_queued_tasks()
        self.toasts.show(f"Downloaded {filename}", "ok", "Open folder",
                         lambda p=output_path: self._reveal(p), timeout=6000)
        self._notify_tray("Download complete", filename)

    def _on_worker_failed(self, task_id, err):
        if not self._is_current(task_id):
            return
        self.workers.pop(task_id, None)
        self._set_status(task_id, "Failed")
        self._save_state()
        self._start_queued_tasks()
        title = self.tasks.get(task_id, {}).get("title", task_id)
        reason = (err or "").replace("ERROR: ", "").strip().splitlines()[0][:200] if err else "Unknown error"
        self.toasts.show(f"Couldn't download {title}\n{reason}", "error", "Retry",
                         lambda: self._start_task_worker(task_id), timeout=9000)
        if is_ffmpeg_missing_message(err) and not self._ffmpeg_dialog_shown:
            # A missing FFmpeg is fixable by the user, so say so up front. Once is enough: a playlist
            # would otherwise open one window for every item.
            self._ffmpeg_dialog_shown = True
            show_ffmpeg_missing_dialog(self, err)

    def _on_thread_ended(self):
        w = self.sender()
        self._retired.discard(w)
        # A worker that stopped without finishing or failing (cancelled) frees its slot here
        for tid, cur in list(self.workers.items()):
            if cur is w:
                self.workers.pop(tid, None)
        if w is not None:
            w.deleteLater()
        self._start_queued_tasks()

    def _retire(self, task_id):
        w = self.workers.pop(task_id, None)
        if w is not None:
            w.cancel()
            if w.isRunning():
                self._retired.add(w)  # keep a reference: dropping a running QThread crashes the app

    def _start_queued_tasks(self):
        max_concurrent = get_config("max_concurrent_downloads", 3)
        active = self._active_count()
        # Oldest first: the list shows newest on top, tasks dict keeps insertion order
        for task_id, task in list(self.tasks.items()):
            if active >= max_concurrent:
                break
            if status_kind(task.get("status")) == "queued" and task_id not in self.workers:
                self._start_task_worker(task_id)
                active += 1

    def _pause_task(self, task_id):
        self._retire(task_id)
        if task_id in self.tasks:
            self._set_status(task_id, "Paused")
        self._save_state()
        self._start_queued_tasks()

    def _cancel_task(self, task_id):
        self._retire(task_id)
        self._delete_task(task_id)

    def _delete_task(self, task_id):
        self._retire(task_id)
        w = self.widgets.pop(task_id, None)
        if w is not None:
            self.list_layout.removeWidget(w)
            w.hide()
            w.deleteLater()
        self.tasks.pop(task_id, None)
        self._kinds.pop(task_id, None)
        self._save_state()
        self._apply_filter()
        self._start_queued_tasks()

    # ================================================================== bulk actions
    def _show_bulk_menu(self):
        m = QMenu(self)
        n_active = sum(1 for k in self._kinds.values() if k == "active")
        n_paused = sum(1 for k in self._kinds.values() if k in ("paused", "queued"))
        n_failed = sum(1 for k in self._kinds.values() if k == "failed")
        n_done = sum(1 for k in self._kinds.values() if k == "done")
        a = m.addAction(f"Pause all ({n_active})", self._pause_all); a.setEnabled(n_active > 0)
        a = m.addAction(f"Resume all ({n_paused})", self._resume_all); a.setEnabled(n_paused > 0)
        a = m.addAction(f"Retry failed ({n_failed})", self._retry_failed); a.setEnabled(n_failed > 0)
        m.addSeparator()
        a = m.addAction(f"Clear completed ({n_done})", self._clear_completed); a.setEnabled(n_done > 0)
        a = m.addAction(f"Clear failed ({n_failed})", self._clear_failed); a.setEnabled(n_failed > 0)
        m.addSeparator()
        m.addAction("Open downloads folder", self._open_downloads_folder)
        m.exec(self.btn_bulk.mapToGlobal(self.btn_bulk.rect().bottomLeft()))

    def _pause_all(self):
        for tid in [t for t, k in self._kinds.items() if k == "active"]:
            self._pause_task(tid)

    def _resume_all(self):
        for tid in [t for t, k in self._kinds.items() if k in ("paused", "queued")]:
            self._set_status(tid, "Queued")
        self._start_queued_tasks()

    def _retry_failed(self):
        for tid in [t for t, k in self._kinds.items() if k == "failed"]:
            self._set_status(tid, "Queued")
        self._start_queued_tasks()

    def _clear_completed(self):
        self._clear_kind("done")

    def _clear_failed(self):
        self._clear_kind("failed")

    def _clear_kind(self, kind):
        ids = [t for t, k in self._kinds.items() if k == kind]
        self.scroll_widget.setUpdatesEnabled(False)
        for tid in ids:
            self._delete_task(tid)
        self.scroll_widget.setUpdatesEnabled(True)
        if ids:
            self.toasts.show(f"Removed {len(ids)} from the list (files are kept)", "info", timeout=2500)

    # ================================================================== filter & stats
    def _select_filter(self, filter_id):
        self.nav_buttons[filter_id].setChecked(True)
        self._set_filter(filter_id)

    def _set_filter(self, filter_id):
        self.current_filter = filter_id
        self.page_title.setText(dict((f[0], f[2]) for f in FILTERS)[filter_id])
        self._apply_filter()
        self.scroll_area.verticalScrollBar().setValue(0)

    def _on_search(self, text):
        self._search = text.strip()
        self._apply_filter()

    def _apply_filter(self):
        visible = 0
        self.scroll_widget.setUpdatesEnabled(False)
        for task_id, w in self.widgets.items():
            kind = self._kinds.get(task_id) or status_kind(self.tasks.get(task_id, {}).get("status"))
            show = self.current_filter == "all" or KIND_TO_FILTER.get(kind) == self.current_filter
            if show and self._search:
                show = w.matches(self._search)
            if w.isVisibleTo(self.scroll_widget) != show:
                w.setVisible(show)
            visible += show
        self.empty_label.set_mode(self.current_filter, bool(self._search))
        self.empty_label.setVisible(visible == 0)
        self.scroll_widget.setUpdatesEnabled(True)
        self._refresh_counts()

    def _refresh_counts(self):
        counts = {"all": len(self.tasks), "active": 0, "queued": 0, "completed": 0, "failed": 0}
        for k in self._kinds.values():
            counts[KIND_TO_FILTER.get(k, "active")] += 1
        for fid, b in self.nav_buttons.items():
            b.set_count(counts[fid])
        parts = []
        if counts["active"]:
            parts.append(f"{counts['active']} downloading")
        if counts["queued"]:
            parts.append(f"{counts['queued']} waiting")
        if counts["completed"]:
            parts.append(f"{counts['completed']} completed")
        if counts["failed"]:
            parts.append(f"{counts['failed']} failed")
        self.page_subtitle.setText("  ·  ".join(parts) if parts else "Paste a link to start")
        self._counts = counts

    def _update_stats(self):
        speed = 0.0
        for w in self.workers.values():
            try:
                speed += float(getattr(w, "speed_bps", 0) or 0)
            except Exception:
                pass
        self.speed_pill.setText(f"↓ {format_bytes(speed)}/s" if speed > 0 else "↓ idle")
        self.speed_pill.setStyleSheet(f"color: {styles.ACCENT_2};" if speed > 0 else "")
        done = sum(1 for k in self._kinds.values() if k == "done")
        self.totals_lbl.setText(f"{len(self.tasks)} in list   ·   {done} completed")
        tray = getattr(self, "tray", None)
        if tray is not None:
            active = len(self.workers)
            tray.setToolTip(f"OmniDL: {active} downloading, {format_bytes(speed)}/s" if active else "OmniDL: idle")

    def _notify_tray(self, title, text):
        tray = getattr(self, "tray", None)
        if tray is not None and get_config("notifications_enabled", True) and not self.isActiveWindow():
            tray.showMessage(title, text, tray.MessageIcon.Information, 4000)

    # ================================================================== files
    def _open_downloads_folder(self):
        d = get_config("download_dir")
        os.makedirs(d, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def _reveal(self, path):
        from ui.task_widget import reveal_in_folder
        reveal_in_folder(path)

    # ================================================================== persistence
    def _load_saved_history(self):
        history = load_history()
        self.scroll_widget.setUpdatesEnabled(False)
        for item in history:
            if not isinstance(item, dict) or "id" not in item or "url" not in item:
                continue
            # Nothing runs after a restart: anything that was mid-download is paused, not "Downloading" forever
            if status_kind(item.get("status")) == "active":
                item["status"] = "Paused"
            task_id = item["id"]
            self.tasks[task_id] = item
            w = self._make_widget(item)
            if item.get("status") == "Completed":
                w.set_finished(item.get("output_path", ""))
            self.list_layout.addWidget(w)
        self.scroll_widget.setUpdatesEnabled(True)
        self._apply_filter()

    def _save_state(self):
        self._save_timer.start()

    def _write_history(self):
        save_history(list(self.tasks.values()))

    def closeEvent(self, e):
        self._save_timer.stop()
        self._write_history()
        for tid in list(self.workers):
            self._retire(tid)
        for w in list(self._retired):
            w.wait(1500)
        try:
            self.bridge.stop()
        except Exception:
            pass
        super().closeEvent(e)
