"""Desktop shortcut of one phone app: "adb-manager.exe --app <package> --phone <serial number>" opens it in its own window."""
import os
import re
import struct
import subprocess
import sys
import time

import adbcore as core
import tools
from i18n import t

BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# The values come in the environment, never inside the script. WScript.Shell cannot write a file name outside the
# Windows code page, so the shortcut is made under a plain name and renamed.
SCRIPT = """$ErrorActionPreference = 'Stop'
$dir = if ($env:ADBM_DIR) { $env:ADBM_DIR } else { [Environment]::GetFolderPath('Desktop') }
$tmp = Join-Path $dir 'adbm-new.lnk'
$l = (New-Object -ComObject WScript.Shell).CreateShortcut($tmp)
$l.TargetPath = $env:ADBM_EXE
$l.Arguments = $env:ADBM_ARGS
$l.WorkingDirectory = Split-Path $env:ADBM_EXE
$l.IconLocation = $env:ADBM_ICO + ',0'
$l.Save()
Move-Item -Force -LiteralPath $tmp -Destination (Join-Path $dir ($env:ADBM_NAME + '.lnk'))"""


def available():
    return core.WIN and getattr(sys, "frozen", False)


def ico(png, size):
    """An .ico file with one PNG picture inside (Windows Vista and newer)."""
    return struct.pack("<3H4B2H2I", 0, 1, 1, size % 256, size % 256, 0, 0, 1, 32, len(png), 22) + png


def serial_number(serial):
    """The phone's own number: the same by cable and by Wi-Fi."""
    ok, out = core.run(["-s", serial, "shell", "getprop", "ro.serialno"], timeout=15)
    out = out.strip()
    return out if ok and re.fullmatch(r"[\w.:-]+", out) else ""


def create(serial, pkg, name, png, size, exe=None, folder=""):
    """Returns the name of the shortcut; raises with a text for the user."""
    number = serial_number(serial)
    if not number or not core.PKG_RE.match(pkg):
        raise RuntimeError(t("phone.gone"))
    name = BAD.sub("", name).strip(" .")[:80] or pkg
    icons = os.path.join(core.data_dir(), "shortcuts")
    os.makedirs(icons, exist_ok=True)
    path = os.path.join(icons, pkg + ".ico")
    with open(path, "wb") as f:
        f.write(ico(png, size))
    env = dict(os.environ, ADBM_EXE=exe or sys.executable, ADBM_ARGS=f'--app {pkg} --phone {number} --name "{name}"', ADBM_ICO=path,
               ADBM_NAME=name, ADBM_DIR=folder)
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", SCRIPT], env=env,
                       capture_output=True, text=True, errors="replace", timeout=60, stdin=subprocess.DEVNULL, creationflags=core.NO_WINDOW)
    if r.returncode:
        raise RuntimeError(t("short.fail", e=core.short(r.stderr or r.stdout)))
    return name


def parse(argv):
    """(package, serial number, name) of a start from a shortcut, or None."""
    def value(key):
        return argv[argv.index(key) + 1] if key in argv[:-1] else ""
    pkg, number = value("--app"), value("--phone")
    return (pkg, number, value("--name") or pkg) if core.PKG_RE.match(pkg) and number else None


def find(number, seconds=15):
    """adb's name of the connected phone with this number, or None. Looks on the Wi-Fi network too."""
    end, tried = time.monotonic() + seconds, set()
    while True:
        devs = core.devices()
        ready = [d[0] for d in devs if d[1] == "device"] if isinstance(devs, list) else []
        for s in sorted(ready, key=lambda s: core.conn_type(s) != "USB"):  # the cable is faster
            if s == number or serial_number(s) == number:
                return s
        for n, a in tools.wifi_services():
            if number in n and a not in tried:
                tried.add(a)
                core.connect(a)
        if time.monotonic() > end:
            return None
        time.sleep(1)


def launch(app, cfg):
    """Open the app; returns an error text or None."""
    pkg, number, name = app
    s = find(number)
    if not s:
        return t("short.nophone", name=name)
    return core.scrcpy_app(s, pkg, name, cfg)[0]
