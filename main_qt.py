"""ADB Manager: start of the program."""
import shutil
import sys
import threading
import time

from PySide6.QtWidgets import QApplication, QMessageBox

import adbcore as core
import i18n
import shortcut
import updater
from qtui import config, theme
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
    start = shortcut.parse(argv)
    if start:  # a desktop shortcut of a phone app: only its window, not ours
        cfg = config.load()
        i18n.LANG = cfg["lang"]
        core.ADB = cfg["adb"] == "path" and shutil.which("adb") or core.find_adb()
        err = shortcut.launch(start, cfg)
        if err:
            QMessageBox.warning(None, "ADB Manager", err)
        return int(bool(err))
    if getattr(sys, "frozen", False):  # the previous version, kept for a rollback, is no longer needed
        threading.Thread(target=lambda: [time.sleep(3), updater.cleanup(sys.executable)], daemon=True).start()
    win = Window()
    win.show()
    win.startup()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
