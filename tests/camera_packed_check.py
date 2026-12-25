"""Real Windows check (CI) of the packed program: its camera is in Windows while it runs, and the uninstaller removes the drivers.
Usage: python tests/camera_packed_check.py pkg/adb-manager.exe dist/adb-manager-setup.exe FOLDER_WITH_ADBM_CAM"""
import os
import subprocess
import sys
import tempfile
import time
import zipfile

APP, SETUP, CAM = map(os.path.abspath, sys.argv[1:4])
ZIP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "third_party", "vbcable", "VBCABLE_Driver_Pack46.zip")
bad = []


def check(name, ok, note=""):
    print(("ok    " if ok else "FAIL  ") + name, note, flush=True)
    if not ok:
        bad.append(name)


def cam(*a):
    r = subprocess.run([os.path.join(CAM, "adbm-cam.exe"), *a], capture_output=True, text=True, encoding="utf-8", timeout=300)
    print("  >", " ".join(a), "->", r.returncode, "\n    " + (r.stdout + r.stderr).strip().replace("\n", "\n    "), flush=True)
    return r.returncode, r.stdout


def seen():
    return "[ADB Manager" in cam("devices")[1]


def until(cond, sec=40):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(2)
    return False


def running(name):
    return name in subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}"], capture_output=True, text=True).stdout


with tempfile.TemporaryDirectory() as d:
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(d)
    code, _ = cam("setup", "--camera", os.path.join(CAM, "vcam.dll"), "--mic", d)
check("drivers install", code in (0, 3010), code)
check("no camera without the program", not seen())
for how, args in (("closing", []), ("a crash", ["/F"])):
    subprocess.Popen([APP])
    check("the packed program shows its camera", until(seen))
    if not args:
        code, out = cam("probe", "30", "idle.nv12", "1280")
        check("other programs get its idle picture", code == 0 and os.path.getsize("idle.nv12") == 1280 * 720 * 3 // 2, code)
    subprocess.run(["taskkill", *args, "/IM", "adb-manager.exe"], capture_output=True)
    check(f"{how} takes the camera away", until(lambda: not seen() and not running("adbm-cam.exe")))
    subprocess.run(["taskkill", "/F", "/IM", "adb-manager.exe"], capture_output=True)
    time.sleep(2)

home = os.path.join(tempfile.gettempdir(), "adb-manager-camera-check")
subprocess.run([SETUP, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=" + home], check=True, timeout=180)
check("installed", os.path.isfile(os.path.join(home, "adb-manager.exe")))
subprocess.run([os.path.join(home, "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=180)
check("uninstalled", until(lambda: not os.path.exists(os.path.join(home, "adb-manager.exe"))))
state = dict(x.split("=", 1) for x in cam("state")[1].split())
check("the uninstaller removes both drivers", (state["camera"], state["mic"], state["ours"]) == ("0", "0", "0"), state)
print("FAILED: " + ", ".join(bad) if bad else "all ok")
sys.exit(bool(bad))
