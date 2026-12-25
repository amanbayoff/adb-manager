"""ADB Manager 2.0 (PySide6). Replaces app.py at the end of the 2.0 work; until then both run side by side."""
import sys

from PySide6.QtWidgets import QApplication

import adbcore as core
from i18n import t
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
    core.log(t("log.start", v=core.VERSION))
    win = Window()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
