"""ADB logic of the extra tools: storage, media copy, DNS, permissions, checks, history, bundles, Wi‑Fi QR. No GUI."""
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import tempfile
import time
import zipfile

import adbcore as core
from i18n import t


def _sh(serial, cmd, timeout=60):
    """Output of one phone shell command; RuntimeError if adb itself failed."""
    ok, out = core.run(["-s", serial, "shell", cmd], timeout=timeout)
    if not ok and re.search(r"device .*not found|device offline|no devices|unauthorized|timed out", out):
        raise RuntimeError(t("core.adb", e=core.short(out)))
    return out


def _lines(text):
    return [l.rstrip("\r") for l in text.splitlines()]


# --- storage analysis ---
BIG = 50  # MB: files from this size are listed


def app_sizes(serial):
    """[(package, app + data + cache bytes)], biggest first, from the phone's own disk statistics."""
    out = _sh(serial, "dumpsys diskstats", 90)

    def arr(name):
        m = re.search(r"^" + name + r": (\[.*\])\s*$", out, re.M)
        try:
            return json.loads(m.group(1)) if m else []
        except ValueError:
            return []
    names = arr("Package Names")
    parts = [arr(n) for n in ("App Sizes", "App Data Sizes", "Cache Sizes")]
    res = [(p, sum(a[i] for a in parts if i < len(a) and isinstance(a[i], int))) for i, p in enumerate(names)
           if isinstance(p, str) and core.PKG_RE.match(p)]
    return sorted(res, key=lambda x: -x[1]) or apk_sizes(serial)


def apk_sizes(serial):
    """[(package, APK bytes)] of the user's apps: for phones that have no disk statistics yet."""
    out = _sh(serial, "for p in $(pm list packages -3 -f | sed 's/^package://'); do "
              "echo \"${p##*=}|$(stat -c %s \"${p%=*}\")\"; done", 120)
    res = []
    for line in _lines(out):
        pkg, _, size = line.partition("|")
        if size.isdigit() and core.PKG_RE.match(pkg):
            res.append((pkg, int(size)))
    return sorted(res, key=lambda x: -x[1])


def folder_sizes(serial):
    """[(folder, bytes)] of the top folders of the phone storage, biggest first."""
    out = _sh(serial, "du -s -k /sdcard/*/ 2>/dev/null", 300)
    res = []
    for line in _lines(out):
        size, _, path = line.partition("\t")
        if size.isdigit() and path:
            res.append((path.rstrip("/"), int(size) * 1024))
    return sorted(res, key=lambda x: -x[1])


def big_files(serial):
    """[(path, bytes)] of files of BIG MB and more, biggest first."""
    out = _sh(serial, f"find /sdcard/ -type f -size +{BIG * 1024}k -exec stat -c '%s|%n' {{}} + 2>/dev/null", 300)
    res = []
    for line in _lines(out):
        size, _, path = line.partition("|")
        if size.isdigit() and path.startswith("/sdcard/"):
            res.append((path, int(size)))
    return sorted(res, key=lambda x: -x[1])[:300]


# --- photo and video copy ---
MEDIA_DIRS = ("/sdcard/DCIM", "/sdcard/Pictures", "/sdcard/Movies")
BAD_NAME = re.compile(r'[<>:"\\|?*\x00-\x1f]')


def media_list(serial):
    """[(phone path, bytes)] of everything in the camera and picture folders (thumbnail folders skipped)."""
    out = _sh(serial, "find " + " ".join(MEDIA_DIRS) + " -type f -exec stat -c '%s|%n' {} + 2>/dev/null", 300)
    res = []
    for line in _lines(out):
        size, _, path = line.partition("|")
        if size.isdigit() and path.startswith("/sdcard/") and "/." not in path:
            res.append((path, int(size)))
    return res


def media_dest(folder, path):
    """Where a phone file goes on the PC: the same folders under `folder`; None for a name that would leave it."""
    parts = path[len("/sdcard/"):].split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    return os.path.join(folder, *[BAD_NAME.sub("_", p).rstrip(". ") or "_" for p in parts])


def media_new(files, folder):
    """Only the files the PC folder does not have yet (same name and size = already copied)."""
    res = []
    for path, size in files:
        dest = media_dest(folder, path)
        if dest and not (os.path.isfile(dest) and os.path.getsize(dest) == size):
            res.append((path, size, dest))
    return res


def media_copy(serial, path, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    return core.run(["-s", serial, "pull", "-a", path, dest], timeout=1800)


# --- private DNS (ad blocking) ---
DNS = {"adguard": "dns.adguard-dns.com", "mullvad": "adblock.dns.mullvad.net"}


HOST_RE = re.compile(r"^(?=.{4,253}$)[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")


def dns_set(serial, host):
    """host "" = back to the Android default (automatic)."""
    if not host:
        return core._act(serial, "shell", "settings put global private_dns_mode opportunistic")
    if not HOST_RE.match(host):
        return False, t("dns.bad")
    return core._act(serial, "shell", f"settings put global private_dns_specifier {host} && "
                     "settings put global private_dns_mode hostname")


# --- text and links to the phone ---
def send_text(serial, text):
    """A link is opened on the phone; other text is typed into the focused field (`input text` knows only ASCII)."""
    if re.match(r"(?i)https?://\S+$", text):
        return core._act(serial, "shell", "am start -a android.intent.action.VIEW -d " + shlex.quote(text))
    if not text or any(not (32 <= ord(c) < 127 or c == "\n") for c in text):
        return False, t("text.ascii")
    for i, line in enumerate(text.split("\n")):
        if i:
            core.run(["-s", serial, "shell", "input keyevent 66"], timeout=15)
        for k in range(0, len(line), 200):  # "%s" is a space for `input text`
            ok, out = core._act(serial, "shell", "input text " + shlex.quote(line[k:k + 200].replace(" ", "%s")))
            if not ok:
                return ok, out
    return True, ""


# --- permissions ---
PERMS = {  # group: permissions shown to the user
    "camera": ("CAMERA",),
    "mic": ("RECORD_AUDIO",),
    "location": ("ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "ACCESS_BACKGROUND_LOCATION"),
    "sms": ("READ_SMS", "SEND_SMS", "RECEIVE_SMS"),
    "contacts": ("READ_CONTACTS", "WRITE_CONTACTS"),
    "calls": ("CALL_PHONE", "READ_CALL_LOG", "WRITE_CALL_LOG", "READ_PHONE_STATE"),
    "files": ("READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE", "READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO", "READ_MEDIA_AUDIO"),
}
GROUP_OF = {"android.permission." + p: g for g, ps in PERMS.items() for p in ps}
PERM_RE = re.compile(r"^\s*(android\.permission\.[A-Z_0-9]+): granted=(true|false)")


def permissions(serial, every=False):
    """{package: {permission: granted}} of the normal (installed by the user) apps, only the groups above.
    every: of system apps too, but without what Android does not let anybody take."""
    own = core._pm(serial, *([] if every else ["-3"]))
    for _ in range(3):  # seen once on Android 17: a dump without some of the apps
        out = _sh(serial, "dumpsys package packages | grep -E 'Package \\[|^ *User [0-9]+:|android\\.permission\\.[A-Z_0-9]+: granted='", 120)
        if own <= set(re.findall(r"Package \[([^\]]+)\]", out)):
            break
    res, pkg, user = {}, None, "0"
    for line in _lines(out):
        m = re.search(r"Package \[([^\]]+)\]", line)
        if m:
            pkg, user = m.group(1), "0"
            continue
        u = re.match(r"^\s*User (\d+):", line)
        if u:
            user = u.group(1)
            continue
        m = PERM_RE.match(line)
        if every and re.search(r"SYSTEM_FIXED|POLICY_FIXED", line):
            continue
        if m and pkg in own and user == "0" and m.group(1) in GROUP_OF:
            res.setdefault(pkg, {})[m.group(1)] = m.group(2) == "true"
    return res


def set_permission(serial, pkg, perm, grant):
    if not (core.PKG_RE.match(pkg) and perm in GROUP_OF):
        return False, t("error")
    return core._act(serial, "shell", "pm", "grant" if grant else "revoke", pkg, perm)


def set_permissions(serial, pkg, perms, grant):
    """Several permissions of one app: (ok, output of the first failure, [changed])."""
    done, bad = [], ""
    for p in perms:
        ok, out = set_permission(serial, pkg, p, grant)
        if ok:
            done.append(p)
        else:
            bad = bad or out or t("error")
    return not bad, bad, done


def usage_access(serial):
    """May the helper on the phone read sizes and the time of last use of the apps? None: it is not there, or too old."""
    if core.helper_ver(serial) < core.HELPER_VER:
        return None
    ok, out = core.run(["-s", serial, "shell", "cmd", "appops", "get", core.HELPER, "GET_USAGE_STATS"], timeout=15)
    return re.search(r"GET_USAGE_STATS: allow", out) is not None if ok else None


def usage_grant(serial):
    return core._act(serial, "shell", "cmd", "appops", "set", core.HELPER, "GET_USAGE_STATS", "allow", timeout=15)


# --- background restriction ---
def bg_restrict(serial, pkg, on):
    return core._act(serial, "shell", "cmd", "appops", "set", pkg, "RUN_ANY_IN_BACKGROUND", "ignore" if on else "allow")


# --- speed settings ---
ANIM = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")


def speed_get(serial):
    """{"anim": "1.0", "density": current, "physical": factory density} (0 where the phone does not say)."""
    out = _sh(serial, "settings get global window_animation_scale; wm density")
    lines = _lines(out)
    anim = lines[0].strip() if lines else ""
    ph = re.search(r"Physical density: (\d+)", out)
    ov = re.search(r"Override density: (\d+)", out)
    physical = int(ph.group(1)) if ph else 0
    return {"anim": anim if re.fullmatch(r"\d+(\.\d+)?", anim) else "1.0",
            "physical": physical, "density": int(ov.group(1)) if ov else physical}


def set_animation(serial, scale):
    if scale not in ("0", "0.5", "1.0"):
        return False, t("error")
    return core._act(serial, "shell", "; ".join(f"settings put global {k} {scale}" for k in ANIM))


def set_density(serial, value, physical):
    """value 0 = factory density. Only 70..130 % of it: a wild value makes the phone unusable."""
    if not value:
        return core._act(serial, "shell", "wm", "density", "reset")
    if not physical or not 0.7 * physical <= value <= 1.3 * physical:
        return False, t("speed.range")
    return core._act(serial, "shell", "wm", "density", str(int(value)))


# --- live monitor ---
def sample(serial):
    """One measurement: cpu counters, memory (bytes), battery level and temperature."""
    out = _sh(serial, "head -n 1 /proc/stat; grep -E 'MemTotal|MemAvailable' /proc/meminfo; dumpsys battery", 20)
    cpu = next((l.split()[1:] for l in _lines(out) if l.startswith("cpu ")), [])
    cpu = [int(x) for x in cpu if x.isdigit()]
    num = lambda pat: (lambda m: int(m.group(1)) if m else None)(re.search(pat, out, re.M))
    total, avail, temp = num(r"^MemTotal:\s+(\d+)"), num(r"^MemAvailable:\s+(\d+)"), num(r"^\s*temperature: (\d+)")
    return {"cpu": (sum(cpu), sum(cpu[3:5])) if len(cpu) > 4 else None,
            "mem": ((total - avail) * 1024, total * 1024) if total and avail is not None else None,
            "level": num(r"^\s*level: (\d+)"), "temp": temp / 10 if temp is not None else None}


FRAMES = ("p=$(dumpsys activity activities | grep -m1 -E 'ResumedActivity[:=]' | grep -oE '[A-Za-z0-9_.]+/' | head -n 1); p=${p%/}; "
          "[ -n \"$p\" ] && echo \"app=$p\" && dumpsys gfxinfo $p | grep -m1 'Total frames rendered'")


def frames(serial):
    """(app on the screen, frames it has drawn so far, time) or None. Games that draw by themselves are not counted by Android."""
    out = _sh(serial, FRAMES, 20)
    app, n = re.search(r"^app=(\S+)", out, re.M), re.search(r"Total frames rendered: (\d+)", out)
    return (app.group(1), int(n.group(1)), time.monotonic()) if app and n else None


def fps(a, b):
    """Frames per second between two frames() of the same app, or None."""
    if not a or not b or a[0] != b[0] or b[1] < a[1] or b[2] <= a[2]:
        return None
    return round((b[1] - a[1]) / (b[2] - a[2]))


def cpu_percent(a, b):
    """Busy share between two samples' cpu counters, or None."""
    if not a or not b or b[0] <= a[0]:
        return None
    return max(0, min(100, round(100 * (1 - (b[1] - a[1]) / (b[0] - a[0])))))


# --- checks of a (used) phone, network, updates ---
def patch_age(date):
    """Months since a "2025-03-05" security patch, or None."""
    m = re.match(r"(\d{4})-(\d\d)-\d\d$", date or "")
    if not m:
        return None
    now = time.localtime()
    return max(0, (now.tm_year - int(m.group(1))) * 12 + now.tm_mon - int(m.group(2)))


def check_phone(serial):
    """[(i18n key, value text, "ok" | "warn" | "")] for buying or selling a phone."""
    p = core.getprop(serial)
    rows = []

    def add(key, value, mark=""):
        rows.append((key, value or "?", mark if value else ""))
    state = p.get("ro.boot.verifiedbootstate", "")
    locked = p.get("ro.boot.flash.locked", "")
    unlocked = locked == "0" or state == "orange" or p.get("ro.boot.vbmeta.device_state") == "unlocked"
    known = locked or state or p.get("ro.boot.vbmeta.device_state")
    add("chk.bootloader", known and t("chk.unlocked" if unlocked else "chk.locked"), "warn" if unlocked else "ok")
    su = _sh(serial, "which su; ls /system/xbin/su /system/bin/su 2>/dev/null").strip()
    rooted = su.startswith("/") or "test-keys" in p.get("ro.build.tags", "")
    add("chk.root", t("chk.found" if rooted else "chk.notfound"), "warn" if rooted else "ok")
    knox = p.get("ro.boot.warranty_bit") or p.get("ro.warranty_bit")
    if knox in ("0", "1"):
        add("chk.knox", t("chk.knox_broken" if knox == "1" else "chk.knox_ok"), "warn" if knox == "1" else "ok")
    accounts = len(set(re.findall(r"Account \{name=([^,]+), type=com\.google\}", _sh(serial, "dumpsys account"))))
    add("chk.google", t("chk.accounts", n=accounts) if accounts else t("chk.none"), "warn" if accounts else "ok")
    bat = dict(core.battery_details(serial))
    soh = re.match(r"(\d+)", bat.get("bat.asoh", ""))
    add("bat.cycles", "" if bat.get("bat.cycles") == "?" else bat.get("bat.cycles"))
    add("bat.asoh", bat["bat.asoh"] if soh else "", "warn" if soh and int(soh.group(1)) < 80 else "ok")
    add("bat.first", "" if bat.get("bat.first") == "?" else bat.get("bat.first"))
    add("chk.build", p.get("ro.build.date"))
    add("chk.api", p.get("ro.product.first_api_level"))
    add("prop.android", p.get("ro.build.version.release"))
    patch = p.get("ro.build.version.security_patch", "")
    age = patch_age(patch)
    add("chk.patch", patch and patch + (" (" + t("chk.months", n=age) + ")" if age is not None else ""),
        "warn" if age is not None and age > 12 else "ok")
    return rows


def network(serial):
    """[(i18n key, value)]: Wi‑Fi, IP address, SIM and mobile network."""
    p = core.getprop(serial)
    wifi = _sh(serial, "cmd wifi status 2>/dev/null")
    ip = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", _sh(serial, "ip -f inet addr show wlan0 2>/dev/null"))
    ssid = re.search(r'Wifi is connected to "([^"]*)"', wifi)
    rssi = re.search(r"RSSI: (-?\d+)", wifi)
    both = lambda key: " / ".join(x for x in p.get(key, "").split(",") if x and x != "Unknown")
    return [("net.wifi", ssid.group(1) if ssid else "?"), ("net.signal", rssi.group(1) + " dBm" if rssi else "?"),
            ("net.ip", ip.group(1) if ip else "?"), ("net.sim", both("gsm.sim.operator.alpha") or "?"),
            ("net.operator", both("gsm.operator.alpha") or "?"), ("net.type", both("gsm.network.type") or "?")]


def sensors(serial):
    """Names of the sensors the phone reports."""
    out = _sh(serial, "dumpsys sensorservice", 30)
    res = []
    for line in _lines(out):
        m = re.match(r"^\s*(?:0x)?[0-9a-fA-F]{6,8}\)?\s+(.+?)\s*\|", line)
        if m and m.group(1) not in res:
            res.append(m.group(1))
    return res


def screen_test(serial):
    """Open the screen and touch test of the helper app (installed if needed)."""
    start = ("shell", "am", "start", "-n", core.HELPER + "/.Check")
    ok, out = core.helper_install(serial)
    if not ok:
        return ok, out
    ok, out = core._act(serial, *start)
    if not ok:  # an older helper without the test
        ok, out = core.helper_install(serial, force=True)
        if ok:
            ok, out = core._act(serial, *start)
    return ok, out


def report(serial):
    """A plain text report about the phone, e.g. to hand to a customer."""
    lines = [f"ADB Manager {core.VERSION} — {t('report.title')}", time.strftime("%d.%m.%Y %H:%M"), ""]
    lines += [f"{k}: {v}" for k, v in core.device_info(serial)]
    store = core.storage(serial)
    if store:
        lines.append(t("storage.of", used=t("gb", n=store[0] / 1e9), total=t("gb", n=store[1] / 1e9)))
    lines += ["", t("diag.check")]
    lines += [f"{t(k)}: {v}" for k, v, _ in check_phone(serial)]
    lines += ["", t("report.apps", user=len(core._pm(serial, "-3")), all=len(core._pm(serial))), ""]
    return "\n".join(lines)


# --- action history (undo) and APK copies ---
HISTORY_MAX = 500
UNDO = {"disable": "enable", "enable": "disable", "uninstall": "restore", "restore": "hide", "full": "apk", "wizard": "enable", "revoke": "grant"}


def history_path():
    return os.path.join(core.data_dir(), "history.json")


def history():
    """Entries {time, serial, action, pkg, apk: [files]}, oldest first; anything odd is dropped."""
    try:
        with open(history_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict) and e.get("action") in UNDO and isinstance(e.get("serial"), str)
            and core.PKG_RE.match(str(e.get("pkg", "")))] if isinstance(data, list) else []


def history_save(entries):
    try:
        with open(history_path(), "w", encoding="utf-8") as f:
            json.dump(entries[-HISTORY_MAX:], f)
    except OSError as e:
        core.log(t("save.fail", e=e))


def history_add(serial, action, pkg, apk=(), perms=()):
    history_save(history() + [{"time": time.strftime("%Y-%m-%d %H:%M"), "serial": serial, "action": action,
                               "pkg": pkg, "apk": list(apk), **({"perms": list(perms)} if perms else {})}])


def history_perms(e):
    """Permissions that a "revoke" entry took, in the order Android wants them back."""
    had = e.get("perms")
    return [p for p in GROUP_OF if p in had] if isinstance(had, list) else []


def apk_copy(serial, pkg):
    """Save the app's APK files before it is deleted: (ok, files, adb output)."""
    folder = os.path.join(core.data_dir(), "apk-backups", pkg + "-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(folder, exist_ok=True)
    ok, out, files = core.backup(serial, pkg, folder)
    if not ok:
        shutil.rmtree(folder, ignore_errors=True)
        files = []
    return ok, files, out


def can_undo(e):
    if e["action"] == "revoke":
        return bool(history_perms(e))
    return e["action"] != "full" or bool(e.get("apk")) and all(os.path.isfile(p) for p in e["apk"])


def undo(serial, e):
    """Reverse one history entry on the phone it was done on."""
    kind, pkg = UNDO[e["action"]], e["pkg"]
    if kind == "apk":
        return core.install_apk(serial, *e["apk"])
    if kind == "hide":
        return core.hide(serial, pkg)[:2]
    if kind == "grant":
        return set_permissions(serial, pkg, history_perms(e), True)[:2]
    return getattr(core, kind)(serial, pkg)


# --- app bundles (XAPK / APKS / APKM) ---
BUNDLE_EXT = (".xapk", ".apks", ".apkm")
MAX_BUNDLE = 8 * 10 ** 9  # bytes unpacked


def install_file(serial, path):
    """One file of any supported kind: a plain APK, or a zip of APK parts (and OBB data)."""
    if not path.lower().endswith(BUNDLE_EXT):
        return core.install_apk(serial, path)
    try:
        with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
            items = [i for i in z.infolist() if i.filename.lower().endswith((".apk", ".obb"))]
            if sum(i.file_size for i in items) > MAX_BUNDLE:
                return False, t("bundle.big")
            apks, obbs = [], []
            for n, i in enumerate(items):
                name = re.sub(r"[^\w.-]", "_", i.filename.rsplit("/", 1)[-1])
                dest = os.path.join(tmp, f"{n}-{name}")  # our own name: no path from the archive is used
                with z.open(i) as src, open(dest, "wb") as out_file:
                    shutil.copyfileobj(src, out_file)
                (obbs if name.lower().endswith(".obb") else apks).append((dest, name))
            if not apks:
                return False, t("bundle.noapk")
            ok, out = core.install_apk(serial, *[a for a, _ in apks])
            for src, name in obbs if ok else []:
                m = re.match(r"(?:main|patch)\.\d+\.(.+)\.obb$", name)
                if m and core.PKG_RE.match(m.group(1)):
                    core.run(["-s", serial, "shell", "mkdir", "-p", "/sdcard/Android/obb/" + m.group(1)], timeout=30)
                    ok, out = core.run(["-s", serial, "push", src, f"/sdcard/Android/obb/{m.group(1)}/{name}"], timeout=1800)
            return ok, out
    except (OSError, zipfile.BadZipFile, RuntimeError) as e:  # RuntimeError: password-protected archive
        return False, str(e)


def folder_apps(folder):
    """Installable files of a folder, by name."""
    return sorted(os.path.join(folder, n) for n in os.listdir(folder) if n.lower().endswith((".apk",) + BUNDLE_EXT))


# --- Wi‑Fi pairing by QR code (Android 11+) ---
def qr_new():
    """(service name, password, QR text) for "Wireless debugging > Pair with QR code"."""
    name, password = "adbm-" + secrets.token_hex(4), secrets.token_hex(6)
    return name, password, f"WIFI:T:ADB;S:{name};P:{password};;"


def mdns_services():
    """[(instance, service type, ip:port)] adb sees on the network."""
    ok, out = core.run(["mdns", "services"], timeout=15)
    res = []
    for line in _lines(out) if ok else []:
        m = re.match(r"^(\S+)\s+(_adb[\w-]*\._tcp)\.?\s+(\d+\.\d+\.\d+\.\d+:\d+)\s*$", line)
        if m:
            res.append(m.groups())
    return res


def wifi_services():
    """[(name, ip:port)] of phones that wait for a connection. The name stays when the port changes."""
    return [(n, a) for n, kind, a in mdns_services() if kind in ("_adb-tls-connect._tcp", "_adb._tcp")]


def moved(addr):
    """The phone of this address with another port now, or None."""
    ip = addr.strip().split(":")[0]
    return next((a for _, a in wifi_services() if a.split(":")[0] == ip and a != addr.strip()), None)


def wifi_look(names, serials, seen):
    """One look for phones used before. names: known ones; serials: connected now; seen: {name: [address, looks]}, kept
    between calls. A phone is connected at the second look (adb may do it by itself), after 3 failures it is left alone.
    Returns (names of the connected phones, addresses connected now)."""
    here, wait, new = [], [], []
    for n, a in wifi_services():
        ip = a.split(":")[0]
        own = any(s.startswith(ip + ":") or s in n or n.startswith(s.split("._")[0]) or s.split("._")[0].startswith(n) for s in serials)
        if own:
            here.append(n)
        elif n in names:
            wait.append((n, a))
    for n in set(seen) - {n for n, _ in wait}:
        del seen[n]
    for n, a in wait:
        if seen.get(n, [None])[0] != a:
            seen[n] = [a, 0]
        elif seen[n][1] < 3 and a.split(":")[0] not in {x.split(":")[0] for x in new}:
            seen[n][1] += 1
            if core.connect(a)[0]:
                new.append(a)
    return here, new


def qr_pair(name, password, seconds=60, stop=lambda: False, pause=1.0):
    """Wait for the phone that scanned the code, pair and connect. (ok, address or error text)."""
    end = time.monotonic() + seconds
    while time.monotonic() < end and not stop():
        addr = next((a for i, kind, a in mdns_services() if i == name and "pairing" in kind), None)
        if addr:
            ok, out = core.run(["pair", addr], timeout=30, stdin=password + "\n")
            if not (ok and "Successfully paired" in out):
                return False, out
            ip = addr.split(":")[0]
            for _ in range(10):
                conn = next((a for _, kind, a in mdns_services() if "connect" in kind and a.split(":")[0] == ip), None)
                if conn:
                    ok, out = core.connect(conn)
                    return ok, conn if ok else out
                time.sleep(pause)
            return True, ip  # paired; adb usually connects by itself
        time.sleep(pause)
    return False, t("qr.timeout")


# --- diagnostic file for bug reports ---
DIAG_PROPS = ("ro.product.manufacturer", "ro.product.model", "ro.product.brand", "ro.build.version.release",
              "ro.build.version.sdk", "ro.build.display.id", "ro.product.cpu.abi")


def diagnostics(serial=None):
    """Text with what is needed to find a bug. Serial numbers and IP addresses are masked."""
    out = [f"ADB Manager {core.VERSION}", platform.platform(), "",
           "adb: " + (core.run(["version"], timeout=15)[1]), "", core.run(["devices", "-l"], timeout=15)[1], ""]
    serials = [serial] if serial else []
    if serial:
        try:
            p = core.getprop(serial)
            out += [f"{k} = {p.get(k, '')}" for k in DIAG_PROPS]
            serials += [p.get("ro.serialno", "")]
            out += ["", "--- battery ---", core.battery_raw(serial)]
        except RuntimeError as e:
            out.append(str(e))
    out += ["", "--- log ---"]
    try:
        with open(os.path.join(core.data_dir(), "adb-manager.log"), encoding="utf-8", errors="replace") as f:
            out += f.read().splitlines()[-500:]
    except OSError as e:
        out.append(str(e))
    text = "\n".join(out)
    try:
        serials += [d[0] for d in core.devices()]
    except RuntimeError:
        pass
    for s in sorted(set(filter(None, serials)), key=len, reverse=True):
        text = text.replace(s, "<serial>")
    return re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "<ip>", text)
