"""Functions of the program on real Android (emulators in CI, see device.yml). Run by hand: python tests/device/check.py
Not collected by pytest. It changes the phones: never run it with a phone you need."""
import os
import subprocess
import sys
import time
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import adbcore as core  # noqa: E402
import debloat  # noqa: E402
import tools  # noqa: E402

A, B = "emulator-5554", "emulator-5556"
OUT = os.path.abspath("shots")
CHECKS, bad = [], []


def check(fn):
    CHECKS.append(fn)
    return fn


def sh(cmd, s=A):
    return core.run(["-s", s, "shell", cmd])[1]


@check
def info():
    d = dict((k, v) for k, v in core.device_info(A))
    assert d["android"].isdigit(), d
    assert core.battery(A) is not None and core.storage(A)[1] > 1e9
    return d


@check
def screen_on_off():
    awake = lambda: "Awake" in sh("dumpsys power | grep mWakefulness=")  # noqa: E731
    for code, want in ((core.SLEEP, False), (core.WAKE, True)):
        ok, out = core.key(A, code)
        assert ok, out
        end = time.time() + 10
        while awake() != want and time.time() < end:
            time.sleep(0.5)
        assert awake() == want, code
    sh("wm dismiss-keyguard")


@check
def screenshot():
    ok, out = core.screenshot(A, os.path.join(OUT, "screen.png"))
    assert ok and os.path.getsize(os.path.join(OUT, "screen.png")) > 5000, out


@check
def files():
    p = os.path.join(OUT, "it's a file.txt")
    with open(p, "w") as f:
        f.write("salom")
    ok, out = core.push(A, p, "/sdcard/Download")
    assert ok, out
    assert "it's a file.txt" in [f["name"] for f in core.ls(A, "/sdcard/Download")]
    os.remove(p)
    ok, out = core.pull(A, "/sdcard/Download/it's a file.txt", OUT)
    assert ok and open(p).read() == "salom", out
    ok, out = core.rm(A, "/sdcard/Download/it's a file.txt")
    assert ok and "it's a file.txt" not in [f["name"] for f in core.ls(A, "/sdcard/Download")], out


@check
def icons():
    ok, out, res = core.app_icons(A, os.path.join(OUT, "icons"))
    assert ok and len(res[0]) > 50 and len(res[1]) > 20, out
    return f"{len(res[0])} names, {len(res[1])} icons"


@check
def app_lists():
    n = {k: len(core.packages(A, k)) for k in ("user", "system", "disabled", "removed", "all")}
    assert n["system"] > 50 and core.versions(A), n
    return n


@check
def debloat_scan_and_undo():
    icons = debloat.with_icon(A)
    assert "com.android.settings" in icons and len(icons) > 5, icons
    assert debloat.update()
    found = debloat.scan(A)
    safe = [a["pkg"] for a in found if a["risk"] == "safe"]
    assert found and not set(safe) & icons
    care = [a["pkg"] for a in found if a["risk"] in ("safe", "care")]
    pkg = care[0]
    ok, out = core.disable(A, pkg)
    assert ok and pkg not in core._pm(A, "-e"), out
    ok, out = core.enable(A, pkg)
    assert ok and pkg in core._pm(A, "-e"), out
    return {r: sum(a["risk"] == r for a in found) for r in ("safe", "care", "expert", "never")}, safe[:8]


@check
def diagnostics():
    s1 = tools.sample(A)
    time.sleep(2)
    s2 = tools.sample(A)
    assert tools.cpu_percent(s1["cpu"], s2["cpu"]) is not None and s2["mem"]
    assert tools.check_phone(A) and tools.speed_get(A)["physical"]
    assert tools.app_sizes(A) is not None and tools.folder_sizes(A) is not None
    return s2


@check
def app_window():
    apk = "com.android.settings"
    for view in ("phone", "wide"):
        err, proc = core.scrcpy_app(A, apk, "Settings", {"app_view": view}, sound=False, wait=12)
        assert not err and proc, err
        try:
            time.sleep(5)
            shown = sh("dumpsys activity activities | grep -A40 'Display #' | grep -E 'Display #|settings'")
            subprocess.run(["import", "-window", "root", os.path.join(OUT, f"app-{view}.png")], timeout=30)
            other = shown.split("Display #0", 1)[0] if shown.startswith("Display #") and not shown.startswith("Display #0") else shown
            assert "com.android.settings" in other, shown
        finally:
            proc.kill()
            proc.wait()
        time.sleep(2)


@check
def mirror():
    exe = core.find_tool("scrcpy")
    p = subprocess.Popen([exe, "-s", A, "--no-audio", *core.scrcpy_args(exe, {"scrcpy_size": 1024, "scrcpy_fps": 30, "scrcpy_awake": True})],
                         env=dict(os.environ, ADB=core.ADB))
    time.sleep(12)
    subprocess.run(["import", "-window", "root", os.path.join(OUT, "mirror.png")], timeout=30)
    code = p.poll()
    p.kill()
    assert code is None, code


@check
def reboots_last():
    """Restart and power off, on the second phone."""
    ok, out = core.power_off(B)
    assert ok, out
    end = time.time() + 90
    while any(d[0] == B and d[1] == "device" for d in core.devices()) and time.time() < end:
        time.sleep(2)
    assert not any(d[0] == B and d[1] == "device" for d in core.devices())


def main():
    os.makedirs(OUT, exist_ok=True)
    core.data_dir = lambda: OUT
    core.ADB = core.find_adb() or "adb"
    only = sys.argv[1:]
    for fn in CHECKS:
        if only and fn.__name__ not in only:
            continue
        t0 = time.time()
        try:
            r = fn()
            print(f"PASS {fn.__name__} {time.time() - t0:.0f}s {'' if r is None else str(r)[:400]}", flush=True)
        except Exception:
            bad.append(fn.__name__)
            print(f"FAIL {fn.__name__}\n{traceback.format_exc()[-1800:]}", flush=True)
    print("RESULT", len(CHECKS) - len(bad), "ok,", "failed: " + ", ".join(bad) if bad else "all fine")
    sys.exit(bool(bad))


main()
