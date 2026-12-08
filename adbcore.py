"""ADB logic: devices, packages, actions, log, updater. No GUI here."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

from i18n import T, t

VERSION = "1.1.0"
REPO = "amanbayoff/adb-manager"
WIN = os.name == "nt"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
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
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}"
    try:
        with open(os.path.join(data_dir(), "adb-manager.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    if on_log:
        on_log(line)
    return line


def find_adb(base=None):
    return find_tool("adb", base)


def find_tool(name, base=None):
    """Program folder first, then PATH (adb, fastboot, scrcpy)."""
    p = os.path.join(base or base_dir(), name + ".exe" if WIN else name)
    return p if os.path.isfile(p) else shutil.which(name)


def run(args, adb=None, timeout=120):
    adb = adb or ADB or find_adb()
    if not adb:
        return False, t("adb.missing")
    try:
        r = subprocess.run([adb, *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, creationflags=NO_WINDOW)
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
    return {l[8:].strip() for l in out.splitlines() if l.startswith("package:")}


def packages(serial, kind="user"):
    inst, every = _pm(serial), _pm(serial, "-u")
    system, disabled = _pm(serial, "-s", "-u"), _pm(serial, "-d")
    removed = every - inst
    names = {"user": inst - system, "system": inst & system, "disabled": disabled,
             "removed": removed, "all": every | inst}[kind]
    return [{"name": n, "system": n in system, "disabled": n in disabled, "removed": n in removed}
            for n in sorted(names)]


def _act(serial, *cmd, timeout=120):
    ok, out = run(["-s", serial, *cmd], timeout=timeout)
    return ok and not FAIL_RE.search(out), out


def uninstall(serial, pkg):
    return _act(serial, "shell", "pm", "uninstall", "-k", "--user", "0", pkg)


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
    ok, out = run(["-s", serial, "shell", "pm", "path", pkg])
    paths = [l[8:].strip() for l in out.splitlines() if l.startswith("package:")]
    if not paths:
        return False, out or t("core.apk_missing"), []
    outs, good, saved = [], True, []
    for p in paths:
        name = os.path.basename(p)
        dest = os.path.join(folder, f"{pkg}.apk" if name == "base.apk" else f"{pkg}-{name}")
        ok, o = run(["-s", serial, "pull", p, dest], timeout=1800)  # output holds the path; trust exit code
        good &= ok
        outs.append(o)
        saved += [dest] if ok else []
    return good, "\n".join(outs), saved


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


def device_info(serial):
    """[(label, value)] from one `getprop` call."""
    ok, out = run(["-s", serial, "shell", "getprop"], timeout=30)
    if not ok:
        raise RuntimeError(t("core.adb", e=short(out)))
    props = dict(re.findall(r"^\[([^\]]+)\]: \[(.*)\]\s*$", out, re.M))
    return [(t("prop." + label), props.get(key) or (serial if key == "ro.serialno" else "—")) for label, key in PROPS]


def screenshot(serial, dest):
    """screencap to the phone, pull, delete there (binary-safe without exec-out)."""
    tmp = "/sdcard/adbm_screen.png"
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


def clear_cache(serial):
    """Ask Android to free app caches (all apps; no root). A huge size frees as much as it can."""
    return _act(serial, "shell", "pm", "trim-caches", "999G", timeout=120)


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


SIZE_RE = re.compile(r"^\d{2,5}x\d{2,5}$")


def wm_size(serial, size=None):
    """size None: read ('1080x2400', override or ''); 'reset' or 'WxH': set."""
    if size is None:
        ok, out = run(["-s", serial, "shell", "wm", "size"], timeout=15)
        phys = re.search(r"Physical size: (\S+)", out)
        over = re.search(r"Override size: (\S+)", out)
        return (phys.group(1) if phys else ""), (over.group(1) if over else "")
    if size != "reset" and not SIZE_RE.match(size):
        return False, t("core.bad_size")
    return _act(serial, "shell", "wm", "size", size, timeout=15)


def scrcpy(serial):
    """Start scrcpy if it is present; returns error text or None."""
    exe = find_tool("scrcpy")
    if not exe:
        return t("core.no_scrcpy")
    try:
        subprocess.Popen([exe, "-s", serial], close_fds=True,  # own console on purpose: scrcpy prints its errors there
                         env=dict(os.environ, ADB=ADB or find_adb() or "adb"))
    except OSError as e:
        return t("core.scrcpy_fail", e=e)
    return None


def battery(serial):
    """Battery percent, or None."""
    ok, out = run(["-s", serial, "shell", "dumpsys", "battery"], timeout=15)
    m = ok and re.search(r"^\s*level: (\d+)", out, re.M)
    return int(m.group(1)) if m else None


def storage(serial):
    """(used, total) bytes of /data, or None."""
    # shortcut: toybox df (Android 6+); older df prints "25.0G" and gives None, parse that if such users appear
    ok, out = run(["-s", serial, "shell", "df", "-k", "/data"], timeout=15)
    for line in out.splitlines()[1:] if ok else []:
        p = line.split()
        if len(p) >= 4 and p[1].isdigit() and p[2].isdigit():
            return int(p[2]) * 1024, int(p[1]) * 1024
    return None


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


def pull(serial, src, dest):
    return run(["-s", serial, "pull", src, dest], timeout=1800)


# --- console ---
DANGER_FB = ("flash", "flashall", "update", "erase", "format", "oem", "flashing", "boot", "set_active", "wipe", "-w")


def split_args(cmd):
    """Windows: posix=False keeps backslashes in paths, but also the quotes, so strip them here."""
    if not WIN:
        return shlex.split(cmd)
    return [a[1:-1] if len(a) > 1 and a[0] == a[-1] and a[0] in "\"'" else a for a in shlex.split(cmd, posix=False)]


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


ADDR_RE = re.compile(r"^[\w.-]+(:\d{1,5})?$")


def connect(addr):
    """adb connect host[:port] (default port 5555). adb exits 0 even on failure, so read the text."""
    addr = addr.strip()
    if not ADDR_RE.match(addr):
        return False, t("core.bad_addr")
    if ":" not in addr:
        addr += ":5555"
    ok, out = run(["connect", addr], timeout=20)
    return ok and "connected to" in out and "cannot" not in out, out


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


def download_update(url):
    """Frozen Windows exe: download, swap via .bat, restart. Returns True if the app must exit."""
    exe = sys.executable
    if not (getattr(sys, "frozen", False) and WIN and url.endswith(".exe")):
        webbrowser.open(f"https://github.com/{REPO}/releases/latest")
        return False
    new = os.path.splitext(exe)[0] + ".new.exe"
    req = urllib.request.Request(url, headers={"User-Agent": "adb-manager"})
    with urllib.request.urlopen(req, timeout=120) as r, open(new, "wb") as f:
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
