"""ADB logic: devices, packages, actions, log, updater. No GUI here."""
import hashlib
import json
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from i18n import T, t
import updater

VERSION = "2.3.0"
REPO = "amanbayoff/adb-manager"
WIN = os.name == "nt"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
os.environ.setdefault("NoDefaultCurrentDirectoryInExePath", "1")  # Windows: never run adb/powershell/cmd from the current folder
ADB = None  # set by the app after find_adb()
on_log = None  # optional callback(line) for the GUI

CRITICAL = {
    "android", "com.android.systemui", "com.android.settings", "com.android.launcher3",
    "com.google.android.apps.nexuslauncher", "com.android.phone", "com.android.server.telecom",
    "com.android.providers.telephony", "com.google.android.gms", "com.google.android.gsf",
    "com.android.packageinstaller", "com.google.android.packageinstaller",
    "com.android.permissioncontroller", "com.google.android.permissioncontroller",
    "com.android.inputmethod.latin", "com.google.android.inputmethod.latin",
    "com.android.shell", "com.android.externalstorage", "com.android.documentsui",
    "com.android.networkstack", "com.google.android.networkstack", "com.android.bluetooth",
    "com.android.nfc", "com.android.keychain", "com.android.location.fused",
    "com.android.se", "com.android.vending", "com.android.webview", "com.google.android.webview",
    "com.android.wifi.resources", "com.android.extservices", "com.google.android.ext.services",
    "com.android.carrierconfig", "com.android.mms.service", "com.android.ims",
}
FAIL_RE = re.compile(r"Failure|Exception|Error|doesn't exist")


def base_dir():
    return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))


def data_dir():
    """Folder for settings and log: next to the exe, else %APPDATA%/adb-manager (~ elsewhere)."""
    for d in (base_dir(), os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "adb-manager")):
        try:  # os.access lies about Program Files on Windows, so really try
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "adb-manager.log"), "a").close()
            return d
        except OSError:
            pass
    return base_dir()


def short(out, n=200):
    """The one line of adb output that matters: the error line, else the last line."""
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    s = next((l for l in lines if FAIL_RE.search(l)), lines[-1] if lines else "")
    m = len(s) > n and re.search(r"Failure \[|error:|Error|Exception", s)  # long path first: keep the code
    s = "…" + s[m.start():] if m and m.start() else s
    return s if len(s) <= n else s[:n] + "…"


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {str(msg).replace(chr(10), ' ')}"
    try:
        p = os.path.join(data_dir(), "adb-manager.log")
        big = os.path.isfile(p) and os.path.getsize(p) > 1_000_000  # shortcut: the log restarts at 1 MB, rotate if history matters
        with open(p, "w" if big else "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    if on_log:
        on_log(line)
    return line


def find_adb(base=None):
    return find_tool("adb", base)


def find_tool(name, base=None):
    """Program folder, then its <name> subfolder (bundled scrcpy), then PATH (adb, fastboot, scrcpy)."""
    exe = name + ".exe" if WIN else name
    p = next((p for p in (os.path.join(base or base_dir(), exe), os.path.join(base or base_dir(), name, exe))
              if os.path.isfile(p)), None)
    return p or shutil.which(name)


def run(args, adb=None, timeout=120, stdin=None):
    adb = adb or ADB or find_adb()
    if not adb:
        return False, t("adb.missing")
    try:
        r = subprocess.run([adb, *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, creationflags=NO_WINDOW, input=stdin)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)


def devices():
    ok, out = run(["devices", "-l"])
    if not ok:  # adb server trouble, not "no phone"
        raise RuntimeError(t("core.adb", e=short(out, 120)))
    res = []
    for line in out.splitlines() if ok else []:
        parts = line.split()
        if len(parts) < 2 or line.startswith(("List of", "*")):
            continue
        model = next((p[6:] for p in parts[2:] if p.startswith("model:")), "")
        res.append((parts[0], parts[1], model.replace("_", " ")))
    return res


def _pm(serial, *flags):
    ok, out = run(["-s", serial, "shell", "pm", "list", "packages", *flags])
    if not ok:  # a silent empty set would mark every app as removed
        raise RuntimeError(t("core.adb", e=short(out)))
    return {p for p in (l[8:].strip() for l in out.splitlines() if l.startswith("package:")) if PKG_RE.match(p)}  # the phone wrote it


_Thread = threading.Thread  # the real class, kept: a replaced threading.Thread must not change this helper


def _together(*calls):
    """Run the calls at the same time, return their results in order; the first error is raised."""
    res = [None] * len(calls)

    def one(i):
        try:
            res[i] = (True, calls[i]())
        except Exception as e:
            res[i] = (False, e)
    threads = [_Thread(target=one, args=(i,), daemon=True) for i in range(len(calls))]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    for ok, value in res:
        if not ok:
            raise value
    return [value for _, value in res]


def packages(serial, kind="user"):
    inst, every, system, disabled = _together(*(lambda f=f: _pm(serial, *f) for f in ((), ("-u",), ("-s", "-u"), ("-d",))))
    removed = every - inst
    names = {"user": inst - system, "system": inst & system, "disabled": disabled,
             "removed": removed, "all": every | inst}[kind]
    return [{"name": n, "system": n in system, "disabled": n in disabled, "removed": n in removed}
            for n in sorted(names)]


def _act(serial, *cmd, timeout=120):
    ok, out = run(["-s", serial, *cmd], timeout=timeout)
    return ok and not FAIL_RE.search(out), out


def uninstall(serial, pkg, full=False):
    """full: a normal app, removed with its data for every user. Otherwise (system app) only hidden for user 0 (-k)."""
    return _act(serial, "shell", "pm", "uninstall", *(() if full else ("-k", "--user", "0")), pkg)


def hide(serial, pkg):
    """Hide a system app. Android 17 allows that only to root: there the app is turned off instead.
    (ok, output, what was done: "uninstall" or "disable")."""
    ok, out = uninstall(serial, pkg)
    if ok or "not installed" in out:
        return ok, out, "uninstall"
    if "only root" not in out.lower():
        got, sdk = run(["-s", serial, "shell", "getprop", "ro.build.version.sdk"], timeout=15)
        if not (got and sdk.strip().isdigit() and int(sdk) >= 37):
            return False, out, "uninstall"
    ok, off = disable(serial, pkg)
    return ok, off if ok else t("core.locked", e=short(off)), "disable"


def restore(serial, pkg):
    return _act(serial, "shell", "cmd", "package", "install-existing", pkg)


def disable(serial, pkg):
    return _act(serial, "shell", "pm", "disable-user", "--user", "0", pkg)


def enable(serial, pkg):
    return _act(serial, "shell", "pm", "enable", pkg)


def install_apk(serial, *paths):
    """One APK, or several parts (split APK) of one app via install-multiple."""
    cmd = "install-multiple" if len(paths) > 1 else "install"
    return _act(serial, cmd, "-r", *paths, timeout=1800)  # big APKs over USB are slow


def backup(serial, pkg, folder):
    if not PKG_RE.match(pkg) or len(pkg) > 255 or pkg.lower() in ("con", "prn", "aux", "nul"):  # becomes part of a PC file name
        return False, t("core.apk_missing"), []
    ok, out = run(["-s", serial, "shell", "pm", "path", pkg])
    paths = [l[8:].strip() for l in out.splitlines() if l.startswith("package:")]
    if not paths:
        return False, out or t("core.apk_missing"), []
    outs, good, saved = [], True, []
    for p in paths:
        name = os.path.basename(p)
        if not (p.startswith("/") and re.fullmatch(r"[\w.-]+", name)):  # phone text: no path parts in a PC file name
            good = False
            continue
        dest = os.path.join(folder, f"{pkg}.apk" if name == "base.apk" else f"{pkg}-{name}")
        ok, o = run(["-s", serial, "pull", p, dest], timeout=1800)  # output holds the path; trust exit code
        good &= ok
        outs.append(o)
        saved += [dest] if ok else []
    return good, "\n".join(outs), saved


def apps_state(serial):
    """(text that changes when apps are added, removed, updated or frozen, {packages ticked on the phone}); None if it failed."""
    ok, out = run(["-s", serial, "shell", "pm list packages --show-versioncode 2>/dev/null || pm list packages; echo =; pm list packages -d; "
                   f"echo =; cat {HELPER_FILES}/marks.json 2>/dev/null; true"], timeout=30)
    parts = [x.strip() for x in re.split(r"^=$", out.replace("\r", ""), flags=re.M)]
    if not ok or len(parts) != 3 or "package:" not in parts[0]:
        return None
    try:
        marks = {p for p in json.loads(parts[2])["marks"] if isinstance(p, str) and PKG_RE.match(p)}
    except (ValueError, KeyError, TypeError):
        marks = set()
    return "\n".join("\n".join(sorted(p.split("\n"))) for p in parts[:2]), marks


def versions(serial):
    """{package: versionName} from one dumpsys call, filtered on the phone ({} if it fails)."""
    ok, out = run(["-s", serial, "shell", "dumpsys package packages | grep -E 'Package \\[|versionName='"], timeout=60)
    res, pkg = {}, None
    for line in out.splitlines() if ok else []:
        m = re.search(r"Package \[([^\]]+)\]", line)
        if m:
            pkg = m.group(1)
        elif pkg and "versionName=" in line:
            res.setdefault(pkg, line.split("versionName=", 1)[1].strip())  # first: the installed one
    return res


def apk_size(serial, pkg):
    """Bytes of the app's APK files (split parts too), or None."""
    ok, out = run(["-s", serial, "shell", "pm", "path", pkg], timeout=30)
    paths = [l[8:].strip() for l in out.splitlines() if l.startswith("package:")]
    if not paths:
        return None
    ok, out = run(["-s", serial, "shell", "stat -c %s " + " ".join(shlex.quote(p) for p in paths)], timeout=30)
    sizes = [int(x) for x in out.split() if x.isdigit()]
    return sum(sizes) if ok and len(sizes) == len(paths) else None


def is_critical(pkg):
    return pkg in CRITICAL or pkg.startswith("com.android.providers.")


# --- tools ---
PROPS = [("model", "ro.product.model"), ("maker", "ro.product.manufacturer"),
         ("serial", "ro.serialno"), ("cpu", "ro.board.platform"), ("abi", "ro.product.cpu.abi"),
         ("android", "ro.build.version.release"), ("sdk", "ro.build.version.sdk"), ("rom", "ro.build.display.id")]
REC = "/sdcard/adbm_record.mp4"


def getprop(serial):
    """{property: value} from one `getprop` call."""
    ok, out = run(["-s", serial, "shell", "getprop"], timeout=30)
    if not ok:
        raise RuntimeError(t("core.adb", e=short(out)))
    return dict(re.findall(r"^\[([^\]]+)\]: \[(.*)\]\s*$", out, re.M))


def device_info(serial):
    """[(label, value)] from one `getprop` call."""
    props = getprop(serial)
    props["ro.product.model"] = device_name(props) or props.get("ro.product.model", "")  # the commercial name, not "SM-S731B"
    return [(t("prop." + label), props.get(key) or (serial if key == "ro.serialno" else "—")) for label, key in PROPS]


def screenshot(serial, dest, tmp="/sdcard/adbm_screen.png"):
    """screencap to the phone, pull, delete there (binary-safe without exec-out)."""
    ok, out = _act(serial, "shell", "screencap", "-p", tmp, timeout=30)
    if ok:
        ok, out = run(["-s", serial, "pull", tmp, dest], timeout=60)
    run(["-s", serial, "shell", "rm", "-f", tmp], timeout=15)
    return ok, out


def record_start(serial):
    # shortcut: Android stops screenrecord itself after 180 s, split into parts if users need longer videos
    return subprocess.Popen([ADB or find_adb(), "-s", serial, "shell", "screenrecord", REC],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)


def record_stop(serial, proc, dest=None):
    """SIGINT lets screenrecord finish the mp4 properly, then pull it (dest None: just delete it)."""
    # shortcut: no pkill before Android 6, there the video is cut by kill and may not play; fix if such users appear
    run(["-s", serial, "shell", "pkill", "-INT", "screenrecord"], timeout=15)
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()
    time.sleep(1)  # the phone finishes writing the file after the process exits
    ok, out = run(["-s", serial, "pull", REC, dest], timeout=300) if dest else (True, "")
    run(["-s", serial, "shell", "rm", "-f", REC], timeout=15)
    return ok, out


def reboot(serial, mode=""):
    return run(["-s", serial, "reboot", *([mode] if mode else [])], timeout=30)


KEYS = {"vol_up": 24, "vol_down": 25, "power": 26, "camera": 27}  # label: i18n "key.<name>"


def key(serial, code):
    return _act(serial, "shell", "input", "keyevent", str(code), timeout=15)


WAKE = 224  # KEYCODE_WAKEUP: turns the screen on, never off
SLEEP = 223  # KEYCODE_SLEEP: turns the screen off, never on


def input_blocked(serial):
    """The phone refuses clicks and keys from the PC (Xiaomi, Oppo and others need one more switch). Key 0 does nothing."""
    return "INJECT_EVENTS" in run(["-s", serial, "shell", "input", "keyevent", "0"], timeout=15)[1]


def open_settings(serial, screen):
    """Open a settings screen of the phone: "APPLICATION_DEVELOPMENT_SETTINGS", "HARD_KEYBOARD_SETTINGS"."""
    return _act(serial, "shell", "am", "start", "-a", "android.settings." + screen, timeout=15)


def power_off(serial):
    """Switch the phone off (no root needed). The link breaks while the command runs, so adb may report a failure without a reason."""
    ok, out = run(["-s", serial, "shell", "reboot", "-p"], timeout=30)
    return ok or not out, out


def clear_cache(serial):
    """Ask Android to free app caches (all apps; no root). A huge size frees as much as it can."""
    return _act(serial, "shell", "pm", "trim-caches", "999G", timeout=120)


# Best-effort, non-root junk beyond trim-caches. Cache/temp only: app data, databases and settings are untouched.
# Each step may fail (scoped storage blocks /sdcard/Android/data on Android 11+); failures are ignored on purpose.
JUNK_CMDS = (
    "rm -rf /sdcard/Android/data/*/cache/* 2>/dev/null",      # every app's external cache
    "rm -rf /sdcard/DCIM/.thumbnails/* /sdcard/.thumbnails/* 2>/dev/null",  # thumbnails regenerate when needed
    "rm -rf /data/local/tmp/adbm-* 2>/dev/null",              # this program's own leftovers
    "true",  # the chain always ends 0, so a missing path never looks like an adb failure
)


def clear_junk(serial):
    """Delete cache/temp files pm trim-caches does not reach. Best effort; never raises. Returns nothing."""
    run(["-s", serial, "shell", " ; ".join(JUNK_CMDS)], timeout=120)
    run(["-s", serial, "logcat", "-b", "all", "-c"], timeout=30)  # empty the log buffers


def clear_all_caches(serial):
    """clear_cache and clear_junk, with df before and after: (ok, out, freed bytes, used before, used after).
    Freed is never negative (other writes can fill the disk meanwhile); no df answer: None for the sizes."""
    before = storage(serial)
    ok, out = clear_cache(serial)
    if ok:
        clear_junk(serial)
    after = storage(serial) if ok else before
    if not before or not after:
        return ok, out, None, before and before[0], after and after[0]
    return ok, out, max(0, before[0] - after[0]), before[0], after[0]


def log_dump(serial, path):
    """Save the phone log (logcat -d) to a file."""
    ok, out = run(["-s", serial, "logcat", "-d"], timeout=120)
    if ok:
        try:
            with open(path, "w", encoding="utf-8", errors="replace") as f:
                f.write(out)
        except OSError as e:
            return False, str(e)
    return ok, out[-300:] if not ok else path


def scrcpy_major(exe):
    """Major version of scrcpy, for flags that were renamed in 2.0. Unknown -> 2 (assume modern)."""
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return 2
    m = re.search(r"scrcpy\s+(\d+)", out)
    return int(m.group(1)) if m else 2


UHID = ["--keyboard=uhid"]  # the phone sees a real keyboard: any language, by the layouts chosen on the phone


def scrcpy_args(exe, opts):
    """Command‑line flags from the saved options (0/False means "leave scrcpy's default")."""
    a = []
    if opts.get("scrcpy_size"):
        a += ["--max-size", str(opts["scrcpy_size"])]
    if opts.get("scrcpy_fps"):
        a += ["--max-fps", str(opts["scrcpy_fps"])]
    if opts.get("scrcpy_bitrate"):
        a += ["--video-bit-rate" if scrcpy_major(exe) >= 2 else "--bit-rate", f"{opts['scrcpy_bitrate']}M"]
    if opts.get("scrcpy_off"):
        a += ["--turn-screen-off"]
    if opts.get("scrcpy_awake"):
        a += ["--stay-awake"]
    if opts.get("scrcpy_touches"):
        a += ["--show-touches"]
    if opts.get("scrcpy_uhid") and scrcpy_major(exe) >= 3:
        a += UHID
    return a


def scrcpy(serial, opts=None):
    """Start scrcpy if it is present; returns error text or None. opts: the saved mirroring options (or None)."""
    exe = find_tool("scrcpy")
    if not exe:
        return t("core.no_scrcpy")
    try:
        subprocess.Popen([exe, "-s", serial] + scrcpy_args(exe, opts or {}), close_fds=True,
                         env=dict(os.environ, ADB=ADB or find_adb() or "adb"))  # own console: scrcpy prints errors there
    except OSError as e:
        return t("core.scrcpy_fail", e=e)
    return None


APP_VIEWS = {"phone": (440, 880), "wide": (1280, 800)}  # window of one app, at 160 dpi and 100 % scale


def scrcpy_app_args(major, pkg, name, opts, scale=1.0, sound=True):
    """Flags for one app on its own virtual display. Mirroring's size limit does not apply here."""
    w, h = (round(x * scale) for x in APP_VIEWS.get(opts.get("app_view"), APP_VIEWS["phone"]))
    a = [f"--new-display={w}x{h}/{round(160 * scale)}", "--start-app=" + pkg, "--window-title=" + name, "--no-vd-system-decorations"]
    if major >= 4:  # the app follows the size of the window; its keyboard opens in that window
        a += ["--flex-display", "--keep-active", "--display-ime-policy=local"]
    if opts.get("scrcpy_uhid"):
        a += UHID
    if not sound:
        a += ["--no-audio"]
    if opts.get("scrcpy_fps"):
        a += ["--max-fps", str(opts["scrcpy_fps"])]
    if opts.get("scrcpy_bitrate"):
        a += ["--video-bit-rate", f"{opts['scrcpy_bitrate']}M"]
    return a


def scrcpy_app(serial, pkg, name, opts, scale=1.0, sound=True, wait=6):
    """Open one app in a window: (error text or None, process). Waits a little, since scrcpy fails only after a start."""
    exe = find_tool("scrcpy")
    if not exe:
        return t("core.no_scrcpy"), None
    if not PKG_RE.match(pkg):
        return pkg, None
    major = scrcpy_major(exe)
    if major < 3:
        return t("appwin.old"), None
    out = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")  # a pipe nobody reads would block scrcpy
    try:
        proc = subprocess.Popen([exe, "-s", serial, *scrcpy_app_args(major, pkg, name, opts, scale, sound)], close_fds=True,
                                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=NO_WINDOW,
                                env=dict(os.environ, ADB=ADB or find_adb() or "adb"))
    except OSError as e:
        out.close()
        return t("core.scrcpy_fail", e=e), None
    with out:
        try:
            code = proc.wait(wait)
        except subprocess.TimeoutExpired:
            return None, proc  # still open: it works
        if not code:  # closed by the user already
            return None, None
        out.seek(0)
        lines = [x.strip() for x in out if x.strip()]
    return "\n".join([x for x in lines if "ERROR" in x][-4:] or lines[-4:]) or f"scrcpy: {code}", None


def battery(serial):
    """Battery percent, or None."""
    ok, out = run(["-s", serial, "shell", "dumpsys", "battery"], timeout=15)
    m = ok and re.search(r"^\s*level: (\d+)", out, re.M)
    return int(m.group(1)) if m else None


# shortcut: vendor sysfs names differ per phone and are not checked on real ones; the first non-empty name wins, else "?" (Unknown)
BAT_DIR = "/sys/class/power_supply/battery/"
BAT_NODES = {"cycles": ("cycle_count", "battery_cycle", "batt_cycle", "fg_cycle"),
             "asoh": ("batt_asoc", "asoc", "fg_asoc"), "bsoh": ("batt_bsoh", "bsoh"),
             "first": ("first_use_date", "batt_first_use", "fud"), "genuine": ("batt_authentic", "authentic", "batt_auth"),
             "wfast": ("wc_fast_charge", "wireless_fast_charge")}
BAT_UEVENT = {"cycles": ("POWER_SUPPLY_CYCLE_COUNT", "POWER_SUPPLY_BATT_CYCLE", "POWER_SUPPLY_BATTERY_CYCLE"),
              "asoh": ("POWER_SUPPLY_BATT_ASOC", "POWER_SUPPLY_ASOC")}  # same names in uevent, one file read
# dumpsys battery itself carries them on some phones (e.g. Samsung: "battery_cycle", "mSavedBatteryAsoc")
BAT_DUMP = {"cycles": ("battery_cycle", "batt_cycle", "cycle_count", "cycle count", "cycles"),
            "asoh": ("mSavedBatteryAsoc", "batt_asoc", "asoc")}
BAT_CMD = "dumpsys battery; echo ===; cat " + BAT_DIR + "uevent 2>/dev/null; for n in " + " ".join(n for v in BAT_NODES.values() for n in v) + \
          "; do v=$(cat " + BAT_DIR + "$n 2>/dev/null); [ -n \"$v\" ] && echo \"$n=$v\"; done; " \
          "echo ===; dumpsys android.hardware.health.IHealth/default 2>/dev/null | grep -i cycle; " \
          "dumpsys batteryproperties 2>/dev/null | grep -i cycle; true"  # last empty node must not make the exit code non-zero ("Ошибка ADB")


def battery_cycles_extra(dump, health):
    """Cycle count where no plain field has it: Samsung's usage counter (hundredths of a cycle), else the
    Android 14 health service ("cycle count: N"). None if neither says."""
    use = dump.get("mSavedBatteryUsage", "")
    if re.fullmatch(r"\[?\d+\]?", use) and int(use.strip("[]")) >= 100:
        return int(use.strip("[]")) // 100
    m = re.search(r"cycle[ _]?count\s*[:=]\s*(\d+)", health, re.I)
    return int(m.group(1)) if m and int(m.group(1)) > 0 else None


def battery_raw(serial):
    """Everything battery_details reads, as text: saved to a file when a figure is missing on some phone."""
    ok, out = run(["-s", serial, "shell", BAT_CMD], timeout=30)
    if not ok:
        raise RuntimeError(t("core.adb", e=short(out)))
    return out


def battery_details(serial):
    """[(i18n key, value text)] for the battery details window; what the phone does not tell is "?"."""
    ok, out = run(["-s", serial, "shell", BAT_CMD], timeout=30)
    if not ok:
        raise RuntimeError(t("core.adb", e=short(out)))
    dump, _, nodes = out.partition("===")
    nodes, _, health = nodes.partition("===")
    d = dict(re.findall(r"^\s*([\w ]+?): (.*?)\s*$", dump, re.M))
    n = dict(re.findall(r"^(\w+)=(.*?)\s*$", nodes, re.M))
    n = {k.lower(): v for k, v in n.items()}  # sysfs files and uevent lines, one namespace
    n.update((k.lower(), v) for k, v in re.findall(r"^\s*([\w ]+?)=(.*?)\s*$", dump, re.M))
    n.update((k.lower(), v) for k, v in d.items() if k.lower() not in n)
    node = lambda k: next((n[x.lower()] for x in BAT_NODES.get(k, ()) + BAT_UEVENT.get(k, ()) + BAT_DUMP.get(k, ())
                           if n.get(x.lower())), "")
    num = lambda v: float(v) if re.fullmatch(r"-?\d+(\.\d+)?", v or "") else None
    dec = lambda x, f: f"{x:{f}}".replace(".", ",")
    yes = lambda v: {"1": "yes", "true": "yes", "0": "no", "false": "no"}.get((v or "").lower(), "?")
    volt, temp = num(d.get("voltage")), num(d.get("temperature"))
    soh = lambda v: f"{int(num(v))} %" if num(v) is not None else "?"
    first = node("first")
    if re.fullmatch(r"\d{8}", first):  # 20260212 -> 12.02.2026
        first = f"{first[6:]}.{first[4:6]}.{first[:4]}"
    cyc = num(node("cycles"))
    if not cyc:  # nothing, or a phone that reports 0 in the plain field
        extra = battery_cycles_extra(d, health)
        cyc = extra if extra is not None else cyc
    return [("bat.level", f"{d['level']}%" if d.get("level", "").isdigit() else "?"),
            ("bat.tech", d.get("technology") or "?"),
            ("bat.volt", (dec(volt / 1000, ".3f") + " V") if volt is not None else "?"),
            ("bat.temp", (dec(temp / 10, ".1f") + " °C") if temp is not None else "?"),
            ("bat.genuine", yes(node("genuine"))),
            ("bat.wfast", {"yes": "yes", "no": "no"}.get(yes(node("wfast")), "?")),
            ("bat.cycles", f"{int(cyc)}" if cyc is not None else "?"),
            ("bat.asoh", soh(node("asoh"))), ("bat.bsoh", soh(node("bsoh"))),
            ("bat.first", first or "?")]


def storage(serial):
    """(used, total) bytes of /data, or None."""
    # shortcut: toybox df (Android 6+); older df prints "25.0G" and gives None, parse that if such users appear
    ok, out = run(["-s", serial, "shell", "df", "-k", "/data"], timeout=15)
    for line in out.splitlines()[1:] if ok else []:
        p = line.split()
        if len(p) >= 4 and p[1].isdigit() and p[2].isdigit():
            return int(p[2]) * 1024, int(p[1]) * 1024
    return None


def conn_type(serial):
    """"Wi‑Fi" for ip:port and mDNS (adb-XXXX._adb-tls-connect._tcp) serials, else "USB"."""
    return "Wi‑Fi" if ":" in serial or "._tcp" in serial else "USB"


def screen_png(serial, dest):
    """The phone's current screen as a PNG on the PC (shown in the phone frame when there is no picture)."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    return screenshot(serial, dest, "/sdcard/adbm_live.png")  # its own file: "Screenshot" may run meanwhile


# --- factory reset (no root: only the phone's own reset screen) ---
# shortcut: AOSP-style screens only, vendors rename them (then the main Settings opens); add ones users report
RESET_SCREENS = ["com.android.settings/.Settings$FactoryResetActivity",  # Android 12+
                 "com.android.settings/.Settings$ResetDashboardActivity",  # Android 8-11: "Reset options"
                 "com.android.settings/.Settings$PrivacySettingsActivity"]  # Android 7 and older: "Backup & reset"


def open_reset(serial):
    """Open the reset screen, else the main Settings. Returns (ok, "reset" | "settings" | adb output)."""
    for comp in RESET_SCREENS:  # "$" must be quoted: the phone's shell would expand it
        ok, out = _act(serial, "shell", "am start -n " + shlex.quote(comp), timeout=15)
        if ok and "does not exist" not in out:
            return True, "reset"
        if "not found" in out or "offline" in out:
            return False, out
    ok, out = _act(serial, "shell", "am", "start", "-a", "android.settings.SETTINGS", timeout=15)
    return ok, "settings" if ok else out


GOOGLE_ACCOUNT_RE = re.compile(r"Account \{name=([^,]+), type=com\.google\}")


def google_accounts(serial):
    """Sorted list of the Google account names on the phone (these trigger FRP after a reset). None if adb failed."""
    ok, out = run(["-s", serial, "shell", "dumpsys", "account"], timeout=20)
    if not ok:
        return None
    return sorted(set(GOOGLE_ACCOUNT_RE.findall(out)))


def open_accounts(serial):
    """Open the Accounts settings screen (to remove a Google account), else the main Settings.
    Returns (ok, "accounts" | "settings" | adb output)."""
    ok, out = _act(serial, "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS", timeout=15)
    if ok and "does not exist" not in out:
        return True, "accounts"
    if "not found" in out or "offline" in out:
        return False, out
    ok, out = _act(serial, "shell", "am", "start", "-a", "android.settings.SETTINGS", timeout=15)
    return ok, "settings" if ok else out


# --- protected packages (never offered by the wizard, presets or the process manager) ---
HELPER = "io.github.amanbayoff.adbhelper"
PROTECT_WORDS = ("launcher", "inputmethod", "keyboard", "systemui", "telephony", "telecom", "dialer", "incallui",
                 "provider", "packageinstaller", "permissioncontroller", "webview", "bluetooth", "nfc")
PROTECT_PART = re.compile(r"^(phone|settings|stk\d*|gms|gsf)$")


def protected(pkg, extra=()):
    """Critical for the phone: CRITICAL, this phone's launcher/keyboard (extra), or a telling name part."""
    low = pkg.lower()
    return (is_critical(pkg) or pkg in extra or pkg == HELPER or any(w in low for w in PROTECT_WORDS)
            or any(PROTECT_PART.match(p) for p in low.split(".")))


def home_and_ime(serial):
    """Packages of the current launcher and keyboard of this phone ({} parts that fail to read)."""
    res = set()
    for cmd in (["cmd", "package", "resolve-activity", "--brief", "-a", "android.intent.action.MAIN",
                 "-c", "android.intent.category.HOME"], ["settings", "get", "secure", "default_input_method"]):
        ok, out = run(["-s", serial, "shell", *cmd], timeout=15)
        line = next((l.strip() for l in reversed(out.splitlines()) if "/" in l), "") if ok else ""
        if line:
            res.add(line.split("/")[0])
    return res


# --- unwanted apps wizard: cumulative levels; lists are a guess per brand, protected() still filters them ---
DEBLOAT = [
    # 1 basic: ads, analytics, telemetry
    ["com.miui.analytics", "com.miui.msa.global", "com.miui.daemon", "com.miui.hybrid", "com.facebook.appmanager",
     "com.facebook.services", "com.facebook.system", "com.samsung.android.dqagent", "com.opos.ads",
     "com.google.android.feedback"],
    # 2 safe: optional vendor extras
    ["com.miui.weather2", "com.miui.compass", "com.miui.yellowpage", "com.miui.bugreport", "com.miui.cleanmaster",
     "com.xiaomi.mipicks", "com.xiaomi.glgm", "com.samsung.android.app.spage", "com.samsung.android.app.tips",
     "com.samsung.android.bixby.agent", "com.heytap.market"],
    # 3 medium: vendor browsers, music, video, game stores
    ["com.mi.globalbrowser", "com.miui.player", "com.miui.videoplayer", "com.sec.android.app.sbrowser",
     "com.sec.android.app.music", "com.samsung.android.game.gamehome", "com.heytap.browser", "com.heytap.music",
     "com.netflix.mediaclient", "com.microsoft.skydrive"],
    # 4 maximum: Google and vendor apps most people can live without
    ["com.google.android.youtube", "com.google.android.apps.youtube.music", "com.google.android.videos",
     "com.google.android.apps.tachyon", "com.google.android.apps.maps", "com.google.android.apps.photos",
     "com.google.android.apps.docs", "com.google.android.apps.magazines", "com.google.android.apps.subscriptions.red",
     "com.samsung.android.app.notes", "com.miui.notes"],
]


def debloat(serial, level):
    """[(pkg, level)] for levels 1..level: installed, enabled and not protected on this phone."""
    on, extra = _pm(serial, "-e"), home_and_ime(serial)
    return [(p, i + 1) for i, lst in enumerate(DEBLOAT[:level]) for p in lst if p in on and not protected(p, extra)]


# --- suspicious apps: a hint list for the owner, never removed automatically ---
STORES = {"com.android.vending", "com.sec.android.app.samsungapps", "com.xiaomi.mipicks", "com.xiaomi.market",
          "com.huawei.appmarket", "com.heytap.market", "com.amazon.venezia", "org.fdroid.fdroid", "com.aurora.store"}
INSTALLER_RE = re.compile(r"^package:(\S+)\s+installer=(\S+)", re.M)


def _enabled_services(serial, key):
    """Packages with an enabled accessibility service / notification listener (settings secure <key>)."""
    ok, out = run(["-s", serial, "shell", "settings", "get", "secure", key], timeout=15)
    return {x.split("/")[0] for x in out.strip().split(":") if "/" in x} if ok else set()


def odd_name(pkg):
    """shortcut: only the last name part is judged (random-looking or digit-heavy), tune on real phones."""
    last = pkg.split(".")[-1].lower()
    return "." not in pkg or (len(last) >= 8 and (not re.search("[aeiouy]", last) or sum(c.isdigit() for c in last) >= len(last) / 3))


def suspicious(serial):
    """[(pkg, [reason keys])] of normal (non-system) apps, most reasons first. Hints only: antivirus it is not.
    shortcut: the `package:X  installer=Y` line format of `pm list packages -i` is not checked on a real phone (adb.md only says "-i: See the installer"), check it on real phones and vendors"""
    ok, out = run(["-s", serial, "shell", "pm", "list", "packages", "-3", "-i"])
    if not ok:
        raise RuntimeError(t("core.adb", e=short(out)))
    acc, nl = (_enabled_services(serial, k) for k in ("enabled_accessibility_services", "enabled_notification_listeners"))
    res = []
    for pkg, inst in INSTALLER_RE.findall(out):
        if pkg == HELPER:
            continue
        why = (["ssusp.store"] if inst not in STORES else []) + (["ssusp.acc"] if pkg in acc else []) + (
            ["ssusp.nl"] if pkg in nl else []) + (["ssusp.name"] if odd_name(pkg) else [])
        if why:
            res.append((pkg, why))
    return sorted(res, key=lambda r: (-len(r[1]), r[0]))


STANDBY = {40: "rare", 45: "restricted", 50: "never"}  # Android App Standby buckets that mean "rarely/never opened"


def unused_apps(serial):
    """User apps Android keeps in a low standby bucket (rare/restricted/never), i.e. seldom opened.
    One on‑device loop, so it is a single adb round trip. Returns [(pkg, "rare"|"restricted"|"never")]
    sorted least‑used first, or None when the device does not report buckets (Android 8 and older)."""
    cmd = ("for p in $(pm list packages -3 | cut -d: -f2); do "
           "echo \"$p $(am get-standby-bucket $p 2>/dev/null)\"; done")
    ok, out = run(["-s", serial, "shell", cmd], timeout=90)
    if not ok:
        return None
    res, seen = [], False
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            seen = True
            label = STANDBY.get(int(parts[1]))
            if label and parts[0] != HELPER:
                res.append((parts[0], label))
    return sorted(res, key=lambda r: (-{"rare": 40, "restricted": 45, "never": 50}[r[1]], r[0])) if seen else None


# --- app cache (external only: the internal one needs root) ---
PKG_RE = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*\Z", re.A)


def _du(serial, path):
    """KB used by a phone folder, or None if it is missing or not readable."""
    ok, out = run(["-s", serial, "shell", "du -sk " + shlex.quote(path)], timeout=60)
    m = re.search(r"^(\d+)\s", out, re.M)
    return int(m.group(1)) if ok and m else None


def clear_app_cache(serial, pkg):
    """Empty /sdcard/Android/data/<pkg>/cache. Returns ("ok", freed bytes) | ("empty", 0) | ("none", 0)."""
    if not PKG_RE.match(pkg):
        return "none", 0
    d = f"/sdcard/Android/data/{pkg}/cache"
    before = _du(serial, d)
    if before is None:
        return "none", 0
    if before <= 4:  # an empty folder itself takes a block
        return "empty", 0
    run(["-s", serial, "shell", f"rm -rf {shlex.quote(d)}/* {shlex.quote(d)}/.[!.]*"], timeout=120)
    after = _du(serial, d)
    return ("ok", (before - after) * 1024) if after is not None and after < before else ("none", 0)


def force_stop(serial, pkg):
    return _act(serial, "shell", "am", "force-stop", pkg, timeout=15)


# --- processes ---
def processes(serial):
    """[{"name", "pid", "rss" (KB), "user", "pkg" (None: native), "own" (user app)}] from ps."""
    # shortcut: toybox ps (Android 8+); older ps rejects -A/-o and the list is empty, add plain `ps` if users ask
    ok, out = run(["-s", serial, "shell", "ps", "-A", "-o", "USER,PID,RSS,NAME"], timeout=30)
    if not ok:
        raise RuntimeError(t("core.adb", e=short(out)))
    pkgs, own = _pm(serial), _pm(serial, "-3")
    res = []
    for line in out.splitlines()[1:]:
        p = line.split(None, 3)
        if len(p) == 4 and p[1].isdigit() and p[2].isdigit():
            pkg = p[3].split(":")[0]
            res.append(dict(name=p[3], pid=int(p[1]), rss=int(p[2]), user=p[0],
                            pkg=pkg if pkg in pkgs else None, own=pkg in own))
    return res


# --- presets ---
def make_preset(serial):
    """{"version": 1, "disabled": [...], "uninstalled": [...]} of this phone."""
    inst = _pm(serial)
    return {"version": 1, "disabled": sorted(_pm(serial, "-d")), "uninstalled": sorted(_pm(serial, "-u") - inst)}


def read_preset(path):
    """The preset in a file, checked (it may come from anyone). Raises ValueError with a plain message."""
    try:
        if os.path.getsize(path) > 1_000_000:
            raise ValueError
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        raise ValueError(t("preset.bad")) from e
    ok = isinstance(data, dict) and data.get("version") == 1 and all(
        isinstance(data.get(k), list) and len(data[k]) <= 5000 and
        all(isinstance(p, str) and len(p) <= 255 and PKG_RE.match(p) for p in data[k])
        for k in ("disabled", "uninstalled"))
    if not ok:
        raise ValueError(t("preset.bad"))
    return {"disabled": list(dict.fromkeys(data["disabled"])), "uninstalled": list(dict.fromkeys(data["uninstalled"]))}


def apply_preset(serial, preset, step=None, changed=None):
    """Freeze/remove each package. Returns {"ok", "missing", "critical", "failed": [(pkg, out)]}. step(i, n)."""
    known, extra = _pm(serial, "-u"), home_and_ime(serial)
    done = (_pm(serial, "-d"), known - _pm(serial))  # already frozen / already removed: nothing to do
    jobs = [(p, disable) for p in preset["disabled"]] + [(p, uninstall) for p in preset["uninstalled"]]
    res = {"ok": [], "missing": [], "critical": [], "failed": []}
    for i, (p, fn) in enumerate(jobs, 1):
        if step:
            step(i, len(jobs))
        if p not in known:
            res["missing"].append(p)
        elif protected(p, extra):
            res["critical"].append(p)
        elif p in done[fn is uninstall]:  # same phone the preset was saved on: no "not installed" failure
            res["ok"].append(p)
        else:
            ok, out = fn(serial, p)
            log(f"{t('preset.title')} {p}: " + ("OK" if ok else t("fail", e=short(out))))
            if ok:
                res["ok"].append(p)
                if changed:
                    changed("disable" if fn is disable else "uninstall", p)
            else:
                res["failed"].append((p, out))
    return res


# --- this program's own cache ---
def cache_dir(name):
    """Folder of a cache this program fills itself ("images", "icons")."""
    return os.path.join(data_dir(), "cache", name)


def own_cache():
    """[(key, path, bytes)]: image and icon caches, the log file, the update cache."""
    d = data_dir()
    items = [("images", cache_dir("images")), ("icons", cache_dir("icons")), ("uad", cache_dir("uad")),
             ("log", os.path.join(d, "adb-manager.log")), ("update", os.path.join(d, "update-cache"))]
    return [(k, p, _size(p)) for k, p in items]


def _size(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(path) for f in fs
               if os.path.isfile(os.path.join(r, f)))


def clear_own_cache():
    """Delete the caches, empty the log (truncate: it stays open for appends). Returns freed bytes."""
    before = sum(n for _, _, n in own_cache())
    for key, path, _ in own_cache():
        if key == "log":
            open(path, "w").close()
        elif os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
    return before - sum(n for _, _, n in own_cache())


# --- device picture (Wikimedia: Wikipedia, Wikidata, Commons; official APIs, free licences) ---
UA = f"adb-manager/{VERSION} (https://github.com/{REPO})"  # Wikimedia answers 429 to clients without a contact
API = "https://{}/w/api.php?format=json&"
WIKI = API.format("en.wikipedia.org") + "action=query&generator=search&gsrsearch={}&gsrlimit=1" \
       "&prop=pageimages&piprop=thumbnail&pithumbsize=330"
WD_FIND = API.format("www.wikidata.org") + "action=wbsearchentities&language=en&limit=3&search={}"
WD_GET = API.format("www.wikidata.org") + "action=wbgetentities&props=claims&ids={}"
COMMONS = API.format("commons.wikimedia.org") + "action=query&generator=search&gsrnamespace=6&gsrlimit=3" \
          "&gsrsearch={}&prop=imageinfo&iiprop=url&iiurlwidth=330"
FILEPATH = "https://commons.wikimedia.org/wiki/Special:FilePath/{}?width=330"  # redirects to upload.wikimedia.org
IMG_HOSTS = ("upload.wikimedia.org", "commons.wikimedia.org")
# shortcut: fixed variant words; "A5 (2017)" and other year/edition suffixes pass as the same model, extend when a wrong picture is reported
VARIANTS = r"(5g|pro|plus|ultra|max|lite|mini|fe|s|e|x|\+|\d\w*)"  # "A52" is not "A52 5G" or "A52s"


MARKET_PROPS = ("ro.product.marketname", "ro.config.marketing_name", "ro.product.vendor.marketname", "ro.vendor.product.display")
# shortcut: only models checked by hand (Samsung sets no market name); key = "SM-" code without region letters, add when users report
SAMSUNG = {"S731": "Galaxy S25 FE", "S931": "Galaxy S25", "S936": "Galaxy S25+", "S938": "Galaxy S25 Ultra",
           "S921": "Galaxy S24", "S926": "Galaxy S24+", "S928": "Galaxy S24 Ultra", "A525": "Galaxy A52"}


def market_name(props):
    """Commercial model name ("Galaxy S25 FE"): the phone's own market-name property, else the Samsung table, else ""."""
    for key in MARKET_PROPS:
        if props.get(key, "").strip():
            return props[key].strip()
    m = re.match(r"SM-([A-Z]\d{3})", props.get("ro.product.model", "").strip())
    return SAMSUNG.get(m.group(1), "") if m else ""


def device_name(props):
    """"Samsung Galaxy A52": brand + market name (else model); the brand once."""
    brand = props.get("ro.product.brand") or props.get("ro.product.manufacturer") or ""
    model = (market_name(props) or props.get("ro.product.model") or "").strip()
    if not model:
        return ""
    makers = {brand.lower(), (props.get("ro.product.manufacturer") or "").lower()} - {""}
    if any(model.lower().startswith(m + " ") for m in makers) or not brand:
        return model
    return brand[:1].upper() + brand[1:] + " " + model


def _tokens(name):
    return [w for w in name.lower().split() if any(ch.isdigit() for ch in w)]


def wiki_match(name, title, file):
    """Owner's strict rule: page title is the name (brand may be missing) and the file names the model."""
    low, title = name.lower(), title.lower().replace("_", " ")
    rest = low.split(" ", 1)[1] if " " in low else low
    return title in (low, rest) and any(w in file.lower().replace("_", " ") for w in _tokens(name))


def commons_match(name, title, file):
    """Commons has no page per phone: the file name must hold the model (brand optional) and no other variant after it."""
    low = name.lower()
    rest = low.split(" ", 1)[1] if " " in low else low
    f = re.sub(r"^\d+px-", "", os.path.splitext(file.lower().replace("_", " "))[0])
    for n in (low,) if rest.isdigit() else (low, rest):  # a bare number ("7") is not a model name
        m = re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])(.*)", f)
        if m and _tokens(name) and not re.match(r"^[\s,-]*" + VARIANTS + r"(?![a-z0-9])", m.group(1)):
            return True
    return False


def _get(url, limit, host=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=10) as r:
        if host and urllib.parse.urlsplit(r.geturl()).hostname != host:  # a redirect must not leave Wikimedia
            raise ValueError(r.geturl())
        return r.read(limit)


def _json(url):
    return json.loads(_get(url, 1_000_000))


def _pages(data):
    return list(((data.get("query") or {}).get("pages") or {}).values())


def _from_wikipedia(name):
    return [(str(p.get("title", "")), str((p.get("thumbnail") or {}).get("source") or ""))
            for p in _pages(_json(WIKI.format(urllib.parse.quote(name))))]


def _from_wikidata(name):
    found = _json(WD_FIND.format(urllib.parse.quote(name))).get("search") or []
    ids = "|".join(str(x["id"]) for x in found if re.fullmatch(r"Q\d+", str(x.get("id"))))
    if not ids:
        return []
    ents = _json(WD_GET.format(ids)).get("entities") or {}
    out = []
    for x in found:  # P18 = "image": a Commons file name
        claims = (ents.get(x.get("id")) or {}).get("claims", {}).get("P18") or []
        file = next((str(c["mainsnak"]["datavalue"]["value"]) for c in claims
                     if (c.get("mainsnak") or {}).get("datavalue")), "")
        if file:
            out.append((str(x.get("label", "")), FILEPATH.format(urllib.parse.quote(file.replace(" ", "_")))))
    return out


def _from_commons(name):
    return [("", str((p.get("imageinfo") or [{}])[0].get("thumburl") or "")) for p in _pages(_json(COMMONS.format(
        urllib.parse.quote(name))))]


SOURCES = ((_from_wikipedia, wiki_match), (_from_wikidata, wiki_match), (_from_commons, commons_match))


def to_png(src, dst):
    """JPEG -> PNG (Tk reads no JPEG). Windows only, via .NET System.Drawing; False elsewhere or on failure."""
    # shortcut: needs Windows PowerShell + System.Drawing (every Windows 10/11 has them), add a decoder if that fails
    if not WIN:
        return False
    # paths go in env vars: PowerShell also takes the typographic quotes (’ in a user name) as string ends
    ps = ("Add-Type -AssemblyName System.Drawing; $i = [System.Drawing.Image]::FromFile($env:ADBM_SRC); "
          "$i.Save($env:ADBM_DST, [System.Drawing.Imaging.ImageFormat]::Png); $i.Dispose()")
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                       timeout=30, creationflags=NO_WINDOW, env=dict(os.environ, ADBM_SRC=src, ADBM_DST=dst))
    except (OSError, subprocess.SubprocessError):
        return False
    return os.path.isfile(dst)


NONE_TTL = 7 * 24 * 3600  # "no picture" is asked again after a week (Wikimedia grows)


def device_image(serial):
    """("ok", png path) | ("none", None) | ("offline", None) | ("error", None). Asks Wikimedia once per model:
    a picture or a "none" marker stays in the images cache; no answer (offline, error) leaves no marker."""
    name = device_name(getprop(serial))
    if not name:
        return "none", None
    d = cache_dir("images")
    base = os.path.join(d, re.sub(r"[^\w.-]+", "_", name.lower()))
    if os.path.isfile(base + ".png"):
        return "ok", base + ".png"
    if os.path.isfile(base + ".none2") and time.time() - os.path.getmtime(base + ".none2") < NONE_TTL:
        return "none", None
    img = ext = None
    try:
        for source, match in SOURCES:  # the first source with a strict match wins; later ones are not asked
            for title, src in source(name):
                url = urllib.parse.urlsplit(src)
                file = urllib.parse.unquote(url.path.rsplit("/", 1)[-1])
                e = os.path.splitext(file)[1].lower()
                if url.scheme == "https" and url.hostname in IMG_HOSTS and match(name, title, file) and \
                        e in (".png", ".gif", ".jpg", ".jpeg"):
                    img, ext = _get(src, 5_000_000, host="upload.wikimedia.org"), e
                    break
            if img:
                break
    except urllib.error.HTTPError:  # 429 and friends: not an answer about this model
        return "error", None
    except OSError:  # no internet, DNS, timeout
        return "offline", None
    except (ValueError, AttributeError, TypeError, KeyError):  # not the JSON we expect
        return "error", None
    os.makedirs(d, exist_ok=True)
    if img:
        tmp = base + ".tmp" + ext
        with open(tmp, "wb") as f:
            f.write(img)
        if ext in (".png", ".gif"):  # Tk reads GIF from any file name
            os.replace(tmp, base + ".png")
            return "ok", base + ".png"
        done = to_png(tmp, base + ".png")
        os.remove(tmp)
        if done:
            return "ok", base + ".png"
        if WIN:  # conversion broke here: try again next time
            return "error", None
    open(base + ".none2", "w").close()  # ".none2": markers of older versions are ignored
    return "none", None


# --- helper app: app labels and icons (android-helper/CONTRACT.md) ---
HELPER_FILES = f"/sdcard/Android/data/{HELPER}/files"


def helper_apk():
    """The copy built into the exe (an in-app update replaces only the exe), else the one in the program folder."""
    inside = os.path.join(getattr(sys, "_MEIPASS", ""), "helper", "adb-helper.apk")
    return inside if getattr(sys, "_MEIPASS", "") and os.path.isfile(inside) else os.path.join(base_dir(), "helper", "adb-helper.apk")


HELPER_VER = 5  # "helper" in index.json, versionCode of the APK; an older helper on the phone is replaced by the bundled APK


def helper_ver(serial):
    """versionCode of the helper on the phone, 0 if it is not installed."""
    ok, out = run(["-s", serial, "shell", "dumpsys", "package", HELPER], timeout=30)
    m = re.search(r"versionCode=(\d+)", out) if ok else None
    return int(m.group(1)) if m else 0


def helper_install(serial, force=False):
    """Put the helper on the phone if it is not there (force: install over it). Returns (ok, adb output or "missing")."""
    if not force and HELPER in _pm(serial, HELPER):
        return True, ""
    apk = helper_apk()
    if not os.path.isfile(apk):
        return False, "missing"
    ok, out = install_apk(serial, apk)
    if not ok and ("INSTALL_FAILED_UPDATE_INCOMPATIBLE" in out or "signatures do not match" in out.lower()):
        run(["-s", serial, "uninstall", HELPER], timeout=60)  # each build signs with a new key: old one must go
        ok, out = install_apk(serial, apk)
    log(t("helper.install") + ": " + ("OK" if ok else t("fail", e=short(out))))
    return ok, out


def _helper_once(serial, dest, wait):
    """One helper run: (read_index(dest), "") or (None, why it gave nothing). dest keeps the last good result."""
    run(["-s", serial, "shell", "am", "force-stop", HELPER], timeout=15)  # an older run still working would mix files
    run(["-s", serial, "shell", "rm", "-f", HELPER_FILES + "/index.json"], timeout=15)
    ok, out = _act(serial, "shell", "am", "start", "-W", "-n", HELPER + "/.Dump", timeout=60)
    if not ok:
        return None, "am start: " + short(out)
    for i in range(wait):
        ok, out = run(["-s", serial, "shell", "ls", HELPER_FILES + "/index.json"], timeout=15)
        if ok and "No such" not in out:
            break
        time.sleep(1)
    else:
        return None, "index.json"
    return _take(serial, HELPER_FILES, dest)


DIRECT_APK = "/data/local/tmp/adbm-helper.apk"
DIRECT_OUT = "/data/local/tmp/adbm_out"


def _take(serial, src, dest):
    """Pull a result folder of the helper; dest is replaced only by a readable one. Returns (read_index, why)."""
    new = dest + ".new"
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    ok, out = run(["-s", serial, "pull", src, new], timeout=300)  # new missing: the folder becomes new
    if not ok or not read_index(new):
        shutil.rmtree(new, ignore_errors=True)
        return None, "pull: " + short(out) if not ok else "index.json?"
    shutil.rmtree(dest, ignore_errors=True)
    os.replace(new, dest)
    return read_index(dest), ""


def fresh_info(serial, dest):
    """read_info() asked from the phone now, without icons: old times of use must not decide what is deleted. {} if it failed."""
    apk, out_dir = DIRECT_APK + ".info", DIRECT_OUT + "_info"  # not the files of direct_dump: both may run at once
    if not os.path.isfile(helper_apk()) or not run(["-s", serial, "push", helper_apk(), apk], timeout=120)[0]:
        return {}
    ok, out = run(["-s", serial, "shell", f"rm -rf {out_dir}; CLASSPATH={apk} app_process /system/bin {HELPER}.Cli {out_dir} info"], timeout=150)
    res = read_info(dest) if "ADBM_OK" in out and _take(serial, out_dir, dest)[0] else {}
    if not res:
        log("info: " + short(out))
    run(["-s", serial, "shell", f"rm -rf {out_dir} {apk}"], timeout=30)
    return res


def direct_dump(serial, dest):
    """Names and icons with no install and no window: the helper APK runs through app_process as the adb shell user,
    so a locked screen or a frozen background app cannot stop it. (result, "") or (None, why)."""
    apk = helper_apk()
    if not os.path.isfile(apk):
        return None, "missing"
    ok, out = run(["-s", serial, "push", apk, DIRECT_APK], timeout=120)
    if not ok:
        return None, "push: " + short(out)
    cmd = (f"rm -rf {DIRECT_OUT}; CLASSPATH={DIRECT_APK} app_process /system/bin {HELPER}.Cli {DIRECT_OUT}")
    ok, out = run(["-s", serial, "shell", cmd], timeout=240)
    res, why = (None, "app_process: " + short(out)) if "ADBM_OK" not in out else _take(serial, DIRECT_OUT, dest)
    run(["-s", serial, "shell", f"rm -rf {DIRECT_OUT} {DIRECT_APK}"], timeout=30)
    return res, why


def app_icons(serial, dest):
    """(ok, error text, result): the windowless way first; the installed helper app only if that gave nothing."""
    res, why = direct_dump(serial, dest)
    if res:
        return True, "", res
    log(t("helper.direct_fail", why=why))
    ok, out = helper_install(serial)
    return ok, out, helper_dump(serial, dest) if ok else None


def helper_dump(serial, dest, wait=120, tries=2):
    """Run the helper, pull its files into dest. Returns read_index(dest), or None if it gave nothing.
    A failed run is logged with its reason and tried again with the bundled APK installed over it.
    An old helper (no "helper" version in index.json) is replaced for the next run."""
    for n in range(tries):
        res, why = _helper_once(serial, dest, wait)
        if res:
            if _helper_ver(dest) < HELPER_VER and os.path.isfile(helper_apk()):
                helper_install(serial, force=True)
            return res
        log(t("helper.fail", n=n + 1, why=why))
        if n + 1 < tries:
            if os.path.isfile(helper_apk()):
                helper_install(serial, force=True)
            time.sleep(3)
    return None


def _helper_ver(folder):
    try:
        with open(os.path.join(folder, "index.json"), encoding="utf-8") as f:
            v = json.load(f).get("helper", 1)
        return v if isinstance(v, int) else 1
    except (OSError, ValueError, AttributeError):
        return 1


INFO = ("app", "data", "cache", "first", "updated", "used", "source")


def read_info(folder):
    """{pkg: {app, data, cache: bytes; first, updated, used: Unix seconds; source: package}} from index.json. Unknown: None; used 0: never."""
    try:
        path = os.path.join(folder, "index.json")
        if os.path.getsize(path) > 5_000_000:
            return {}
        with open(path, encoding="utf-8") as f:
            info = json.load(f)["info"]
        res = {}
        for pkg, v in info.items():
            if PKG_RE.match(pkg) and len(v) == len(INFO) and all(type(x) is int for x in v[:6]) and isinstance(v[6], str):
                row = {k: None if x < 0 else x for k, x in zip(INFO, v[:3])}
                if row["app"] is None:
                    row["data"] = row["cache"] = None
                row.update({k: None if x < 0 else x // 1000 for k, x in zip(INFO[3:6], v[3:6])}, source=v[6] if PKG_RE.match(v[6]) else "")
                res[pkg] = row
        return res
    except (OSError, ValueError, KeyError, TypeError, AttributeError):  # an older helper, or odd
        return {}


def read_index(folder):
    """({pkg: label}, {pkg: icon path}) from the helper's index.json; anything odd is dropped (the phone wrote it)."""
    try:
        path = os.path.join(folder, "index.json")
        if os.path.getsize(path) > 5_000_000:
            return None
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    apps = data.get("apps") if isinstance(data, dict) and data.get("version") == 1 else None
    if not isinstance(apps, dict):
        return None
    # a package name is a plain file name here, never a path
    good = [p for p in apps if isinstance(p, str) and len(p) <= 255 and p.isascii() and PKG_RE.match(p)]
    labels = {p: " ".join(apps[p].split())[:100] for p in good if isinstance(apps[p], str) and apps[p].strip()}
    icons = {p: os.path.join(folder, p + ".png") for p in good if os.path.isfile(os.path.join(folder, p + ".png"))}
    return labels, icons


# --- files ---
# shortcut: toybox `ls -la` (Android 6+); old mksh ls has no size column for folders and lists nothing here
LS_RE = re.compile(r"^([dl-])\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+(\d{4}-\d\d-\d\d \d\d:\d\d)\s(.+)$")


def ls(serial, path):
    """[{"name", "dir", "size", "date"}] of a phone folder, folders first. Raises with the phone's message."""
    ok, out = run(["-s", serial, "shell", "ls -la " + shlex.quote(path.rstrip("/") + "/")], timeout=30)
    items = []
    for line in out.splitlines():
        m = LS_RE.match(line.rstrip("\r"))
        if m and m.group(4) not in (".", ".."):
            kind, size, date, name = m.groups()
            items.append(dict(name=name.split(" -> ")[0] if kind == "l" else name, dir=kind != "-",
                              size=int(size), date=date))  # links: mostly folders like /sdcard
    if not ok and not items:  # "Permission denied" lines alone still return the readable part
        raise RuntimeError(t("core.adb", e=short(out)))
    return sorted(items, key=lambda i: (not i["dir"], i["name"].lower()))


def push(serial, src, folder):
    return run(["-s", serial, "push", src, folder.rstrip("/") + "/"], timeout=1800)


# a phone path that is never deleted: roots and the storage / system folders themselves (their content is fine)
PROTECTED_RE = re.compile(r"^/(storage(/emulated)?(/[^/]+)?|storage/self/[^/]+|data/media(/\d+)?|mnt(/[^/]+)?|mnt/media_rw/[^/]+|mnt/runtime/[^/]+/[^/]+(/[^/]+)?|mnt/user/\d+(/[^/]+)?"
                          r"|sdcard|data|system|vendor|product|etc|proc|sys|dev|cache|[^/]*)$")


def _clean(path):
    """Normalized absolute phone path; "//sdcard" is "/sdcard" for the phone, so the leading slashes collapse."""
    return "/" + posixpath.normpath(path or "/").lstrip("/")


def rm_blocked(path):
    """Why a phone path must not be deleted (text), or "" if it may."""
    if not path.startswith("/") or ".." in path.split("/") or PROTECTED_RE.match(_clean(path)):
        return t("core.rm_blocked", p=path)
    return ""


def rm(serial, path):
    """Delete a phone file or folder (recursively), never a root or a storage root; log line is the caller's."""
    why = rm_blocked(path)
    if why:
        return False, why
    return run(["-s", serial, "shell", "rm -rf -- " + shlex.quote(_clean(path))], timeout=300)


def pull(serial, src, dest):
    return run(["-s", serial, "pull", src, dest], timeout=1800)


# --- console ---
DANGER_FB = ("flash", "flashall", "update", "erase", "format", "oem", "flashing", "boot", "set_active", "wipe", "-w", "--set-active",
             "wipe-super", "gsi", "create-logical-partition", "delete-logical-partition", "resize-logical-partition", "snapshot-update")


def split_args(cmd):
    """Windows: posix=False keeps backslashes in paths, but also the quotes, so strip them here."""
    if not WIN:
        return shlex.split(cmd)
    return [a[1:-1] if len(a) > 1 and a[0] == a[-1] and a[0] in "\"'" else a for a in shlex.split(cmd, posix=False)]


# Terminal "adb ..." commands: run as typed, on the selected phone unless the command is about adb itself
NO_SERIAL = ("devices", "connect", "disconnect", "pair", "start-server", "kill-server", "version", "help", "mdns", "keygen")
ADB_DANGER = ("uninstall", "sideload", "reboot", "remount", "root", "unroot", "disable-verity", "enable-verity", "tcpip", "usb", "emu", "cmd", "abb", "abb_exec", "restore")
SHELL_DANGER = ("rm", "reboot", "wipe", "dd", "mkfs", "format", "uninstall", "factoryreset", "shutdown", "clear", "put", "delete", "setprop", "disable-user", "su",
                "rmdir", "unlink", "shred", "truncate", "mv", "find", "kill", "killall", "stop", "sm", "vdc", "sh", "eval", "base64", "mkfs.ext4")  # words inside `adb shell ...`
# shortcut: only a bare `adb shell` is refused as interactive (no tty here); `adb shell su` or `adb shell sh` would hang until the 120 s limit


def adb_sub(args):
    """The adb sub-command of an argument list ("devices", "shell", ...), skipping `-s SERIAL` style options."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-s", "-H", "-P", "-L", "-t") else 1
    return args[i] if i < len(args) else ""


def fb_dangerous(cmd):
    """True if a fastboot command line has a risky word ("--set-active=a" counts as "--set-active")."""
    try:
        words = split_args(cmd)  # what fastboot really gets: quotes are gone
    except ValueError:
        return True
    return any(w.lower().split("=")[0].split(":")[0] in DANGER_FB for w in words)


def shell_dangerous(cmd):
    # shortcut: a word list, not an allowlist: ${IFS}, variables and encoded payloads still pass; it also asks on harmless uses of the words (grep put), tighten if users complain
    """True if a phone shell command line has a risky word anywhere (also inside quotes, after ; & |)."""
    low = re.sub(r"[\\'\"]", "", cmd.lower())  # r""m and r\m are rm
    return any(w in SHELL_DANGER for w in re.split(r"[^\w.-]+", low)) or any(w in low for w in ("factory_reset", "master_clear", "wipe_data"))


def adb_dangerous(args):
    """True if an `adb ...` command can change or erase the phone: a risky sub-command or risky word after shell / exec-out."""
    sub = adb_sub(args)
    if sub.startswith("wait-for"):  # `adb wait-for-device shell rm ...`
        return adb_dangerous(args[args.index(sub) + 1:])
    return sub in ADB_DANGER or sub in ("shell", "exec-out") and shell_dangerous(" ".join(args[args.index(sub) + 1:]))


def adb_args(serial, cmd):
    """Argument list for `adb <cmd>` typed in the Terminal. ValueError(text): refused; LookupError: phone needed."""
    try:
        args = split_args(cmd)
    except ValueError as e:
        raise ValueError(t("core.bad_cmd", e=e))
    sub = adb_sub(args)
    if not sub:
        raise ValueError(t("core.adb_empty"))
    if args == ["shell"] or args[-1:] == ["shell"] and sub == "shell":
        raise ValueError(t("core.adb_interactive"))
    if args[0].startswith("-") or sub in NO_SERIAL:
        return args
    if not serial:
        raise LookupError(sub)
    return ["-s", serial, *args]


def shell(serial, cmd):
    return run(["-s", serial, "shell", cmd], timeout=60)


def fastboot(cmd):
    fb = find_tool("fastboot")
    if not fb:
        return False, t("core.no_fastboot")
    try:
        args = split_args(cmd)
    except ValueError as e:
        return False, t("core.bad_cmd", e=e)
    return run(args, adb=fb, timeout=120)


def logcat(serial, args=""):
    """Streaming logcat: caller reads proc.stdout lines and kills it to stop."""
    return subprocess.Popen([ADB or find_adb(), "-s", serial, "logcat", *split_args(args)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                            errors="replace", creationflags=NO_WINDOW)


# shortcut: names only for common apps (no aapt on the PC), extend the dict when users ask
NAMES = {  # brands; names that are words live in i18n ("pkg:<name>")
    "com.android.chrome": "Chrome", "com.google.android.youtube": "YouTube", "com.google.android.gm": "Gmail",
    "com.google.android.googlequicksearchbox": "Google", "com.google.android.inputmethod.latin": "Gboard",
    "com.android.bluetooth": "Bluetooth", "com.whatsapp": "WhatsApp", "org.telegram.messenger": "Telegram",
    "com.instagram.android": "Instagram", "com.facebook.katana": "Facebook", "com.facebook.orca": "Messenger",
    "com.facebook.appmanager": "Facebook App Manager", "com.facebook.services": "Facebook Services",
    "com.facebook.system": "Facebook App Installer", "com.zhiliaoapp.musically": "TikTok",
    "com.spotify.music": "Spotify", "com.twitter.android": "X (Twitter)", "com.viber.voip": "Viber",
    "com.snapchat.android": "Snapchat", "com.miui.analytics": "MIUI Analytics",
    "com.miui.msa.global": "MIUI Ads (MSA)", "com.xiaomi.mipicks": "GetApps",
}
GENERIC = {"com", "org", "ru", "net", "android", "app", "apps", "mobile", "client", "lite", "free", "release"}


def app_name(pkg):
    """Readable name: from NAMES, else the last meaningful part of the package name."""
    if "pkg:" + pkg in T:  # names that are words get translated
        return t("pkg:" + pkg)
    if pkg in NAMES:
        return NAMES[pkg]
    parts = [p for p in pkg.split(".") if p.lower() not in GENERIC]
    return parts[-1].replace("_", " ").capitalize() if parts else pkg


ADDR_RE = re.compile(r"\w[\w.-]*(:\d{1,5})?\Z", re.A)


def connect(addr):
    """adb connect host[:port] (default port 5555). adb exits 0 even on failure, so read the text."""
    addr = addr.strip()
    if not ADDR_RE.match(addr):
        return False, t("core.bad_addr")
    if ":" not in addr:
        addr += ":5555"
    ok, out = run(["connect", addr], timeout=20)
    return ok and "connected to" in out and "cannot" not in out, out


def device_ip(serial):
    """The phone's Wi‑Fi (wlan0) IPv4 address, or None. Tries the wlan0 interface, then the default route."""
    ok, out = run(["-s", serial, "shell", "ip", "-f", "inet", "addr", "show", "wlan0"], timeout=10)
    if ok:
        m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", out)
        if m:
            return m.group(1)
    ok, out = run(["-s", serial, "shell", "ip", "route"], timeout=10)
    m = re.search(r"src (\d+\.\d+\.\d+\.\d+)", out) if ok else None
    return m.group(1) if m else None


def go_wireless(serial, port=5555):
    """Switch a USB device to TCP/IP mode and connect to it over Wi‑Fi. Returns (ok, "ip:port" or error text)."""
    ip = device_ip(serial)
    if not ip:
        return False, t("core.no_ip")
    ok, out = run(["-s", serial, "tcpip", str(port)], timeout=20)
    if not ok or "error" in out.lower():
        return False, out or t("core.no_ip")
    time.sleep(1.5)  # adbd restarts in the new mode before it accepts a connection
    addr = f"{ip}:{port}"
    ok, out = connect(addr)
    return (True, addr) if ok else (False, out)


def pair(addr, code):
    """adb pair host:port (Android 11+ "Wireless debugging" > "Pair using pairing code"); the code goes to the prompt on stdin."""
    addr, code = addr.strip(), code.strip()
    if not ADDR_RE.match(addr) or ":" not in addr or not code.isdigit():
        return False, t("core.bad_pair")
    ok, out = run(["pair", addr], timeout=30, stdin=code + "\n")
    return ok and "Successfully paired" in out, out


def restart_server():
    """adb kill-server + start-server: the cure for a stuck "offline" device."""
    run(["kill-server"], timeout=15)
    return run(["start-server"], timeout=30)


def disconnect(addr):
    addr = addr.strip()
    if addr and ":" not in addr:
        addr += ":5555"
    ok, out = run(["disconnect", addr] if addr else ["disconnect"], timeout=20)
    return ok and "disconnected" in out, out


def ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s))


def check_update(current=VERSION):
    """Return (new_version, download_url), or "latest" / "offline" / "error". Never raises."""
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                     headers={"User-Agent": "adb-manager"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.load(r)
        tag = data["tag_name"].lstrip("vV")
        if ver(tag) <= ver(current):
            return "latest"
        url = next((a["browser_download_url"] for a in data.get("assets", [])
                    if a.get("name") == "adb-manager.exe"), data.get("html_url"))
        return tag, url
    except urllib.error.HTTPError:  # 403 rate limit, 404 no releases
        return "error"
    except OSError:  # no internet, DNS, timeout
        return "offline"
    except Exception:  # bad JSON
        return "error"


def missing_parts(base=None):
    """Folders the installer ships but an exe-only update (1.2.0 updater) leaves out."""
    b = base or base_dir()
    need = ("scrcpy",) if os.path.isfile(helper_apk()) else ("scrcpy", "helper")
    return [p for p in need if not os.path.isdir(os.path.join(b, p))]


def run_setup(version=VERSION):
    """Download this version's installer and start it into the current folder; the app must then exit."""
    url = f"https://github.com/{REPO}/releases/download/v{version}/adb-manager-setup.exe"
    path = os.path.join(data_dir(), "update-cache", "adb-manager-setup.exe")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with updater._open(url + ".sha256", timeout=30) as r:  # _open: only GitHub hosts, https
            want = r.read(200).decode("ascii", "replace").strip()
    except urllib.error.HTTPError:  # releases before this check have no .sha256
        raise ValueError(t("upd.badsum")) from None
    h = hashlib.sha256()
    with updater._open(url, timeout=300) as r, open(path, "wb") as f:
        for b in iter(lambda: r.read(1 << 20), b""):
            h.update(b)
            f.write(b)
    if not re.fullmatch("[0-9a-f]{64}", want) or h.hexdigest() != want:
        os.remove(path)
        raise ValueError(t("upd.badsum"))
    subprocess.Popen([path, "/DIR=" + base_dir()], close_fds=True)
    log(t("parts.log", v=version))


def download_update(url):
    """Frozen Windows exe: download, swap via .bat, restart. Returns True if the app must exit."""
    exe = sys.executable
    if not (getattr(sys, "frozen", False) and WIN and url.endswith(".exe")):
        webbrowser.open(f"https://github.com/{REPO}/releases/latest")
        return False
    new = os.path.splitext(exe)[0] + ".new.exe"
    if not urllib.parse.urlsplit(url).path.startswith(f"/{REPO}/releases/download/"):
        raise ValueError(t("upd.untrusted", u=url))
    # shortcut: no manifest means no hash for this old release; only https and GitHub hosts are checked
    with updater._open(url, timeout=120) as r, open(new, "wb") as f:
        shutil.copyfileobj(r, f)
    bat = os.path.join(os.path.dirname(exe), "adb-manager-update.bat")
    with open(bat, "w", encoding="utf-8") as f:
        f.write("@echo off\r\nchcp 65001 >nul\r\nping -n 3 127.0.0.1 >nul\r\n:retry\r\n"
                f'move /y "{new}" "{exe}" >nul || (ping -n 2 127.0.0.1 >nul & goto retry)\r\n'
                f'start "" "{exe}"\r\ndel "%~f0"\r\n')
    # reset env so the restarted onefile exe unpacks itself fresh
    # bare name + cwd: `cmd /c "C:\Program Files (x86)\..."` breaks on the parentheses
    subprocess.Popen(["cmd", "/c", os.path.basename(bat)], cwd=os.path.dirname(bat),
                     creationflags=NO_WINDOW, close_fds=True,
                     env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
    return True
