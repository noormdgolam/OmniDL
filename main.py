import sys
import os

# Prevent crash in PyInstaller --noconsole when print() is called
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

def excepthook(exc_type, exc_value, exc_tb):
    import traceback
    try:
        with open(os.path.join(os.path.expanduser("~"), ".omni_downloader", "crash.log"), "w", encoding="utf-8") as f:
            traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
    except Exception:
        pass
sys.excepthook = excepthook

from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtCore import Qt

from ui.main_window import MainWindow
from core.config import ensure_dirs, get_config

def setup_both_screens():
    """Register the Both Screens helper for the browser extension (in the background, never blocks or crashes the app)."""
    import threading
    from core.both_screens import setup

    def run():
        try:
            setup()
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


def resource_path(rel):
    """Works from source and from the PyInstaller one-file EXE."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def main():
    ensure_dirs()
    setup_both_screens()
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("OmniDL Pro")
    app.setOrganizationName("OmniSuite")
    app.setStyle("Fusion")

    icon_file = resource_path(os.path.join("assets", "icon.ico"))
    app_icon = QIcon(icon_file) if os.path.exists(icon_file) else QIcon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    window = MainWindow()
    window.show()
    window.raise_()
    window.activateWindow()

    # System tray
    tray = QSystemTrayIcon(window)
    tray.setIcon(app_icon if not app_icon.isNull()
                 else window.style().standardIcon(window.style().StandardPixmap.SP_ArrowDown))
    tray.setToolTip("OmniDL: idle")
    window.tray = tray

    def show_window():
        window.showNormal()
        window.raise_()
        window.activateWindow()

    tray.activated.connect(
        lambda reason: show_window() if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                                                   QSystemTrayIcon.ActivationReason.DoubleClick) else None)

    tray_menu = QMenu()
    tray_menu.addAction("Show OmniDL", show_window)
    tray_menu.addAction("New download", lambda: (show_window(), window._open_add_dialog(window._clipboard_url())))
    tray_menu.addAction("Pause all", window._pause_all)
    tray_menu.addAction("Open downloads folder", window._open_downloads_folder)
    tray_menu.addSeparator()
    tray_menu.addAction("Exit", app.quit)
    tray.setContextMenu(tray_menu)
    tray.show()

    app.aboutToQuit.connect(lambda: window.close())
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
