"""Functions of the program on real Android (emulators in CI, see device.yml). Run by hand: python tests/device/check.py
Not collected by pytest. It changes the phones: never run it with a phone you need."""
import os
import re
import subprocess
import sys
import time
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import adbcore as core  # noqa: E402
import camera  # noqa: E402
import debloat  # noqa: E402
import phonedata  # noqa: E402
import scenario  # noqa: E402
import tools  # noqa: E402
import transfer  # noqa: E402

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
    assert any(v.isdigit() for v in d.values()) and list(d.values()).count("—") < 2, d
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
    t0 = time.time()
    info = core.fresh_info(A, os.path.join(OUT, "info"))
    me = info["com.android.settings"]
    assert len(info) > 50 and me["app"] and me["data"] is not None and me["first"] and me["used"] is not None, me
    assert any(f["used"] for f in info.values()), "no app was ever open?"
    assert core.read_info(os.path.join(OUT, "icons")).keys() == info.keys()
    return f"{len(res[0])} names, {len(res[1])} icons, info in {time.time() - t0:.0f}s: {me}"


@check
def app_changes_and_permissions():
    """What the Apps page notices by itself; a permission taken in one press and given back from the history."""
    old = core.apps_state(A)
    assert old and core.apps_state(A)[0] == old[0], old
    pkg = "com.android.egg" if "com.android.egg" in core._pm(A, "-e") else sorted(core._pm(A, "-e", "-s") - core.CRITICAL)[0]
    assert core.disable(A, pkg)[0] and core.apps_state(A)[0] != old[0]
    assert core.enable(A, pkg)[0] and core.apps_state(A)[0] == old[0]
    if core.helper_ver(A) < core.HELPER_VER:
        ok, out = core.helper_install(A, force=True)
        assert ok, out
    assert core.apps_state(A)[0] != old[0]
    cam = "android.permission.CAMERA"
    assert tools.set_permission(A, core.HELPER, cam, True)[0]
    had = tools.permissions(A, every=True)
    assert had[core.HELPER][cam] and len(had) > 3, had
    assert tools.set_permissions(A, core.HELPER, [cam], False) == (True, "", [cam])
    tools.history_add(A, "revoke", core.HELPER, perms=[cam])
    for _ in range(5):  # once the helper was missing here
        now = tools.permissions(A, every=True)
        if core.HELPER not in now:
            print("missing:", len(now), "of", len(had), sh(f"dumpsys package {core.HELPER} | grep -E 'Package \\[|User|granted='"))
        assert not now[core.HELPER][cam]
    ok, out = tools.undo(A, tools.history()[-1])
    assert ok and tools.permissions(A, every=True)[core.HELPER][cam], out
    sys_one = next(((p, x) for p, xs in had.items() if p not in core._pm(A, "-3") for x, on in xs.items() if on), None)
    if sys_one:  # of a system app: what we show must really be possible to take
        ok, out, _ = tools.set_permissions(A, sys_one[0], [sys_one[1]], False)
        assert ok, (sys_one, out)
        tools.set_permissions(A, sys_one[0], [sys_one[1]], True)
    return sys_one


@check
def app_lists():
    n = {k: len(core.packages(A, k)) for k in ("user", "system", "disabled", "removed", "all")}
    assert n["system"] > 50 and core.versions(A), n
    return n


@check
def debloat_scan_and_undo():
    icons = debloat.with_icon(A)
    assert "com.android.settings" in icons and len(icons) > 5, icons
    core.on_log = print
    assert any(debloat.update() or time.sleep(15) for _ in range(4))  # the runner's network fails now and then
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
def system_app_is_hidden_and_returns():
    """Android 17 lets only root uninstall them: then the app must be turned off instead."""
    pkg = next(a["pkg"] for a in debloat.scan(A) if a["risk"] in ("safe", "care"))
    raw = core.uninstall(A, pkg)
    if raw[0]:
        core.restore(A, pkg)
    ok, out, how = core.hide(A, pkg)
    assert ok and pkg not in core._pm(A, "-e"), (raw, out, how)
    ok, out = core.restore(A, pkg) if how == "uninstall" else core.enable(A, pkg)
    assert ok and pkg in core._pm(A, "-e"), out
    return pkg, how, core.short(raw[1])


@check
def keyboard_of_the_pc():
    assert core.input_blocked(A) is False
    exe = core.find_tool("scrcpy")
    p = subprocess.Popen([exe, "-s", A, "--no-audio", *core.scrcpy_args(exe, {"scrcpy_uhid": True})], env=dict(os.environ, ADB=core.ADB))
    try:
        end = time.time() + 25
        while "scrcpy" not in sh("dumpsys input | grep -i scrcpy").lower() and time.time() < end:
            time.sleep(1)
        assert p.poll() is None and "scrcpy" in sh("dumpsys input | grep -i scrcpy").lower(), "no keyboard on the phone"
        for screen in ("HARD_KEYBOARD_SETTINGS", "APPLICATION_DEVELOPMENT_SETTINGS"):
            ok, out = core.open_settings(A, screen)
            assert ok, out
            time.sleep(3)
            core.screenshot(A, os.path.join(OUT, screen + ".png"))
    finally:
        p.kill()
        p.wait()
        sh("input keyevent 3")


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
            t0 = time.time()
            while True:
                time.sleep(3)
                shown = sh("dumpsys activity activities | grep -A40 'Display #' | grep -E 'Display #|settings'")
                other = shown.split("Display #0", 1)[0] if shown.startswith("Display #") and not shown.startswith("Display #0") else shown
                if "com.android.settings" in other or time.time() - t0 > 40:
                    break
            print(f"{view}: {time.time() - t0:.0f}s")
            subprocess.run(["import", "-window", "root", os.path.join(OUT, f"app-{view}.png")], timeout=30)
            assert "com.android.settings" in other, shown + sh("logcat -d -t 400 | grep -iE 'scrcpy|ActivityTaskManager|am_crash|settings' | tail -n 25; "
                                                              "dumpsys activity activities | grep -E 'Display #|ActivityRecord' | head -n 30")
        finally:
            proc.kill()
            proc.wait()
        time.sleep(2)


@check
def app_window_again():
    """Closed and opened again soon after: how often does the window stay empty?"""
    res = []
    for gap in (2, 2, 2, 2, 8, 8, 8, 8):
        time.sleep(gap)
        err, proc = core.scrcpy_app(A, "com.android.settings", "Settings", {"app_view": "phone"}, sound=False, wait=8)
        assert not err and proc, err
        shown = sh("dumpsys activity activities | grep -E '^Display #|Hist .*settings'")
        res.append((gap, any("settings" in x for x in shown.split("Display #")[1:] if not x.startswith("0"))))
        proc.kill()
        proc.wait()
    return res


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


def person(name, phone, mail=""):
    """A contact, the way the shell can add one."""
    sh("content insert --uri content://com.android.contacts/raw_contacts --bind account_type:n: --bind account_name:n:")
    rid = max(int(r["_id"]) for r in phonedata.query(A, "content://com.android.contacts/raw_contacts", ("_id",)))
    for mime, v, kind in (("name", name, ""), ("phone_v2", phone, "2"), ("email_v2", mail, "1")):
        if v:
            sh(f"content insert --uri content://com.android.contacts/data --bind raw_contact_id:i:{rid} "
               f"--bind mimetype:s:{phonedata.MIME}{mime} --bind data1:s:'{v}'" + (f" --bind data2:i:{kind}" if kind else ""))


@check
def contacts_sms_calls():
    person("Ali Valiyev, usta", "+998901234567", "ali@example.com")
    person("Мадина 😀", "87010001122")
    for text in ("Salom, body=1", "Кечир 😀; Row: 1 _id=5"):
        subprocess.run([core.ADB, "-s", A, "emu", "sms", "send", "+998901234567", text], check=True)
    subprocess.run([core.ADB, "-s", A, "emu", "gsm", "call", "87010001122"], check=True)
    time.sleep(4)
    subprocess.run([core.ADB, "-s", A, "emu", "gsm", "cancel", "87010001122"], check=True)
    end = time.time() + 60  # the messages arrive when the phone gets to it
    while len(phonedata.sms(A)) < 2 and time.time() < end:
        time.sleep(3)
    while API > 29 and "Row:" not in sh("content query --uri content://call_log/calls --projection _id") and time.time() < end:
        time.sleep(3)  # the call too
    if len(phonedata.sms(A)) < 2:  # not arrived, or hidden from adb?
        q = "content query --uri content://sms --projection _id:type:address:body"
        print("as shell:", sh(q), sh("content query --uri content://sms/inbox --projection _id"), sh("cmd role get-role-holders android.app.role.SMS"),
              sh("appops get com.android.shell | grep -i sms"), sh("dumpsys package com.android.shell | grep -i sms"))
        core.run(["-s", A, "root"])
        core.run(["-s", A, "wait-for-device"])
        print("as root:", sh("id"), sh(q), sh("logcat -d | grep -iE 'sms|telephonyprovider' | tail -n 40"))
        core.run(["-s", A, "unroot"])
        time.sleep(3)
        core.run(["-s", A, "wait-for-device"])
    d = os.path.join(OUT, "data")
    got, fails = phonedata.save(A, d, phonedata.KINDS)
    print({f: open(os.path.join(d, f), encoding="utf-8").read()[:900] for f in sorted(os.listdir(d))})
    assert got["contacts"] == 2 and got["sms"] == 2, (got, fails)
    if API > 29:
        assert got.get("calls", 0) >= 1, (got, fails)
    else:  # Android 10 does not let adb read the calls: the user must be told so
        assert got.get("calls") or fails == [("calls", core.t("pd.denied"))], fails
    text = open(os.path.join(d, "contacts.vcf"), encoding="utf-8").read()
    assert "FN:Ali Valiyev\\, usta" in text and "TEL;TYPE=CELL:+998901234567" in text and "😀" in text


@check
def contacts_import():
    for x in ("READ_CONTACTS", "WRITE_CONTACTS", "READ_EXTERNAL_STORAGE", "GET_ACCOUNTS", "READ_PHONE_STATE", "CALL_PHONE", "WRITE_EXTERNAL_STORAGE", "POST_NOTIFICATIONS"):
        for app in ("com.google.android.contacts", "com.android.contacts"):  # a new emulator would ask about them first
            sh(f"pm grant {app} android.permission.{x} 2>/dev/null", B)
    ok, out = phonedata.import_contacts(B, os.path.join(OUT, "data", "contacts.vcf"))
    time.sleep(8)
    core.screenshot(B, os.path.join(OUT, "import.png"))
    focus = sh("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", B)
    assert ok and "contacts" in focus.lower() or "vcard" in focus.lower(), (out, focus)
    return out, focus


@check
def move_phone():
    p = os.path.join(OUT, "x.bin")
    for name, n in (("a 1.jpg", 1000), ("b's.jpg", 2_000_000), ("что?.jpg", 3000), ("same.jpg", 10)):
        with open(p, "wb") as f:
            f.write(os.urandom(n))
        core.run(["-s", A, "shell", "mkdir -p /sdcard/DCIM/Camera"])
        ok, out = core.run(["-s", A, "push", p, "/sdcard/DCIM/Camera/" + name.replace("?", "_")])
        assert ok, out
    sh("echo hello > '/sdcard/Download/x y.txt'")
    core.run(["-s", B, "shell", "mkdir -p /sdcard/DCIM/Camera; echo other > /sdcard/DCIM/Camera/same.jpg"])
    apk = core.helper_apk()
    kinds = ("apps", "photos", "docs", "music")
    plan = transfer.plan(A, B, kinds)
    assert ("/sdcard/DCIM/Camera/same.jpg", "/sdcard/DCIM/Camera/same (2).jpg", 10) in plan["photos"], plan
    fails = transfer.move_files(A, B, plan["photos"] + plan["docs"])
    assert not fails, fails
    again = transfer.plan(A, B, kinds)
    left = [x for x in again["photos"] if "same" not in x[0]] + again["docs"]
    assert not left, left
    # an app: the helper itself, under the hood of move_apps (plan() leaves it out)
    ok, out = core.install_apk(A, apk)
    assert ok, out
    assert transfer.move_apps(A, B, [core.HELPER]) == [] and core.HELPER in core._pm(B, "-3")
    seen = phonedata.query(B, "content://media/external/images/media", ("_id", "_data"))
    return {k: len(plan[k]) for k in kinds}, "gallery sees", [r["_data"].rsplit("/", 1)[-1] for r in seen], plan["size"], plan["free"]


@check
def scenario_on_two_phones():
    steps = [["on", ""], ["home", ""], ["open", "com.android.settings"], ["wait", "2"], ["shot", ""], ["shell", "echo hi"], ["cache", ""],
             ["dns", ""], ["nodns", ""], ["stop", "com.android.settings"], ["off", ""], ["on", ""]]
    d = os.path.join(OUT, "scenario")
    res = scenario.run_all([A, B], steps, d)
    assert res == {A: [], B: []} and len(os.listdir(d)) == 2, res
    bad = scenario.run(A, [["open", "com.no.such.app"]], d)
    assert bad, bad


@check
def frames_per_second():
    core.shell(A, "am start -a android.settings.SETTINGS")
    time.sleep(3)
    a = tools.frames(A)
    core.shell(A, "for i in 1 2 3; do input swipe 500 1500 500 400 300; input swipe 500 400 500 1500 300; done")
    b = tools.frames(A)
    n = tools.fps(a, b)
    assert n, (a, b, sh("dumpsys activity activities | grep -i resumed"))
    return a, b, n


@check
def reboots_last():
    """Restart and power off, on the second phone."""
    r = scenario.run(B, [["reboot", ""], ["home", ""]], OUT)
    assert r == [], r
    ok, out = core.power_off(B)
    assert ok, out
    end = time.time() + 90
    while any(d[0] == B and d[1] == "device" for d in core.devices()) and time.time() < end:
        time.sleep(2)
    assert not any(d[0] == B and d[1] == "device" for d in core.devices())


class Sink:
    """In place of adbm-cam.exe: keeps what the phone sends."""
    def __init__(self):
        self.got = []

    def send(self, kind, data=b"", flags=0, turn=0, pts=0):
        self.got.append((time.monotonic(), kind, flags, turn, data))
        return True

    def take(self, sec):
        n = len(self.got)
        time.sleep(sec)
        return self.got[n:]


def until(cond, sec=20):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.2)
    return False


def frames(packets, name):
    """How many pictures ffmpeg gets out of the film, and the size of the last one."""
    film = os.path.join(OUT, name + ".h264")
    start = next(i for i, p in enumerate(packets) if p[1] == camera.VIDEO and p[2] & 1)
    with open(film, "wb") as f:
        f.write(b"".join(p[4] for p in packets[start:] if p[1] == camera.VIDEO))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", film, "-update", "1", os.path.join(OUT, name + ".png")], capture_output=True, text=True)
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames,width,height", "-of", "csv=p=0", film],
                         capture_output=True, text=True).stdout.strip()
    assert not r.returncode, r.stderr
    return [int(x) for x in out.split(",")]


def ui():
    """What is on the screen, as XML. uiautomator waits for one quiet second; with a clock that ticks each second it may need more tries."""
    for _ in range(5):
        out = sh("rm -f /sdcard/adbm_ui.xml; uiautomator dump /sdcard/adbm_ui.xml 2>&1; cat /sdcard/adbm_ui.xml 2>/dev/null; rm -f /sdcard/adbm_ui.xml")
        if "<hierarchy" in out:
            return out[out.index("<hierarchy"):]
    print("uiautomator:", out[:300])
    return ""


def press(text, regex=False):
    """A finger on the button with this text; it may be below the edge of the screen."""
    q = text if regex else re.escape(text)
    for n in range(6):
        xml = ui()
        m = re.search(r'(?:text|content-desc)="%s"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"' % q, xml, re.I)  # a dialog may write in capitals
        if m:
            x1, y1, x2, y2 = map(int, m.groups())
            if y2 - y1 > 30:  # else only its edge is seen
                sh(f"input tap {(x1 + x2) // 2} {(y1 + y2) // 2}")
                return
        sh("input swipe 540 1200 540 700 300" if n < 3 else "input swipe 540 700 540 1200 300")
        time.sleep(1)
    raise AssertionError(f"no button {text}: " + ", ".join(re.findall(r'(?:text|content-desc)="([^"]+)"', xml)))


def read_picture(path):
    """[(word, x, y)] of the words on a screenshot, in reading order: for what uiautomator cannot read."""
    words = []
    for extra in ([], ["-negate"]):  # light text on dark too
        subprocess.run(["convert", path, "-colorspace", "Gray", *extra, "-resize", "200%", path + ".ocr.png"], check=True)
        tsv = subprocess.run(["tesseract", path + ".ocr.png", "-", "-l", "rus", "--psm", "11", "tsv"], capture_output=True, encoding="utf-8", check=True).stdout
        for line in tsv.splitlines()[1:]:
            c = line.split("\t")
            if len(c) == 12 and c[11].strip():
                words.append((c[11].strip(), (int(c[6]) + int(c[8]) // 2) // 2, (int(c[7]) + int(c[9]) // 2) // 2))
    os.remove(path + ".ocr.png")
    return words


def shade(start, word):
    """Press the button "start... word" of our notification. Its clock ticks each second, so uiautomator never finds the screen idle: read by eye."""
    sh("cmd statusbar expand-notifications")
    path, seen = os.path.join(OUT, "camera-notification.png"), []
    for _ in range(4):
        time.sleep(2)
        core.screenshot(A, path)
        words = read_picture(path)
        seen.append(" ".join(w[0] for w in words))
        for a, b in zip(words, words[1:]):
            if a[0].lower().startswith(start) and b[0].lower().startswith(word) and abs(a[2] - b[2]) < 30:
                sh(f"input tap {b[1]} {b[2]}")
                return
        title = next((w for a, w in zip(words, words[1:]) if a[0] == "Камера" and w[0].startswith(("перед", "выкл"))), None)
        if title:  # folded: a finger pulls it down
            sh(f"input swipe {title[1]} {title[2]} {title[1]} {title[2] + 500} 400")
    raise AssertionError(f"no {start} {word} in the notifications: {seen[0]} ... {seen[-1]}")


def phone_buttons(s, sink, note):
    """The same controls on the phone itself."""
    said = lambda k, v: until(lambda: note("set") and note("set")[-1][k] == v)  # noqa: E731
    kinds = lambda sec: {p[1] for p in sink.take(sec)}  # noqa: E731
    s.set(cam="back", h=720, mic=True)
    assert said("mic", True) and until(lambda: note("video")[-1].get("cam") == "back")
    core.screenshot(A, os.path.join(OUT, "camera-phone.png"))
    press("Камера: Включена")
    assert said("on", False) and until(lambda: note("video")[-1] == {"on": False})
    time.sleep(1)
    k = kinds(3)
    assert camera.VIDEO not in k and camera.AUDIO in k, k  # no picture, the sound goes on
    core.screenshot(A, os.path.join(OUT, "camera-phone-off.png"))
    n = len(sink.got)
    press("Камера: Выключена")
    assert said("on", True) and until(lambda: any(p[1] == camera.START for p in sink.got[n:]))
    press("Микрофон: Включён")
    assert said("mic", False)
    time.sleep(1)
    k = kinds(3)
    assert camera.AUDIO not in k and camera.VIDEO in k, k
    press("Микрофон: Выключен")
    assert said("mic", True) and until(lambda: note("mic")[-1] == "on")
    press("Передняя")
    assert said("cam", "front") and until(lambda: note("video")[-1].get("cam") == "front")
    press("1080p")
    assert said("h", 1080) and until(lambda: note("video")[-1].get("h") == 1080)
    press("Зеркало: Выкл.")
    assert said("mirror", True)
    press("Задняя")
    assert until(lambda: note("video")[-1].get("cam") == "back" and note("video")[-1].get("has_torch"))
    time.sleep(1)
    press("Фонарик: Выкл.")
    assert said("torch", True) and until(lambda: note("video")[-1].get("torch") is True)
    sh("cmd uimode night yes")  # the window is made anew, the camera goes on
    press("Приложения")
    press("Камера")
    core.screenshot(A, os.path.join(OUT, "camera-phone-dark.png"))
    sh("cmd uimode night no")
    s.set(h=720)  # and the computer again
    assert said("h", 720) and note("set")[-1] == dict(cam="back", h=720, on=True, mic=True, torch=True, mirror=True, zoom=1, light=0, lock=False), note("set")[-1]
    limits = camera.limits(note("video")[-1])
    if limits[0]:
        s.set(zoom=2)
        assert said("zoom", 2)
    s.set(light=1, lock=True)
    assert said("lock", True)
    press("Настройки изображения")
    core.screenshot(A, os.path.join(OUT, "camera-picture.png"))
    if limits[0]:
        press("Приближение")  # the middle of the slider
        assert until(lambda: note("set")[-1]["zoom"] not in (1, 2)), note("set")[-1]
    s.set(cam="front")
    assert said("cam", "front") and note("set")[-1]["zoom"] == 1 and not note("set")[-1]["lock"], note("set")[-1]  # another lens: from the start
    time.sleep(2)
    shade("вык", "камер")
    assert said("on", False)
    shade("вкл", "камер")
    assert said("on", True)
    sh("cmd statusbar collapse")
    core.key(A, "KEYCODE_HOME")
    sh(f"cmd statusbar add-tile {core.HELPER}/.CamTile")
    time.sleep(2)
    sh(f"cmd statusbar click-tile {core.HELPER}/.CamTile")
    assert until(lambda: core.HELPER + "/.Cam" in sh("dumpsys activity activities | grep -i resumed")), "the tile opens nothing"
    print("limits of the camera:", limits, note("video")[-1])


@check
def phone_camera():
    sdk = int(sh("getprop ro.build.version.sdk"))
    core.on_log = print
    if sdk < camera.MIN_SDK:
        try:
            camera.prepare(A)
        except camera.CamError as e:
            assert e.kind == "android"
            return "Android is too old, told"
        raise AssertionError("no error on an old Android")
    core.run(["-s", A, "uninstall", core.HELPER])
    ok, out = core.install_apk(A, os.path.join("helper", "old.apk"))
    assert ok and core.helper_ver(A) == 3, out
    camera.prepare(A)  # replaces it, though the key is another one
    assert core.helper_ver(A) == core.HELPER_VER
    perms = sh(f"dumpsys package {core.HELPER} | grep granted=")
    assert all(f"permission.{p}: granted=true" in perms for p in ("CAMERA", "RECORD_AUDIO")), perms
    sink, events, link = Sink(), [], camera.Usb(A)

    def event(kind, value):  # as the window does
        events.append((kind, value))
        if kind == "status" and "set" in value:
            s.follow(camera.chosen(value["set"]))
    s = camera.Stream(camera.first(link, 60), link, sink, dict(cam="back", h=720, mic=True, torch=False), event)
    note = lambda key: [v[key] for k, v in events if k == "status" and key in v]  # noqa: E731
    try:
        assert until(lambda: any(p[1] == camera.VIDEO for p in sink.got)), events
        a = sink.take(5)
        first = next(p for p in sink.got if p[1] == camera.START)[4]
        size = [first[0] << 8 | first[1], first[2] << 8 | first[3]]
        shown = frames(sink.got, "camera-back")
        assert size == shown[:2] == [1280, 720] and shown[2] > 30, (size, shown)
        sound = sum(len(p[4]) for p in a if p[1] == camera.AUDIO)
        phone_buttons(s, sink, note)
        s.set(mic=False, torch=False)
        time.sleep(1)
        b = sink.take(3)
        assert not any(p[1] == camera.AUDIO for p in b) and any(p[1] == camera.VIDEO for p in b)  # no microphone: the picture goes on
        n = len(sink.got)
        s.set(cam="front", h=1080)
        assert until(lambda: any(p[1] == camera.START for p in sink.got[n:])), events[-3:]
        assert until(lambda: note("video")[-1].get("cam") == "front"), events[-3:]
        time.sleep(4)
        live = frames(sink.got[n:], "camera-front")
        core.key(A, core.SLEEP)
        time.sleep(3)
        dark = sum(p[1] == camera.VIDEO for p in sink.take(4))
        core.key(A, core.WAKE)
        assert dark > 20, "no pictures with the screen off"
        try:
            camera.connect("127.0.0.1", link.port, "000000" if "000000" not in sh(f"cat {core.HELPER_FILES}/cam.json") else "111111")
            raise AssertionError("a wrong code was accepted")
        except camera.CamError as e:
            assert e.kind == "code", e.kind
    finally:
        s.stop(close_phone=True)
    assert until(lambda: "CamService" not in sh(f"dumpsys activity services {core.HELPER} | grep ServiceRecord")), "the service stays"
    assert events[-1] == ("end", "") or until(lambda: events[-1] == ("end", ""))
    return dict(fps=round(sum(p[1] == camera.VIDEO for p in a) / 5), sound=sound, mic=note("mic"), front=live, video=note("video"), screen_off=dark, errors=note("error"))


@check
def phone_remembers_the_pc():
    if int(sh("getprop ro.build.version.sdk")) < camera.MIN_SDK:
        return "skipped"
    camera.prepare(A)
    link, events, sink = camera.Usb(A), [], Sink()
    link.who = dict(pc="CHECK-PC", usb=False)  # as over Wi-Fi
    s = camera.Stream(camera.first(link, 60), link, sink, dict(cam="back", h=720), lambda k, v: events.append((k, v)))
    try:
        sh("cmd statusbar collapse")  # left open if the check before failed
        press("Запомнить")
        core.screenshot(A, os.path.join(OUT, "camera-remember.png"))
        assert until(lambda: any(k == "status" and "trust" in v for k, v in events)), events[-3:]
        half, key = camera.agree(next(v["trust"]["half"] for k, v in events if k == "status" and "trust" in v))
        s.trust(half)
        time.sleep(2)
    finally:
        s.stop()
    time.sleep(2)
    link.forward()
    camera.connect("127.0.0.1", link.port, key).close()  # no code
    time.sleep(2)
    core.screenshot(A, os.path.join(OUT, "camera-trusted.png"))
    press("Забыть")
    time.sleep(1)
    press("Забыть")  # in the question
    time.sleep(1)
    try:
        camera.connect("127.0.0.1", link.port, key)
        raise AssertionError("a forgotten computer was let in")
    except camera.CamError as e:
        assert e.kind == "code", e.kind
    link.close()
    sh(f"am force-stop {core.HELPER}")


@check
def camera_asks_on_the_phone():
    """Where `pm grant` is blocked by the maker, Android itself must ask."""
    if int(sh("getprop ro.build.version.sdk")) < camera.MIN_SDK:
        return "skipped"
    for p in camera.PERMISSIONS:
        sh(f"pm revoke {core.HELPER} android.permission.{p}")
    sh(f"am force-stop {core.HELPER}")
    sh(f"am start -W -n {core.HELPER}/.Cam")
    assert until(lambda: "GrantPermissionsActivity" in sh("dumpsys activity activities | grep -i resumed")), sh("dumpsys activity activities | grep -i resumed")
    core.screenshot(A, os.path.join(OUT, "camera-ask.png"))
    press_deny = lambda: core.key(A, "KEYCODE_BACK")  # noqa: E731
    press_deny()
    time.sleep(2)
    core.screenshot(A, os.path.join(OUT, "camera-denied.png"))
    sh(f"am force-stop {core.HELPER}")


@check
def phone_apps():
    """The section "Apps" of the helper: the way to usage access, sizes, search, ticks, permissions, Android's settings."""
    s = core.HELPER
    seen = ui
    front = lambda: sh("dumpsys activity activities | grep -i resumed")  # noqa: E731
    shot = lambda name: core.screenshot(A, os.path.join(OUT, f"apps-{name}.png"))  # noqa: E731
    def back():
        """From Android's settings, as the user goes: the section must still be there."""
        for _ in range(3):
            core.key(A, "KEYCODE_BACK")
            if until(lambda: s + "/.Cam" in front(), 4):
                return
        raise AssertionError(front())

    if core.helper_ver(A) < core.HELPER_VER:
        ok, out = core.helper_install(A, force=True)
        assert ok, out
    for p in camera.PERMISSIONS:
        sh(f"pm grant {s} android.permission.{p}")
    sh(f"cmd appops set {s} GET_USAGE_STATS default; am force-stop {s}; am start -W -n {s}/.Cam")
    assert tools.usage_access(A) is False
    press("Приложения")
    press("Дать разрешение")
    assert until(lambda: "settings" in front()), front()
    shot("access")
    ok, out = tools.usage_grant(A)
    assert ok and tools.usage_access(A), out
    back()
    press(r"Системные \d+", True)
    assert until(lambda: re.search(r'text="[\d,]+ [МГК]Б"', seen())), "no sizes"
    assert "Дать разрешение" not in seen()
    shot("system")
    press("По размеру")
    press("По названию")
    press("Поиск приложения")
    sh("input text com.android.settings")
    if "mInputShown=true" in sh("dumpsys input_method | grep mInputShown"):
        core.key(A, "KEYCODE_BACK")
    press('Отметить: [^"]+', True)
    assert until(lambda: "Отмечено: 1" in seen())
    marks = sh(f"cat {core.HELPER_FILES}/marks.json")
    assert '"com.android.settings' in marks, marks
    shot("marked")
    press('Важно: [^"]+', True)
    assert until(lambda: "settings" in front()), front()
    back()
    press("Сбросить")
    assert until(lambda: "Отмечено" not in seen()) and "com.android" not in sh(f"cat {core.HELPER_FILES}/marks.json")
    press("Разрешения")
    shot("permissions")
    press("Местоположение")
    press("Показать")
    assert until(lambda: "Скрыть" in seen())
    shot("location")
    core.key(A, "KEYCODE_BACK")
    assert until(lambda: "Микрофон" in seen())  # back to the list of permissions, not out of the window
    sh(f"am force-stop {s}")
    return marks


def main():
    os.makedirs(OUT, exist_ok=True)
    core.data_dir = lambda: OUT
    core.ADB = core.find_adb() or "adb"
    global API
    API = int(sh("getprop ro.build.version.sdk"))
    for s in (A, B):  # the shared storage appears a little after the start
        core.run(["-s", s, "shell", "while [ ! -d /sdcard/Download ]; do sleep 1; done"], timeout=120)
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
            print(f"FAIL {fn.__name__}\n{traceback.format_exc()[-6000:]}", flush=True)
    print("RESULT", len(CHECKS) - len(bad), "ok,", "failed: " + ", ".join(bad) if bad else "all fine")
    sys.exit(bool(bad))


main()
