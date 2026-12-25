"""ADB Manager 2.0 (PySide6). Replaces app.py at the end of the 2.0 work; until then both run side by side."""
import sys
import threading
import time

from PySide6.QtWidgets import QApplication

import adbcore as core
import updater
from qtui import theme
from qtui.window import Window


def main(argv):
    if core.WIN:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("amanbayoff.adb-manager")  # own taskbar icon
    app = QApplication(argv)
    app.setStyle("Fusion")  # same base everywhere; the Windows 11 look is ours (qtui/theme.py)
    if "--selftest" in argv:  # the updater runs the new exe this way before keeping it
        theme.use(False, "#2f6bff")
        return 0 if not theme.pix("home").isNull() else 1
    if getattr(sys, "frozen", False):  # the previous version, kept for a rollback, is no longer needed
        threading.Thread(target=lambda: [time.sleep(3), updater.cleanup(sys.executable)], daemon=True).start()
    win = Window()
    win.show()
    win.startup()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
