"""Windows CI only: a shortcut with a Cyrillic name is made and read back, then started without a phone.
python tests/shortcut_check.py pkg/adb-manager.exe"""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402
import shortcut  # noqa: E402

exe, tmp = os.path.abspath(sys.argv[1]), tempfile.mkdtemp()
core.data_dir = lambda: tmp
shortcut.serial_number = lambda s: "R58TEST"
with open("icon.png", "rb") as f:
    png = f.read()
name = shortcut.create("x", "org.telegram.messenger", 'Мой: "Телеграм"', png, 256, exe, tmp)
link = os.path.join(tmp, name + ".lnk")
assert os.path.isfile(link), os.listdir(tmp)
read = ("$p = Join-Path $env:ADBM_DIR 'copy.lnk'; Copy-Item -LiteralPath $env:ADBM_LINK $p; "
        "$l = (New-Object -ComObject WScript.Shell).CreateShortcut($p); $l.TargetPath; $l.Arguments; $l.IconLocation")
out = subprocess.run(["powershell", "-NoProfile", "-Command", read], env=dict(os.environ, ADBM_LINK=link, ADBM_DIR=tmp), capture_output=True,
                     text=True, errors="replace").stdout.splitlines()
assert os.path.samefile(out[0], exe) and "--app org.telegram.messenger --phone R58TEST" in out[1] and out[2].endswith(".ico,0"), out
p = subprocess.Popen([exe, "--app", "org.telegram.messenger", "--phone", "R58TEST"])
try:  # no phone: after the search a message waits for the user
    time.sleep(35)
    assert p.poll() is None, f"closed without a message: {p.returncode}"
    title = subprocess.run(["tasklist", "/V", "/FI", "IMAGENAME eq adb-manager.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout
    assert "ADB Manager" in title, title
finally:
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    subprocess.run([os.path.join(os.path.dirname(exe), "adb.exe"), "kill-server"])
print("shortcut: OK")
