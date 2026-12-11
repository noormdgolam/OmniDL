"""OmniDL visual system: one palette, one stylesheet, used by every window and dialog."""

# Palette (kept in one place so widgets that paint themselves match the stylesheet)
BG = "#0b0d12"          # window
SURFACE = "#12151c"     # sidebar, header, cards
SURFACE_2 = "#181c25"   # raised / hover
SURFACE_3 = "#202532"   # inputs, pressed
BORDER = "#232838"
BORDER_STRONG = "#2e3446"
TEXT = "#e8ebf2"
TEXT_DIM = "#9aa3b5"
TEXT_MUTED = "#646d80"
ACCENT = "#7c6cff"      # violet
ACCENT_2 = "#22d3ee"    # cyan (gradient end)
ACCENT_SOFT = "rgba(124, 108, 255, 0.14)"
SUCCESS = "#34d399"
WARNING = "#fbbf24"
DANGER = "#f87171"
INFO = "#60a5fa"

# State colours for progress bars, chips and icons
STATE_COLORS = {
    "active": (ACCENT, ACCENT_2),
    "done": (SUCCESS, "#6ee7b7"),
    "paused": (WARNING, "#fcd34d"),
    "failed": (DANGER, "#fca5a5"),
    "queued": ("#64748b", "#94a3b8"),
}

CATEGORY_COLORS = {
    "Video": "#7c6cff",
    "Audio": "#f472b6",
    "Documents": "#60a5fa",
    "Archives": "#fbbf24",
    "Programs": "#34d399",
    "Images": "#22d3ee",
    "Other": "#94a3b8",
}

FONT_STACK = "'Segoe UI Variable Text', 'Segoe UI', 'Inter', 'SF Pro Text', -apple-system, Roboto, sans-serif"

MODERN_DARK_THEME = f"""
* {{
    font-family: {FONT_STACK};
    font-size: 13px;
    outline: none;
}}

QMainWindow, QDialog {{
    background-color: {BG};
    color: {TEXT};
}}

QWidget {{
    color: {TEXT};
}}

QWidget#appRoot, QWidget#content, QWidget#listHost, QScrollArea, QScrollArea > QWidget > QWidget {{
    background-color: {BG};
}}

QLabel {{
    background: transparent;
}}

QToolTip {{
    background-color: {SURFACE_3};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 6px;
    padding: 6px 8px;
}}

/* ---------- Sidebar ---------- */
#sidebar {{
    background-color: {SURFACE};
    border-right: 1px solid {BORDER};
}}

#brandName {{
    font-size: 17px;
    font-weight: 700;
    color: {TEXT};
}}

#brandPill {{
    background-color: {ACCENT_SOFT};
    color: #b9b0ff;
    border-radius: 6px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: 700;
}}

#brandTag {{
    color: {TEXT_MUTED};
    font-size: 11px;
}}

#sectionLabel {{
    color: {TEXT_MUTED};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    padding: 0 22px;
}}

QPushButton#navBtn {{
    background-color: transparent;
    border: none;
    border-radius: 8px;
    margin: 0 12px;
    padding: 0;
    text-align: left;
}}

QPushButton#navBtn:hover {{
    background-color: {SURFACE_2};
}}

QPushButton#navBtn:checked {{
    background-color: {ACCENT_SOFT};
}}

QLabel#navIcon {{
    color: {TEXT_DIM};
    font-size: 14px;
}}

QLabel#navText {{
    color: {TEXT_DIM};
    font-weight: 600;
}}

QPushButton#navBtn:checked QLabel#navText, QPushButton#navBtn:checked QLabel#navIcon {{
    color: {TEXT};
}}

QLabel#navCount {{
    color: {TEXT_MUTED};
    background-color: {SURFACE_3};
    border-radius: 9px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
}}

QPushButton#navBtn:checked QLabel#navCount {{
    color: #ffffff;
    background-color: {ACCENT};
}}

#sideCard {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

#sideCardTitle {{
    font-weight: 700;
    font-size: 12px;
    color: {TEXT};
}}

#sideCardText {{
    color: {TEXT_MUTED};
    font-size: 11px;
}}

/* ---------- Header ---------- */
#header {{
    background-color: {BG};
}}

#pageTitle {{
    font-size: 22px;
    font-weight: 700;
    color: {TEXT};
}}

#pageSubtitle {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

#speedPill {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 15px;
    padding: 5px 12px;
    color: {TEXT_DIM};
    font-weight: 600;
    font-size: 12px;
}}

#grabBar {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}

#grabBar[focused="true"] {{
    border: 1px solid {ACCENT};
}}

QLineEdit#grabInput {{
    background: transparent;
    border: none;
    padding: 6px 4px;
    font-size: 14px;
}}

QLabel#grabIcon {{
    color: {TEXT_MUTED};
    font-size: 16px;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    background-color: {SURFACE_2};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {SURFACE_3};
    border-color: #3a4258;
}}

QPushButton:pressed {{
    background-color: {BORDER};
}}

QPushButton:disabled {{
    color: {TEXT_MUTED};
    background-color: {SURFACE};
    border-color: {BORDER};
}}

QPushButton:focus {{
    border-color: {ACCENT};
}}

QPushButton[class="btn-primary"] {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 #5b8cff);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.10);
}}

QPushButton[class="btn-primary"]:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8f80ff, stop:1 #6d9aff);
}}

QPushButton[class="btn-primary"]:pressed {{
    background-color: {ACCENT};
}}

QPushButton[class="btn-primary"]:disabled {{
    background-color: {SURFACE_3};
    color: {TEXT_MUTED};
}}

QPushButton[class="btn-blue"] {{
    background-color: {ACCENT_SOFT};
    color: #c6bfff;
    border: 1px solid rgba(124, 108, 255, 0.35);
}}

QPushButton[class="btn-blue"]:hover {{
    background-color: rgba(124, 108, 255, 0.24);
    color: #ffffff;
}}

QPushButton[class="btn-secondary"] {{
    background-color: {SURFACE_2};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
}}

QPushButton[class="btn-ghost"] {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {TEXT_DIM};
}}

QPushButton[class="btn-ghost"]:hover {{
    background-color: {SURFACE_2};
    color: {TEXT};
}}

QPushButton[class="btn-danger"] {{
    background-color: rgba(248, 113, 113, 0.10);
    color: {DANGER};
    border: 1px solid rgba(248, 113, 113, 0.30);
}}

QPushButton[class="btn-danger"]:hover {{
    background-color: {DANGER};
    color: #ffffff;
}}

/* Small square icon buttons on cards */
QPushButton#iconBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    color: {TEXT_DIM};
    padding: 0;
    font-size: 14px;
    min-width: 32px; max-width: 32px;
    min-height: 32px; max-height: 32px;
}}

QPushButton#iconBtn:hover {{
    background-color: {SURFACE_3};
    border-color: {BORDER_STRONG};
    color: {TEXT};
}}

QPushButton#iconBtn[danger="true"]:hover {{
    background-color: rgba(248, 113, 113, 0.14);
    border-color: rgba(248, 113, 113, 0.35);
    color: {DANGER};
}}

QPushButton#pillBtn {{
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
}}

/* ---------- Inputs ---------- */
QLineEdit, QSpinBox, QTextEdit, QPlainTextEdit {{
    background-color: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 9px;
    padding: 8px 12px;
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
}}

QLineEdit:hover, QSpinBox:hover, QTextEdit:hover {{
    border-color: #3a4258;
}}

QLineEdit:focus, QSpinBox:focus, QTextEdit:focus {{
    border-color: {ACCENT};
}}

QLineEdit#searchInput {{
    background-color: {SURFACE};
    border-radius: 10px;
    padding: 7px 12px;
}}

QSpinBox::up-button, QSpinBox::down-button {{
    width: 18px;
    border: none;
    background: transparent;
}}

QComboBox {{
    background-color: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 9px;
    padding: 7px 12px;
    min-height: 20px;
}}

QComboBox:hover, QComboBox:focus {{
    border-color: {ACCENT};
}}

QComboBox::drop-down {{
    border: none;
    width: 26px;
}}

QComboBox QAbstractItemView {{
    background-color: {SURFACE_2};
    color: {TEXT};
    selection-background-color: {ACCENT_SOFT};
    selection-color: #ffffff;
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 4px;
    outline: none;
}}

QCheckBox {{
    color: {TEXT};
    spacing: 9px;
    background: transparent;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border: 1px solid {BORDER_STRONG};
    border-radius: 5px;
    background-color: {SURFACE};
}}

QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}

QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}

QSlider::groove:horizontal {{
    height: 4px;
    background: {SURFACE_3};
    border-radius: 2px;
}}

QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    background: #ffffff;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}}

/* ---------- Tabs / groups (settings) ---------- */
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 12px;
    background-color: {SURFACE};
    top: -1px;
    padding: 10px;
}}

QTabBar::tab {{
    background: transparent;
    color: {TEXT_DIM};
    padding: 8px 14px;
    margin-right: 4px;
    border-radius: 8px;
    font-weight: 600;
}}

QTabBar::tab:hover {{
    color: {TEXT};
    background-color: {SURFACE_2};
}}

QTabBar::tab:selected {{
    color: #ffffff;
    background-color: {ACCENT_SOFT};
}}

QTabWidget QWidget {{
    background-color: {SURFACE};
}}

QTabWidget QTabBar {{
    background-color: transparent;
}}

QTabWidget QLineEdit, QTabWidget QSpinBox, QTabWidget QComboBox, QTabWidget QTextEdit {{
    background-color: {BG};
}}

QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 14px;
    padding: 12px 10px 10px 10px;
    font-weight: 700;
    color: {TEXT_DIM};
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}}

/* ---------- Scrollbars ---------- */
QScrollArea {{
    border: none;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 0;
}}

QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    min-height: 32px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background: #4a5370;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0px;
    background: transparent;
}}

QScrollBar:horizontal {{
    height: 0px;
}}

/* ---------- Download cards ---------- */
#taskCard {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}

#taskCard:hover {{
    background-color: #141821;
    border-color: {BORDER_STRONG};
}}

QLabel#cardTitle {{
    font-weight: 600;
    font-size: 14px;
    color: {TEXT};
}}

QLabel#cardMeta {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

QLabel#cardStats {{
    color: {TEXT_DIM};
    font-size: 12px;
}}

QLabel#cardPercent {{
    color: {TEXT};
    font-size: 12px;
    font-weight: 700;
}}

QLabel#chip {{
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#chip[state="active"] {{ background-color: rgba(124, 108, 255, 0.16); color: #b9b0ff; }}
QLabel#chip[state="done"]   {{ background-color: rgba(52, 211, 153, 0.14); color: {SUCCESS}; }}
QLabel#chip[state="paused"] {{ background-color: rgba(251, 191, 36, 0.14); color: {WARNING}; }}
QLabel#chip[state="failed"] {{ background-color: rgba(248, 113, 113, 0.14); color: {DANGER}; }}
QLabel#chip[state="queued"] {{ background-color: rgba(148, 163, 184, 0.14); color: #b6c0d0; }}

/* ---------- Empty state ---------- */
QLabel#emptyTitle {{
    font-size: 18px;
    font-weight: 700;
    color: {TEXT};
}}

QLabel#emptyText {{
    color: {TEXT_MUTED};
    font-size: 13px;
}}

QLabel#kbd {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER_STRONG};
    border-bottom-width: 2px;
    border-radius: 6px;
    padding: 2px 7px;
    color: {TEXT_DIM};
    font-size: 11px;
    font-weight: 600;
}}

QLabel#kbdHint {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

/* ---------- Toasts ---------- */
#toast {{
    background-color: {SURFACE_3};
    border: 1px solid {BORDER_STRONG};
    border-radius: 12px;
}}

QLabel#toastText {{
    color: {TEXT};
    font-size: 13px;
}}

QLabel#toastIcon {{
    font-size: 15px;
}}

/* ---------- Menus ---------- */
QMenu {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER_STRONG};
    border-radius: 10px;
    padding: 6px;
}}

QMenu::item {{
    padding: 7px 28px 7px 12px;
    border-radius: 6px;
    color: {TEXT};
}}

QMenu::item:selected {{
    background-color: {ACCENT_SOFT};
}}

QMenu::item:disabled {{
    color: {TEXT_MUTED};
}}

QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 5px 8px;
}}

/* ---------- Footer ---------- */
QStatusBar {{
    background-color: {SURFACE};
    color: {TEXT_MUTED};
    border-top: 1px solid {BORDER};
    font-size: 11px;
}}

QStatusBar QLabel {{
    color: {TEXT_MUTED};
    font-size: 11px;
    padding: 0 8px;
}}

/* ---------- Add download dialog ---------- */
QLabel#dlgTitle {{
    font-size: 18px;
    font-weight: 700;
    color: {TEXT};
}}

QLabel#dlgSubtitle {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

#previewCard {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}

QLabel#thumb {{
    background-color: {SURFACE_3};
    border-radius: 10px;
    color: {TEXT_MUTED};
    font-size: 22px;
}}

QLabel#previewTitle {{
    font-weight: 700;
    font-size: 14px;
    color: {TEXT};
}}

QLabel#metaChip {{
    background-color: {SURFACE_3};
    color: {TEXT_DIM};
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#fieldLabel {{
    color: {TEXT_DIM};
    font-weight: 600;
    font-size: 12px;
}}

QLabel#statusText {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

QLabel#statusText[tone="ok"] {{ color: {SUCCESS}; }}
QLabel#statusText[tone="warn"] {{ color: {WARNING}; }}
QLabel#statusText[tone="busy"] {{ color: #b9b0ff; }}

#playlistFrame {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

#playlistFrame QWidget {{
    background-color: {SURFACE};
}}
"""
