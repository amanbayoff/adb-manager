"""Windows CI only: an older release becomes this build, by its own updater and by the installer.
python tests/update_check.py dist/adb-manager.exe dist/adb-manager-setup.exe v2.0.0"""
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

OLD = sys.argv[3]
new, setup = map(os.path.abspath, sys.argv[1:3])
tmp = tempfile.mkdtemp()


def released(name):
    path = os.path.join(tmp, "old-" + name)
    urllib.request.urlretrieve(f"https://github.com/amanbayoff/adb-manager/releases/download/{OLD}/{name}", path)
    return path


def stays_open(exe, settings):
    """The window must live with the settings file of the old version, and no error in its log."""
    folder = os.path.dirname(exe)
    with open(os.path.join(folder, "settings.json"), "w", encoding="utf-8") as f:
        json.dump(settings, f)
    p = subprocess.Popen([exe], cwd=folder)
    time.sleep(12)
    assert p.poll() is None, f"closed by itself: {p.returncode}"
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)])  # its code is an error when an adb child ends by itself meanwhile
    p.wait(timeout=15)  # the program itself must be gone
    time.sleep(2)
    with open(os.path.join(folder, "adb-manager.log"), encoding="utf-8", errors="replace") as f:
        log = f.read()
    assert "Traceback" not in log, log
    with open(os.path.join(folder, "settings.json"), encoding="utf-8") as f:
        assert json.load(f).get("accent") == settings["accent"], "settings were lost"


# 1. the updater of the old version itself; only the network is replaced by the local new files
for f in ("updater.py", "i18n.py"):
    with open(os.path.join(tmp, f), "wb") as out:
        out.write(subprocess.run(["git", "show", f"{OLD}:{f}"], check=True, stdout=subprocess.PIPE).stdout)
sys.path.insert(0, tmp)
updater = importlib.import_module("updater")
assert updater.__file__.startswith(tmp) and next(iter(updater.WHATS_NEW)) == OLD[1:]


def local(url, start=None, end=None, timeout=60):
    with open(new + ".json" if url.endswith(".json") else new, "rb") as f:
        r = io.BytesIO(f.read()[start or 0:None if end is None else end + 1])
    r.status = 206
    return r


updater._open = local
app = os.path.join(tmp, "app")
os.mkdir(app)
exe = os.path.join(app, "adb-manager.exe")
shutil.copy(released("adb-manager.exe"), exe)
got, size = updater.update("https://github.com/x/adb-manager.exe", exe, os.path.join(app, "update-cache"))
assert open(exe, "rb").read() == open(new, "rb").read()
print(f"updated by {OLD}: {got / 1e6:.1f} of {size / 1e6:.1f} MB, self-test passed")
SETTINGS = {"theme": "dark", "lang": "uz", "accent": "#27a565", "font_size": 10, "alpha": 90, "quiet": True, "seen_version": OLD[1:], "wifi": ["192.168.1.5:5555"],
            "history": [], "quick": ["df -h"], "auto_update": False}
stays_open(exe, SETTINGS)
assert not os.path.exists(exe + ".old"), "the old exe was not removed"
print("starts with the old settings")

# 2. the new installer over the installed old version
folder = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "adb-manager")
adb = os.path.join(folder, "adb.exe")
if os.path.isfile(adb):  # left by the check of another version; the old installer cannot replace a running adb
    subprocess.run([adb, "kill-server"], check=True)
    time.sleep(2)
for path in (released("adb-manager-setup.exe"), setup):
    if path == setup:  # the new one must cope with it
        subprocess.run([adb, "start-server"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=180)
exe = os.path.join(folder, "adb-manager.exe")
assert open(exe, "rb").read() == open(new, "rb").read()
for f in ("adb.exe", "scrcpy/scrcpy.exe", "helper/adb-helper.apk", "qt/LGPL-3.0.txt"):
    assert os.path.isfile(os.path.join(folder, f)), f
stays_open(exe, SETTINGS)
print(f"installer over {OLD}: fine")
