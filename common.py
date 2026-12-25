"""Constants and small helpers shared by the window modules."""
import os
import sys

import adbcore as core
import i18n
from i18n import t

# --- design system (colors measured from docs/design/design.png) ---
ACCENTS = ["#2f6bff", "#9660ec", "#247eca", "#27a565", "#fe9a2c", "#f6595b", "#667093"]
THEMES = {
    "light": dict(bg="#f2f4f7", side="#eef1f6", card="#ffffff", border="#e4e8ef", fg="#1b2230", dim="#64748b",
                  field="#ffffff", head="#f5f7fa", ok="#15803d", okbg="#dcfce7", warn="#b45309", warnbg="#fef3c7",
                  err="#dc2626", errbg="#fee2e2", info="#1d4ed8", infobg="#dbeafe"),
    "dark": dict(bg="#0d1117", side="#131a24", card="#182230", border="#283546", fg="#e6edf3", dim="#8b949e",
                 field="#1f2a39", head="#1c2635", ok="#56d364", okbg="#12341d", warn="#e3b341", warnbg="#3a2d0a",
                 err="#f85149", errbg="#3c1618", info="#79c0ff", infobg="#163252"),
}
WHITE = "#ffffff"
# Segoe MDL2 Assets glyphs (Windows 10/11); elsewhere plain Unicode
ICONS = {"overview": ("", "⌂"), "devices": ("", "▯"), "apps": ("", "▦"), "files": ("", "▤"),
         "mirror": ("", "▭"), "tools": ("", "✎"), "journal": ("", "≡"), "settings": ("", "⚙"),
         "diag": ("\uE9D9", "♥"), "refresh": ("", "↻"), "search": ("", "⌕"), "theme": ("", "☀"), "up": ("\uE74A", "↑")}


SECTIONS = ["overview", "devices", "apps", "files", "mirror", "tools", "diag", "journal", "settings"]
SUBS = ["general", "look", "adb", "cache", "about"]
KINDS = ["user", "system", "disabled", "removed", "all"]
ROOT = "/sdcard"  # Files page start folder
URL = f"https://github.com/{core.REPO}"
DEFAULTS = dict(auto_update=True, theme="system", lang="ru", accent=ACCENTS[0], font_size=9, alpha=100, quiet=False,
                adb="folder", kill_adb=False, keep_history=True, backup_apk=True,
                scrcpy_size=0, scrcpy_fps=0, scrcpy_bitrate=0, scrcpy_off=False, scrcpy_awake=False, scrcpy_touches=False, app_view="phone")


CHOICES = dict(theme=("light", "dark", "system"), lang=tuple(i18n.LANGS), accent=tuple(ACCENTS), app_view=("phone", "wide"))
LIMITS = dict(font_size=(8, 10), alpha=(50, 100))  # font above 10 clips buttons at the 700x480 minimum size
QUICK = ["getprop ro.product.model", "dumpsys battery", "pm list packages -3", "df -h", "wm density"]  # shell only: fastboot ones fail in Shell mode
NAV_KEYS = ("Left", "Right", "Up", "Down", "Prior", "Next", "Home", "End")
ICON_RETRY = 30  # s: pause before a phone without helper result is asked again
PIC, ICON = 110, 48  # px: device picture on the overview, app icon in the list (older helpers made 96 px ones, shrunk on load)
OPT_COLS = ("ver", "state")  # dropped first when the window is narrow
MAX_LINES = 5000  # console keeps the tail only: logcat never ends
ACTIONS = {"uninstall": core.uninstall, "restore": core.restore, "disable": core.disable, "enable": core.enable}
CONFIRM = ("uninstall", "disable")  # these ask first (i18n confirm.<key>, undo.<key>)


def human(n):
    """Size for people: KB, MB or GB."""
    return t("gb", n=n / 1e9) if n >= 1e9 else t("mb", n=n / 1e6) if n >= 1e6 else t("kb", n=n / 1e3) if n >= 1e3 else t("bytes", n=n)

RESET_WORD = "\u0421\u0411\u0420\u041e\u0421"  # СБРОС, in both languages (escaped: no Russian text in code)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart(on=None):
    """"Start with Windows" (HKCU Run entry of this exe): set it if on is given, return whether it is set.
    None where it cannot work: not Windows, or not the built exe (a .py path would start nothing)."""
    if not (core.WIN and getattr(sys, "frozen", False)):
        return None
    try:
        import winreg
        if on is None:  # read only: a read must not need write access
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY)
        else:  # a fresh profile may have no Run key yet
            k = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE)
        with k:
            if on:
                winreg.SetValueEx(k, "ADB Manager", 0, winreg.REG_SZ, f'"{sys.executable}"')
            elif on is not None:
                try:
                    winreg.DeleteValue(k, "ADB Manager")
                except FileNotFoundError:
                    pass
            try:
                return winreg.QueryValueEx(k, "ADB Manager")[0] == f'"{sys.executable}"'  # moved exe: not set
            except FileNotFoundError:
                return False
    except FileNotFoundError:  # no Run key: not set, can be turned on
        return False
    except OSError:
        return None


def res(name):
    """A file built into the exe (PyInstaller --add-data) or next to app.py."""
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)

