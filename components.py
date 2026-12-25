"""Updates of the parts made by others: scrcpy, adb and the list of needless apps.

Each part comes only from its own project (GitHub, Google) over https and is checked against the checksum published
there. The new files are started once in a separate folder and only then take the place of the old ones."""
import concurrent.futures
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import adbcore as core
import debloat
import updater
from i18n import t

IDS = ("scrcpy", "adb", "uad", "helper")
SCRCPY_TESTED = 5  # newest major version this program was tried with; a newer one may have renamed its flags
SCRCPY_API = "https://api.github.com/repos/Genymobile/scrcpy/releases/latest"
SCRCPY_FILES = "https://github.com/Genymobile/scrcpy/releases/download/"
UAD_API = ("https://api.github.com/repos/Universal-Debloater-Alliance/universal-android-debloater-next-generation/commits"
           "?path=resources/assets/uad_lists.json&per_page=1")
GOOGLE = "dl.google.com"
ADB_DIR = f"https://{GOOGLE}/android/repository/"
ADB_FILES = ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll")
MAX_AGE = 7 * 24 * 3600
MAX_SIZE = 150_000_000
OFFER = ("new", "missing", "untested")  # states with something to install
STAGE = "component-new-"


def _version(exe, pattern):
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=20, creationflags=core.NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return ""
    m = re.search(pattern, r.stdout) if r.returncode == 0 else None
    return m.group(1) if m else ""


def scrcpy_version(exe):
    return _version(exe, r"scrcpy\s+v?(\d+(?:\.\d+)*)")


def adb_version(exe):
    return _version(exe, r"(?m)^Version (\d+(?:\.\d+)*)")


# --- what is here ---
def installed(id_):
    """Version (for the list: its date) of the copy in use; "" if there is none."""
    if id_ == "uad":
        try:
            return time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(debloat.path())))
        except OSError:
            return ""
    if id_ == "helper":
        return str(core.HELPER_VER) if os.path.isfile(core.helper_apk()) else ""
    exe = (core.ADB or core.find_adb()) if id_ == "adb" else core.find_tool(id_)
    return (adb_version if id_ == "adb" else scrcpy_version)(exe) if exe else ""


# --- what is new ---
def latest_scrcpy():
    data = json.loads(core._get(SCRCPY_API, 5_000_000, host="api.github.com"))
    v = str(data["tag_name"]).lstrip("v")
    a = next(a for a in data["assets"] if a["name"] == f"scrcpy-win64-v{v}.zip")
    kind, _, digest = str(a.get("digest") or "").partition(":")
    if not re.fullmatch(r"\d+(\.\d+)*", v) or kind != "sha256" or not re.fullmatch("[0-9a-f]{64}", digest) \
            or not a["browser_download_url"].startswith(SCRCPY_FILES):
        raise ValueError("scrcpy")
    return dict(new=v, url=a["browser_download_url"], sum=digest)


def latest_adb():
    """The newest stable platform-tools for Windows in Google's own list (its checksums are SHA-1)."""
    root, best = ET.fromstring(core._get(ADB_DIR + "repository2-3.xml", 20_000_000, host=GOOGLE)), None
    stable = {c.get("id") for c in root.iter("channel") if c.text == "stable"}
    for p in root.iter("remotePackage"):
        ch = p.find("channelRef")
        if p.get("path") != "platform-tools" or ch is None or ch.get("ref") not in stable:
            continue
        v = ".".join(p.findtext("revision/" + k) or "0" for k in ("major", "minor", "micro"))
        for a in p.iter("archive"):
            url, sha = a.findtext("complete/url") or "", a.findtext("complete/checksum") or ""
            if a.findtext("host-os") == "windows" and re.fullmatch(r"platform-tools_r[\w.]+-win\.zip", url) \
                    and re.fullmatch("[0-9a-f]{40}", sha) and (not best or core.ver(v) > core.ver(best["new"])):
                best = dict(new=v, url=ADB_DIR + url, sum=sha)
    if not best:
        raise ValueError("adb")
    return best


def latest_uad():
    stamp = json.loads(core._get(UAD_API, 5_000_000, host="api.github.com"))[0]["commit"]["committer"]["date"]
    when = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return dict(new=when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d"), at=when.timestamp())


def state(id_, now, new):
    """latest, new, missing, untested (a major version this program does not know yet)."""
    if id_ == "scrcpy" and core.ver(new["new"])[0] > SCRCPY_TESTED and core.ver(new["new"]) > core.ver(now):
        return "untested"
    if not now:
        return "missing"
    if id_ == "uad":
        return "new" if new["at"] > os.path.getmtime(debloat.path()) else "latest"
    return "new" if core.ver(new["new"]) > core.ver(now) else "latest"


def _own_copy(id_):
    """The user's scrcpy lies loose in the program folder: it is found first, so ours would never be used."""
    return id_ == "scrcpy" and os.path.isfile(os.path.join(core.base_dir(), "scrcpy.exe"))


def look(id_):
    """{"id", "now", "new", "state", "url", "sum"}; state is also "error" (no answer), "app" (comes with the program),
    "own" (the user's own copy) or "pc" (not Windows). Never raises."""
    r = dict(id=id_, now="", new="", state="error")
    try:
        r["now"] = installed(id_)
        if id_ == "helper":
            r["state"] = "app"
            return r
        new = {"scrcpy": latest_scrcpy, "adb": latest_adb, "uad": latest_uad}[id_]()
        r.update(new, state=state(id_, r["now"], new))
        if r["state"] in OFFER and id_ != "uad" and not core.WIN:
            r["state"] = "pc"
        elif r["state"] in OFFER and _own_copy(id_):
            r["state"] = "own"
    except Exception as e:  # no internet, GitHub's hourly limit, a changed answer: this row says so, the others work
        core.log(f"{id_}: {type(e).__name__}: {e}")
    return r


def check(ids=IDS):
    with concurrent.futures.ThreadPoolExecutor(len(ids)) as pool:
        return list(pool.map(look, ids))


def due(last):
    """A week since the last silent check (or the clock was turned back)."""
    return not 0 <= time.time() - last < MAX_AGE


# --- install ---
def patient(fn, *a):
    """A busy server (HTTP 5xx) often answers a moment later."""
    for wait in (2, 5, 0):
        try:
            return fn(*a)
        except urllib.error.HTTPError as e:
            if e.code < 500 or not wait:
                raise
            time.sleep(wait)


def fetch(item, progress=None):
    """The checked zip."""
    adb = item["id"] == "adb"
    if adb:
        r = urllib.request.urlopen(urllib.request.Request(item["url"], headers={"User-Agent": "adb-manager"}), timeout=60)
        end = urllib.parse.urlsplit(r.geturl())
        if (end.scheme, end.hostname) != ("https", GOOGLE):
            r.close()
            raise ValueError(t("upd.untrusted", u=r.geturl()))
    else:
        r = updater._open(item["url"])
    h, buf = hashlib.new("sha1" if adb else "sha256"), io.BytesIO()
    with r:
        size = int(r.headers.get("Content-Length") or 0)
        for b in iter(lambda: r.read(1 << 18), b""):
            h.update(b)
            buf.write(b)
            if buf.tell() > MAX_SIZE:
                raise ValueError(t("comp.badzip"))
            if progress:
                progress(buf.tell(), max(size, buf.tell()))
    if h.hexdigest() != item["sum"]:
        raise ValueError(t("comp.badsum"))
    return buf


def unpack(id_, buf, folder):
    """Our files of the zip, without its top folder and without a second adb."""
    adb_files = {n.lower() for n in ADB_FILES}
    with zipfile.ZipFile(buf) as z:
        if sum(i.file_size for i in z.infolist()) > 4 * MAX_SIZE:
            raise ValueError(t("comp.badzip"))
        for i in z.infolist():
            name = i.filename.partition("/")[2]
            if i.is_dir() or not name or (name.lower() in adb_files) != (id_ == "adb"):
                continue
            path = os.path.normpath(os.path.join(folder, name))
            if not path.startswith(folder + os.sep):
                raise ValueError(t("comp.badzip"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with z.open(i) as src, open(path, "wb") as f:
                shutil.copyfileobj(src, f)
    need = ADB_FILES if id_ == "adb" else ("scrcpy.exe", "scrcpy-server")
    if not all(os.path.isfile(os.path.join(folder, n)) for n in need):
        raise ValueError(t("comp.badzip"))


def _move(a, b):
    """An antivirus may hold a new file for a moment."""
    for i in range(10):
        try:
            return os.replace(a, b)
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.3)


def _drop(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.exists(path):
        try:
            os.remove(path)
        except OSError:  # still running: cleanup() at the next start
            pass


def swap(pairs):
    """[(new, place)]: put all the new ones in place, or leave everything as it was. The old ones stay as <place>.old."""
    done = []
    try:
        for new, place in pairs:
            _drop(place + ".old")
            had = os.path.exists(place)
            if had:
                _move(place, place + ".old")  # Windows lets a running exe be renamed
            done.append((place, had))
            _move(new, place)
    except OSError:
        for place, had in reversed(done):
            if had:
                _drop(place)
                _move(place + ".old", place)
            else:
                _drop(place)
        raise


def mirroring():
    """A scrcpy window is open: its files are in use, and it needs the adb server."""
    if not core.WIN:
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq scrcpy.exe", "/NH"], capture_output=True, text=True, errors="replace",
                             timeout=15, creationflags=core.NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "scrcpy.exe" in out.lower()


def _new_adb():
    """The old server still runs from the old file: start the new one, and get the Wi-Fi phones back (USB ones return alone)."""
    devs = core.devices()
    wifi = [d[0] for d in devs if re.fullmatch(r"[\w.\-]+:\d+", d[0])] if isinstance(devs, list) else []
    if not core.ADB or os.path.dirname(core.ADB) == core.base_dir():
        core.ADB = core.find_adb()
    core.restart_server()
    for s in wifi:
        core.run(["connect", s], timeout=15)


def install(item, progress=None):
    """Raises with a text for the user; then the old version is still there and works."""
    id_, base = item["id"], core.base_dir()
    if id_ == "uad":
        return patient(debloat.download)
    if mirroring():
        raise RuntimeError(t("comp.mirror"))
    buf = patient(fetch, item, progress)
    try:
        stage = tempfile.mkdtemp(prefix=STAGE, dir=base)  # same disk: the swap is a rename
    except OSError as e:
        raise RuntimeError(t("comp.write", d=base, e=e)) from None
    try:
        new = os.path.join(stage, id_)
        os.mkdir(new)
        unpack(id_, buf, new)
        seen = (adb_version if id_ == "adb" else scrcpy_version)(os.path.join(new, id_ + ".exe"))
        if core.ver(seen) != core.ver(item["new"]):
            raise RuntimeError(t("comp.selftest"))
        if id_ == "adb":
            pairs = [(os.path.join(new, n), os.path.join(base, n)) for n in ADB_FILES]
        else:
            pairs = [(new, os.path.join(base, id_))]
            notice = os.path.join(base, id_, "NOTICE.txt")  # licences of what is inside scrcpy: we ship this text
            if os.path.isfile(notice):
                shutil.copy(notice, new)
        if mirroring():  # opened during the download
            raise RuntimeError(t("comp.mirror"))
        try:
            swap(pairs)
        except OSError as e:
            raise RuntimeError(t("comp.write", d=base, e=e)) from None
        if id_ == "adb":
            _new_adb()
        for _, place in pairs:
            _drop(place + ".old")
    finally:
        _drop(stage)


def install_all(items, progress=None):
    """{id: "" or the error text}. One failure does not stop the others."""
    out = {}
    for item in items:
        id_ = item["id"]
        try:
            install(item, progress and (lambda d, n, id_=id_: progress(id_, d, n)))
            out[id_] = ""
        except Exception as e:
            out[id_] = str(e) or type(e).__name__
        core.log(t("comp.log.fail" if out[id_] else "comp.log.ok", name=t("comp." + id_), v=item["new"], e=out[id_]))
    return out


def cleanup():
    """At start: what a killed update left behind. An old folder without a new one goes back."""
    base = core.base_dir()
    for place in [os.path.join(base, n) for n in (*ADB_FILES, "scrcpy")]:
        if os.path.exists(place + ".old"):
            if os.path.exists(place):
                _drop(place + ".old")
            else:
                try:
                    os.replace(place + ".old", place)
                except OSError:
                    pass
    try:
        for n in os.listdir(base):
            if n.startswith(STAGE):
                _drop(os.path.join(base, n))
    except OSError:
        pass
